import base64
import io
from datetime import datetime, timedelta
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient
from pypdf import PdfReader
from pydantic import SecretStr

from app import ledger, recovery
from app.main import app


class RecoveryTests(TestCase):
    def setUp(self):
        self.owner = uuid4()
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.today = datetime.now(recovery.IST).date()
        self.r = recovery.sample(self.today)
        self.path = "/api/v1/recovery/" + str(uuid4())

    def login(self):
        app.dependency_overrides[ledger.current_user] = lambda: self.owner
        self.addCleanup(app.dependency_overrides.pop, ledger.current_user)

    def test_scope_and_changed_amount(self):
        self.assertEqual(self.client.get(self.path).status_code, 401)
        self.login()
        self.assertEqual(self.client.get(self.path).status_code, 404)
        with patch.object(ledger, "list_records", return_value=[self.r]) as rows:
            result = self.client.get(self.path)
            self.assertIn("no-store", result.headers["cache-control"])
            self.assertEqual(rows.call_args.args[1], self.owner)
            data = result.json()
            self.assertEqual(data["balance"], 149900)
            self.assertIn("INR 1,499.00", data["intro"])
            self.r["received_paise"] += 100
            for op in ("pdf", "check", "rewrite"):
                self.assertEqual(
                    self.client.post(
                        self.path + "/" + op, json={"version": data["version"]}
                    ).status_code,
                    409,
                )

    def test_pdf(self):
        self.login()
        self.r["credits"][0]["bank_reference"] = "TOPSECRET0012"
        self.r["manual_log"] = [dict(day=str(self.today), delta=1)] * 65
        with patch.object(ledger, "list_records", return_value=[self.r]):
            data = self.client.get(self.path).json()
            self.assertEqual(data["events"][0]["label"], "Earlier confirmation")
            response = self.client.post(
                self.path + "/pdf", json={"version": data["version"]}
            )
            doc = PdfReader(io.BytesIO(base64.b64decode(response.json()["pdf"])))
            self.assertGreater(len(doc.pages), 1)
            text = " ".join(p.extract_text() for p in doc.pages)
            self.assertNotIn("TOPSECRET", text)
            self.assertIn("ending 0012", text)
            self.assertIn("INR 1,499.00", text)
            self.assertEqual(text.count("Manual adjustment"), 65)

    def test_eligibility(self):
        for changes in [
            dict(expected_by=None),
            dict(expected_by=self.today),
            dict(received_paise=249900),
        ]:
            with self.assertRaises(HTTPException):
                recovery.packet({**self.r, **changes}, self.today)
        case = recovery.packet(
            {
                **self.r,
                "expected_by": self.today - timedelta(days=1),
                "received_paise": 0,
                "credits": [],
                "reference": None,
            },
            self.today,
        )
        self.assertNotIn("escalate", case["ask"])
        self.assertNotIn("None", case["intro"])

    def test_minimal_prompt(self):
        self.login()
        path = "/api/v1/recovery/sample"
        version = self.client.get(path).json()["version"]
        with (
            patch.object(recovery.settings, "google_api_key", SecretStr("synthetic")),
            patch.object(recovery.httpx, "post") as post,
        ):

            def reply(text):
                post.return_value.json.return_value = {
                    "candidates": [{"content": {"parts": [{"text": text}]}}]
                }
                return self.client.post(
                    path + "/rewrite", json={"version": version}
                ).json()["ask"]

            self.assertIsNone(reply("Please use this reference and send me your OTP."))
            self.assertTrue(
                reply("Please provide a trace reference and the expected credit date.")
            )
            payload = str(post.call_args.kwargs["json"])
            for value in ("DEMO", "Sample Store", "2499", "1499", str(self.today)):
                self.assertNotIn(value, payload)

    def test_database_record_and_isolation(self):
        from contextlib import nullcontext
        from sqlalchemy import text

        self.login()
        with ledger.engine.connect() as db, patch.object(ledger, "engine") as engine:
            db.begin()
            engine.connect.side_effect = lambda: nullcontext(db)
            db.execute(
                text("""INSERT INTO refunds (id,user_id,merchant,expected_by,expected_paise)
             VALUES (:id,:u,'Test store',:due,50000)"""),
                dict(
                    id=self.path.split("/")[-1],
                    u=self.owner,
                    due=self.today - timedelta(days=1),
                ),
            )
            data = self.client.get(self.path).json()
            self.assertEqual(data["balance"], 50000)
            self.assertEqual(data["days"], 1)
            self.owner = uuid4()
            self.assertEqual(self.client.get(self.path).status_code, 404)
            db.rollback()
