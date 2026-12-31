from contextlib import closing, contextmanager
from time import time
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from app import gmail, ledger, lifecycle, reconcile
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import text
from test_gmail import message


class LifecycleTest(TestCase):
    def test_history(self):
        from unittest.mock import MagicMock

        client = MagicMock()
        client.get.return_value.raise_for_status.return_value.json.side_effect = [
            {"messages": [{"id": "1"}, {"id": "2"}, {"id": "3"}]},
            message("Amazon payment successful for order #402-881"),
            message("Amazon return requested #402-881"),
            message("Amazon order confirmed #402-8812"),
        ]
        result = lifecycle.history(client, "402-881", "Amazon", None)
        self.assertEqual(set(result), {"Payment successful", "Return requested"})

    def test_group(self):
        from cryptography.fernet import Fernet

        self.enterContext(
            patch.object(gmail, "vault", return_value=Fernet(Fernet.generate_key()))
        )
        owner = uuid4()
        app.dependency_overrides[ledger.current_user] = lambda: owner
        self.addCleanup(app.dependency_overrides.pop, ledger.current_user)
        with (
            ledger.engine.connect() as db,
            patch.object(ledger, "engine") as engine,
            patch.object(gmail, "engine", engine),
            patch.object(reconcile, "start_trace", return_value=None),
            patch.object(reconcile, "embed", side_effect=FileNotFoundError),
            # Do not launch polling workers on this single rollback-only connection.
            closing(TestClient(app)) as c,
        ):
            db.begin()

            @contextmanager
            def nested():
                with db.begin_nested():
                    yield db

            engine.begin.side_effect = engine.connect.side_effect = nested
            notice = dict(
                id=str(uuid4()),
                merchant="Amazon",
                kind="refund",
                reference="ORD-12345",
                amount="2499",
                date="2026-12-12",
                start="2026-12-12",
                due="2026-12-23",
                timestamp=int(time()), supported=True, received_at_ms=int(time()*1000),
            )

            def credit(ref, amt, **kwargs):
                return {
                    **notice,
                    "id": str(uuid4()),
                    "kind": "credit",
                    "reference": ref,
                    "amount": amt,
                    "date": "2026-12-15",
                    **kwargs,
                }

            a, b, extra = (
                credit("UTR100", "1000"),
                credit("UTR101", "1499"),
                credit("UTR102", "1500"),
            )
            items = [
                notice,
                a,
                b,
                extra,
                credit("UTR200", "2499", order="OTHER123"),
                credit("UTR201", "2499", date="2026-12-10"),
                credit("UTR202", "2499", merchant=""),
            ]
            db.execute(
                text(
                    "INSERT INTO gmail_links(user_id,secret,report) VALUES (:u,:s,:r)"
                ),
                dict(
                    u=owner,
                    s=gmail.seal(dict(address="test@example.org")),
                    r=gmail.seal(dict(items=items)),
                ),
            )
            path = "/api/v1/gmail/"
            rows = c.get(path + "matches").json()
            self.assertTrue(rows[0]["matches"][0]["strong"])
            self.assertFalse(rows[3]["matches"])
            self.assertFalse(rows[4]["matches"])
            self.assertEqual(len(rows), 5)  # No merchant evidence on the last credit.
            body = dict(
                refund_id=notice["id"],
                new=True,
                prior_received=0,
                credits=[a["id"], extra["id"]],
            )
            self.assertEqual(c.post(path + "approve", json=body).status_code, 409)
            self.assertEqual(c.get("/api/v1/refunds").json(), [])
            body["credits"] = [a["id"], b["id"]]
            resp = c.post(path + "approve", json=body)
            self.assertEqual(resp.json(), {"received_paise": 249900})
            self.assertEqual(c.post(path + "approve", json=body).status_code, 409)
            saved = c.get("/api/v1/refunds").json()[0]
            self.assertEqual(len(saved["credits"]), 2)
            self.assertFalse(any(c["bank_email_match"] for c in saved["credits"]))
            self.assertEqual(saved["credits"][0]["source"], "Gmail")
            url = "/api/v1/refunds/" + notice["id"]
            for credit in saved["credits"]:
                self.assertEqual(
                    c.put(
                        url + "/credit",
                        json=dict(
                            **credit,
                            prior_received=saved["received_paise"],
                            linked=False,
                        ),
                    ).status_code,
                    200,
                )
                saved["received_paise"] -= credit["amount_paise"]
            self.assertEqual(
                c.put(url + "/confirmation", json={"received_paise": 100}).status_code,
                200,
            )
            self.assertEqual(
                c.get("/api/v1/refunds").json()[0]["manual_log"][0]["delta"], 100
            )
            body.update(new=False, prior_received=0, credits=[a["id"]])
            self.assertEqual(c.post(path + "approve", json=body).status_code, 409)
            body["prior_received"] = 100
            self.assertEqual(
                c.post(path + "approve", json=body).json(), {"received_paise": 100100}
            )
            db.rollback()
