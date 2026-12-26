from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4
import base64
import io

from fastapi.testclient import TestClient
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Table, TableStyle
from reportlab.lib import colors
from sqlalchemy import text

from app import ledger, reconcile
from app.main import app


def fixture(password="", border=True):
    buffer = io.BytesIO()
    canvas = Canvas(buffer)
    rows = [
        ["Date", "Narration", "Chq./Ref.No.", "Withdrawal Amt.", "Deposit Amt."],
        ["10/12/26", "AMZN refund", "TX100", "", "1,000.50"],
        ["11/12/26", "Amazon", "TX101", "900", ""],
        ["12/12/26", "Salary", "TX102", "", "50000"],
        ["10/12/26", "AMZN refund", "TX100", "", "1,000.50"],
        ["13/12/26", "Return", "-", "", "100"],
    ]
    table = Table(rows, colWidths=[80, 110, 95, 105, 105])
    if border:
        table.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 1, colors.black)]))
    table.wrapOn(canvas, 510, 720)
    table.drawOn(canvas, 30, 570)
    canvas.save()
    if not password:
        return buffer.getvalue()
    writer = PdfWriter(clone_from=PdfReader(buffer))
    writer.encrypt(password, algorithm="AES-256")
    encrypted = io.BytesIO()
    writer.write(encrypted)
    return encrypted.getvalue()


class Reconcile(TestCase):
    def test_preview(self):
        owner = uuid4()
        rid = uuid4()
        with ledger.engine.connect() as db, TestClient(app) as client:
            url = "/api/v1/statements/pdf"
            self.assertEqual(client.post(url, json={}).status_code, 401)
            db.begin()
            app.dependency_overrides[ledger.current_user] = lambda: owner
            self.addCleanup(app.dependency_overrides.pop, ledger.current_user)
            with (
                patch.object(ledger, "engine") as engine,
                patch.object(reconcile, "observer") as observe,
                patch.object(reconcile.settings, "langfuse_public_key", True),
                patch.object(reconcile.settings, "langfuse_secret_key", True),
            ):
                engine.connect.side_effect = engine.begin.side_effect = lambda: (
                    nullcontext(db)
                )
                for uid, merchant, identity in [
                    (owner, "Amazon", rid),
                    (uuid4(), "Amazon", uuid4()),
                    (owner, "Amazon Pay", uuid4()),
                ]:
                    ledger.create_once(
                        uid,
                        identity,
                        ledger.Refund(
                            merchant=merchant,
                            expected_paise=100050 if merchant == "Amazon" else 10,
                        ),
                    )
                sample = base64.b64encode(fixture("abc")).decode()
                wrong = client.post(url, json=dict(pdf=sample, password="wrong"))
                self.assertEqual(wrong.status_code, 400)
                self.assertIn("Password", wrong.json()["detail"])
                for data in [
                    dict(pdf=sample, password="abc"),
                    dict(pdf=base64.b64encode(fixture(border=False)).decode()),
                ]:
                    response = client.post(url, json=data)
                    self.assertEqual(response.status_code, 200, response.text)
                    report = response.json()
                    self.assertEqual(
                        [report[k] for k in ["duplicates", "skipped", "invalid"]],
                        [1, 1, 1],
                        report,
                    )
                    entry, other = report["entries"]
                    self.assertEqual(entry["amount_paise"], 100050)
                    self.assertEqual([m["id"] for m in entry["matches"]], [str(rid)])
                    self.assertEqual(other["matches"], [])
                sample_preview = client.get("/api/v1/statements/sample")
                self.assertTrue(sample_preview.json()["sample"])
                self.assertEqual(sample_preview.headers["cache-control"], "no-store")
                del entry["matches"]
                db.execute(
                    text("UPDATE refunds SET merchant='Amazon India' WHERE id=:id"),
                    {"id": rid},
                )
                db.execute(
                    text("DELETE FROM merchant_vectors WHERE refund_id=:id"),
                    {"id": rid},
                )
                entry["description"] = "UPI Amazon refund"
                result = client.post("/api/v1/statements/match", json=entry).json()
                self.assertEqual(
                    result["entries"][0]["matches"][0]["reason"],
                    "Similar merchant text",
                )
                self.assertEqual(
                    db.scalar(
                        text("select received_paise from refunds where id=:id"),
                        {"id": rid},
                    ),
                    0,
                )
                self.assertEqual(
                    db.scalar(
                        text(
                            "select count(*) from merchant_vectors where user_id=:owner"
                        ),
                        {"owner": owner},
                    ),
                    2,
                )
                self.assertEqual(
                    set(
                        observe.return_value.start_observation.return_value.update.call_args.kwargs[
                            "metadata"
                        ]
                    ),
                    {"credits", "suggested", "duration_ms", "semantic"},
                )
                db.rollback()
