import csv, os, json
from collections import Counter
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
from datetime import datetime, timezone, timedelta
from sqlalchemy import text
from cryptography.fernet import Fernet
from app.db import engine
from app import gmail, mail_reader, refund_evidence, mail_jobs
from test_gmail import message


class Replay(TestCase):
    def test_consumer(self):
        self.enterContext(patch.dict(os.environ, GMAIL_V13="1"))
        self.enterContext(
            patch.object(gmail, "vault", return_value=Fernet(Fernet.generate_key()))
        )
        folder = Path(__file__).parent / "experiments" / "merchant_v12"
        if not folder.exists():
            folder = Path("../../refund-v12")
        if not (folder / "consumer.csv").exists():
            self.skipTest("V12 local consumer fixtures required")
        with (folder / "consumer.csv").open(encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        out = []
        owner = uuid4()
        with engine.connect() as db:
            trans = db.begin()
            since = datetime.now(timezone.utc) - timedelta(days=1)
            link = db.execute(
                text("""INSERT INTO gmail_links(user_id,secret,automate_after)
                VALUES (:u,'test',:s) RETURNING *"""),
                dict(u=owner, s=since),
            ).one()
            events = []
            for index, r in enumerate(rows):
                m = message(r["body"], 60)
                d = {
                    "Amazon": "amazon.in",
                    "Myntra": "myntra.com",
                    "Flipkart": "flipkart.com",
                }.get(r["merchant"], r["merchant"].lower() + ".test")
                m["payload"]["headers"] = [
                    dict(name="Subject", value=r["subject"]),
                    dict(name="From", value=r["merchant"] + " <notify@" + d + ">"),
                    dict(
                        name="Authentication-Results",
                        value="mx.google.com; dmarc=pass header.from=" + d,
                    ),
                ]
                c = mail_reader.classify(m)
                e = refund_evidence.event(m, str(index), c)
                if e:
                    events.append(e)
                out.append(
                    dict(
                        id=index + 1,
                        expected=r["refund"],
                        domain=d,
                        kind=(e or {}).get("kind", "none"),
                        eligible=bool(e and e.get("auto_safe")),
                        order=(e or {}).get("order", ""),
                        amount=(e or {}).get("amount", ""),
                        purchase=(e or {}).get("purchase_minor"),
                    )
                )
            mail_jobs.enqueue(db, link, events, gmail.seal, True)
            mail_jobs.reconcile(db, owner, since, gmail.read)
            self.assertEqual(mail_jobs.reconcile(db, owner, since, gmail.read), 0)
            actual = dict(
                db.execute(
                    text(
                        "SELECT reference,expected_paise FROM refunds WHERE user_id=:u"
                    ),
                    dict(u=owner),
                ).all()
            )
            for record in out:
                record["added"] = record["order"] in actual
                if record["added"]:
                    self.assertEqual(record["expected"], "1")
                    self.assertEqual(actual[record["order"]], 64900)
            self.assertEqual(len(actual), sum(r["added"] for r in out))
            self.assertTrue(out[9]["added"] and out[11]["added"])
            print("Ledger replay:", Counter((r["expected"], r["added"]) for r in out))
            if os.getenv("V13_RESULTS"):
                Path(os.environ["V13_RESULTS"]).write_text(json.dumps(out, indent=2))
            trans.rollback()
