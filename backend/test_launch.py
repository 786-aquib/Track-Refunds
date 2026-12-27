from contextlib import nullcontext
from time import monotonic
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import text

from app import gmail, push, operations
from app.db import engine, settings
from app.main import app


class Launch(TestCase):
    def setUp(self):
        self.db = self.enterContext(engine.connect())
        self.db.begin()
        for name in ("gmail_links", "push_devices", "push_jobs"):
            self.db.execute(text(f"CREATE TEMP TABLE {name} (LIKE public.{name} INCLUDING ALL) ON COMMIT DROP"))
        self.db.execute(text("ALTER TABLE push_jobs ADD FOREIGN KEY (digest) REFERENCES push_devices ON DELETE CASCADE"))
        self.db.execute(text("ALTER TABLE push_devices ADD FOREIGN KEY (user_id) REFERENCES gmail_links ON DELETE CASCADE"))
        for module in (gmail, push, operations):
            mock = self.enterContext(patch.object(module, "engine"))
            mock.begin.return_value = mock.connect.return_value = nullcontext(self.db)
        self.enterContext(patch.multiple(settings, expo_access_token=SecretStr("fake"),
            push_encryption_key=SecretStr(Fernet.generate_key().decode()), ops_metrics_token=SecretStr("test")))
        self.owner = uuid4()
        self.db.execute(text("INSERT INTO gmail_links(user_id,secret) VALUES(:u,'test')"),dict(u=self.owner))

    def test_thousand(self):
        self.db.execute(text("""INSERT INTO gmail_links(user_id,secret,monitoring,next_scan)
            SELECT gen_random_uuid(),'fake',true,now() FROM generate_series(1,1000)"""))
        start = monotonic()
        seen = set()
        while rows := gmail.claim(self.db, 1):
            self.assertNotIn(rows[0].user_id, seen)
            seen.add(rows[0].user_id)
        self.assertEqual(len(seen), 1000)
        print("1,000 unique local claims in", round(monotonic()-start, 3), "seconds")

    def test_alert(self):
        token = "ExpoPushToken[testing123]"
        push.register(push.Device(token=token,enabled=True),self.owner)
        push.register(push.Device(token=token,enabled=False),uuid4())
        for _ in range(2):
            push.enqueue(self.db,self.owner)
        self.assertNotIn(token.encode(),self.db.scalar(text("SELECT token FROM push_devices")))
        with patch.object(push.httpx, "post") as post:
            post.return_value.json.return_value = {"data":[{"status":"ok","id":"ticket"}]}
            push.deliver()
            sent = post.call_args.kwargs["json"]
            self.assertEqual(len(sent),1)
            self.assertEqual(set(sent[0]),{"to","title","body","ttl"})
            self.db.execute(text("UPDATE push_jobs SET due=now()"))
            post.return_value.json.return_value = {"data":{"ticket":{"status":"error","details":{"error":"DeviceNotRegistered"}}}}
            push.deliver(True)
        self.assertFalse(self.db.scalar(text("SELECT count(*) FROM push_devices")))
        self.assertFalse(self.db.scalar(text("SELECT count(*) FROM push_jobs")))

    def test_ops(self):
        c = TestClient(app)
        self.assertEqual(c.get("/ops/metrics").status_code,404)
        result = c.get("/ops/metrics",headers={"Authorization":"Bearer test"})
        self.assertIn("queue",result.json())
        self.assertEqual(result.headers["cache-control"],"no-store")
        for _ in range(20):
            operations.limit(self.owner,"/api/v1/extract")
        with self.assertRaises(HTTPException) as err:
            operations.limit(self.owner,"/api/v1/extract")
        self.assertEqual(err.exception.status_code,429)

    def test_scan_clear_and_disconnect(self):
        self.enterContext(patch.object(gmail, "vault", return_value=Fernet(Fernet.generate_key())))
        oauth = self.enterContext(patch.object(gmail, "oauth"))
        oauth.return_value.__enter__.return_value.refresh_token.return_value = {}
        self.db.execute(text("UPDATE gmail_links SET monitoring=true,secret=:s,next_scan=now()"),
                        dict(s=gmail.seal({"refresh":"synthetic"})))
        push.register(push.Device(token="ExpoPushToken[synthetic123]",enabled=True),self.owner)
        report = {"items":[{"id":"fake"}]}
        with patch.object(gmail,"discover",return_value=report):
            self.assertTrue(gmail.take_one())
            self.assertTrue(gmail.scan(self.owner,True)["ok"])
        self.assertEqual(self.db.scalar(text("SELECT count(*) FROM push_jobs")),1)

        def pause(*args):
            gmail.clear_review(self.owner)
            return report

        with patch.object(gmail,"discover",side_effect=pause):
            gmail.scan(self.owner,True)
        self.assertIsNone(self.db.scalar(text("SELECT report FROM gmail_links")))
        self.assertFalse(self.db.scalar(text("SELECT count(*) FROM push_jobs")))
        self.db.execute(text("DELETE FROM gmail_links"))
        self.assertFalse(self.db.scalar(text("SELECT count(*) FROM push_devices")))

    def test_six_workers(self):
        from concurrent.futures import ThreadPoolExecutor
        from contextlib import contextmanager
        from threading import Lock
        from time import sleep

        # Serialize use of this test's single rollback-only connection.
        # Network simulation must run outside the connection lock.
        lock = Lock()

        @contextmanager
        def transaction():
            with lock:
                yield self.db

        gmail.engine.begin.side_effect = transaction
        self.enterContext(patch.object(gmail, "vault", return_value=Fernet(Fernet.generate_key())))
        oauth = self.enterContext(patch.object(gmail, "oauth"))
        oauth.return_value.__enter__.return_value.refresh_token.return_value = {}
        self.db.execute(text("""INSERT INTO gmail_links(user_id,secret,monitoring,next_scan)
            SELECT gen_random_uuid(),:s,true,now() FROM generate_series(1,1000)"""),
            dict(s=gmail.seal({"refresh":"synthetic"})))

        def discover(*args):
            sleep(0.01)
            return {"items":[{"id":"synthetic"}]}

        def drain():
            count = 0
            while gmail.take_one():
                count += 1
            return count

        start = monotonic()
        with patch.object(gmail,"discover",side_effect=discover) as fake:
            with ThreadPoolExecutor(max_workers=gmail.WORKERS) as workers:
                jobs = [workers.submit(drain) for _ in range(gmail.WORKERS)]
                self.assertEqual(sum(job.result() for job in jobs),1000)
            self.assertEqual(fake.call_count,1000)
        self.assertEqual(self.db.scalar(text("""SELECT count(*) FROM gmail_links
            WHERE monitoring AND synced_at IS NOT NULL AND sync_lease IS NULL
            AND problem IS NULL AND next_scan>now()""")),1000)
        print("1,000 synthetic scans with 10ms simulated search in",
              round(monotonic()-start, 3), "seconds")
