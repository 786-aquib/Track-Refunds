import os, time, unittest
from uuid import uuid4
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from cryptography.fernet import Fernet
import httpx2 as httpx
from sqlalchemy import text
from app import gmail, mail_jobs, mail_reader, refund_evidence, automation
from app.db import engine
from test_mail_evidence import amazon

ORDER = "BK991523"
NOTICE = "Amazon refund of INR 2,000 initiated for order #BK991523."


def make(body, bank=False, age=30):
    m = amazon(body, sender="hdfcbank.com" if bank else "amazon.in")
    if bank:
        m["payload"]["headers"][1]["value"] = "Bank <alerts@hdfcbank.com>"
    m["internalDate"] = str(int(time.time() - age) * 1000)
    return m


def credit(amt, ref, age=10):
    return make(
        f"INR {amt} credited to your bank account for Amazon refund for order #{ORDER}. UTR: {ref}",
        True,
        age,
    )


class V13(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, GMAIL_V13="1"))
        self.enterContext(
            patch.object(gmail, "vault", return_value=Fernet(Fernet.generate_key()))
        )
        self.owner = uuid4()
        with engine.begin() as db:
            db.execute(
                text("""INSERT INTO gmail_links(user_id,secret,monitoring,automate_after)
                 VALUES (:u,:s,true,now()-interval '5 minutes')"""),
                {"u": self.owner, "s": gmail.seal({"refresh": "demo"})},
            )
        self.addCleanup(self.cleanup)

    def cleanup(self):
        with engine.begin() as db:
            db.execute(
                text("DELETE FROM gmail_links WHERE user_id=:u"), {"u": self.owner}
            )

    def scalar(self, sql):
        with engine.begin() as db:
            return db.scalar(text(sql), dict(u=self.owner))

    def run_job(self):
        return mail_jobs.take_one(engine, gmail.read)

    def balance(self):
        return self.scalar("SELECT received_paise FROM refunds WHERE user_id=:u")

    def scan(self, messages):
        def google(req):
            method = req.url.path.split("/")[-1]
            data = {
                "history": {
                    "historyId": "20",
                    "history": [
                        {"messagesAdded": [{"message": {"id": k}} for k in messages]}
                    ],
                },
                "messages": {"messages": [{"id": k} for k in messages]},
                "profile": {"historyId": "10"},
                **messages,
            }
            return httpx.Response(200, json=data[method])

        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            client.refresh_token = lambda *a, **k: {}
            from contextlib import nullcontext

            with patch.object(gmail, "oauth", return_value=nullcontext(client)):
                self.assertTrue(gmail.scan(self.owner, True)["ok"])

    def test_across_scans(self):
        self.scan({"n": make(NOTICE)})
        self.assertIsNone(self.balance())
        self.assertTrue(self.run_job())
        self.assertEqual(self.balance(), 0)
        for i, (amt, expected) in enumerate(
            [(500, 50000), (1000, 150000), (500, 200000)]
        ):
            m = credit(amt, f"UTX88000{i}", 12 - i)
            self.scan({f"credit{i}": m})
            self.run_job()
            self.assertEqual(self.balance(), expected)
            self.scan({f"repeat{i}": m})
            self.run_job()
            self.assertEqual(self.balance(), expected)
        self.assertEqual(
            self.scalar("SELECT count(*) FROM refund_activity WHERE user_id=:u"), 4
        )
        self.assertEqual(
            self.scalar("SELECT count(*) FROM statement_credits WHERE user_id=:u"), 3
        )
        gmail.clear_review(self.owner)
        self.assertEqual(
            self.scalar("SELECT count(*) FROM mail_events WHERE user_id=:u"), 0
        )
        self.assertEqual(self.balance(), 200000)

    def test_late_notice(self):
        self.scan({"c": credit(500, "BANK54321")})
        self.run_job()
        self.assertIsNone(self.balance())
        self.scan({"m": make(NOTICE)})
        self.run_job()
        self.assertEqual(self.balance(), 50000)

    def test_retry_and_competing_workers(self):
        self.scan({"m": make(NOTICE)})
        with patch.object(
            mail_jobs.push, "enqueue", side_effect=RuntimeError("simulated")
        ):
            self.run_job()
        self.assertIsNone(self.balance())
        self.assertEqual(
            self.scalar("SELECT attempts FROM mail_jobs WHERE user_id=:u"), 1
        )
        with engine.begin() as db:
            db.execute(
                text("UPDATE mail_jobs SET available_at=now() WHERE user_id=:u"),
                dict(u=self.owner),
            )
        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sum(pool.map(lambda _: self.run_job(), range(2))), 1)
        self.assertEqual(self.balance(), 0)

    def test_disabled_and_disconnect(self):
        self.scan({"m": make(NOTICE)})
        automation.preference(automation.Preference(enabled=False), self.owner)
        self.assertFalse(self.run_job())
        self.assertIsNone(self.balance())
        self.assertEqual(
            self.scalar("SELECT count(*) FROM mail_events WHERE user_id=:u"), 0
        )

    def test_conflicts(self):
        self.scan(
            {
                "m": make(NOTICE),
                "wrong": credit(3000, "TEST11111"),
                "a": credit(100, "TEST22222"),
                "b": credit(200, "TEST22222"),
            }
        )
        self.run_job()
        self.assertEqual(self.balance(), 0)

    def test_incomplete(self):
        self.scan({"n": make(NOTICE)})
        with engine.begin() as db:
            db.execute(
                text("UPDATE gmail_links SET report=:r WHERE user_id=:u"),
                dict(r=gmail.seal({"more": True}), u=self.owner),
            )
        self.run_job()
        self.assertIsNone(self.balance())

    def test_extraction(self):
        for body in (
            "INR 649 has been refunded for your Amazon order #BK300109. Original order total INR 1699.",
            "Your refund has been processed by Myntra. Order number: BK300111. Amount: INR 649.",
        ):
            self.assertEqual(refund_evidence.amounts(body)["minor"], 64900)
        for body in (
            "Refund INR 400 and refund INR 500",
            "Refund INR 600. Original order total INR 500",
            "Refund of INR 400 will be initiated after inspection",
            "Refund INR 120. Original price EUR 240",
        ):
            self.assertIsNone(refund_evidence.amounts(body))
        self.scan(
            {
                "bad": make(
                    "Your refund of INR 649 for Amazon order #BK300135 will be initiated after inspection."
                )
            }
        )
        self.run_job()
        self.assertIsNone(self.balance())

    def test_refund_and_total(self):
        self.scan(
            {
                "x": make(
                    "INR 649 has been refunded for your Amazon order #BK300109. Original order total INR 1699."
                )
            }
        )
        self.run_job()
        self.assertEqual(
            self.scalar("SELECT expected_paise FROM refunds WHERE user_id=:u"), 64900
        )
        payload = self.scalar("SELECT payload FROM mail_events WHERE user_id=:u")
        self.assertNotIn(b"BK300109", bytes(payload))
        self.assertEqual(gmail.read(payload)["purchase_minor"], 169900)

    def test_unknown_and_foreign(self):
        self.scan(
            {
                "novel": amazon(
                    "Refund of INR 99 initiated for order #AB91000.",
                    sender="other.test",
                ),
                "foreign": amazon(
                    "Refund of USD 99 initiated for order #AB91001.",
                    sender="other.test",
                ),
            }
        )
        self.run_job()
        self.assertIsNone(self.balance())
        self.assertEqual(
            self.scalar("SELECT count(*) FROM mail_events WHERE user_id=:u"), 2
        )
        gmail.disconnect(self.owner)
        self.assertEqual(
            self.scalar("SELECT count(*) FROM mail_events WHERE user_id=:u"), 0
        )

    def test_delta(self):
        now = int(time.time())
        calls = []

        def google(req):
            method = req.url.path.split("/")[-1]
            calls.append(method)
            return httpx.Response(
                200,
                json={
                    "history": {
                        "historyId": "9",
                        "history": [
                            {
                                "messagesAdded": [
                                    {"message": {"id": "new"}},
                                    {"message": {"id": "unrelated"}},
                                ]
                            }
                        ],
                    },
                    "messages": {"messages": [{"id": "old"}, {"id": "new"}]},
                    "new": make(NOTICE),
                }[method],
            )

        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            result = mail_reader.discover(
                client, dict(merchant_v2=True, history_id="8", full_check=now - 20), now
            )
        self.assertEqual(calls, ["history", "messages", "new"])
        self.assertEqual(result["history_id"], "9")
        self.assertEqual(result["full_check"], now - 20)
        self.assertEqual(result["read"], 1)

    def test_no_cross_account_credit(self):
        self.scan({"n": make(NOTICE)})
        self.run_job()
        other = uuid4()
        with engine.begin() as db:
            db.execute(
                text("""INSERT INTO gmail_links(user_id,secret,monitoring,automate_after)
                VALUES (:u,:s,true,now()-interval '5 minutes')"""),
                dict(u=other, s=gmail.seal({"refresh": "fake"})),
            )
        with patch.object(self, "owner", other):
            self.scan({"c": credit(500, "BANK54321")})
            self.run_job()
            self.assertIsNone(self.balance())
            gmail.disconnect(other)
        self.assertEqual(self.balance(), 0)

    def test_early_credit(self):
        self.scan({"n": make(NOTICE), "early": credit(500, "UTR2345678", 60)})
        self.run_job()
        self.assertEqual(self.balance(), 0)
        self.scan({"wrong": credit(500, "UTR2345679", 90)})
        self.run_job()
        self.assertEqual(self.balance(), 0)

    def test_history_404_and_partial_page(self):
        now = int(time.time())

        def google(req):
            m = req.url.path.split("/")[-1]
            if m == "history":
                return httpx.Response(404)
            if m == "profile":
                return httpx.Response(200, json={"historyId": "99"})
            if m == "messages":
                return httpx.Response(
                    200, json={"messages": [{"id": "a"}, {"id": "b"}]}
                )
            return httpx.Response(200, json=make(NOTICE))

        prev = dict(merchant_v2=True, history_id="7", full_check=now - 30)
        with (
            httpx.Client(transport=httpx.MockTransport(google)) as c,
            patch.object(mail_reader, "MAX_READ", 1),
        ):
            batch = mail_reader.discover(c, prev, now)
            self.assertTrue(batch["more"])
            self.assertEqual(batch["history_id"], "7")
            final = mail_reader.discover(c, batch, now)
            self.assertFalse(final["more"])
            self.assertEqual(final["history_id"], "99")
            self.assertEqual(len(final["seen"]), 2)
