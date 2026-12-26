from contextlib import nullcontext
from datetime import date
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app import insights as tool
from app import ledger
from app.main import app


class Insights(TestCase):
    today = date(2026, 1, 10)

    def setUp(self):
        self.rows = [tool.describe(r, self.today) for r in tool.sample(self.today)]
        self.stats = tool.analyze(self.rows, self.today)

    def ask(self, text, **context):
        return tool.workflow.invoke(
            dict(
                rows=self.rows,
                today=self.today,
                query=tool.Query(question=text, **context),
            )
        )["answer"]

    def test_ledger(self):
        self.assertEqual(self.stats["closed"], 16)
        self.assertEqual(self.stats["partial"], 1)
        self.assertEqual(self.stats["overdue"], 149900)
        self.assertEqual(self.stats["balance"], 649700)
        self.assertEqual(self.stats["trends"][-2]["month"], "2025-12")
        self.assertIn("₹6,497", self.ask("How much is stuck in refunds?")["text"])
        self.assertIn(
            "₹1,499", self.ask("Which refunds should I follow up on today?")["text"]
        )
        self.assertIn(
            tool.cash(self.stats["trends"][-2]["recovered"]),
            self.ask("How much did I recover last month?")["text"],
        )
        self.assertEqual(
            self.ask("Which merchant delays my refunds most?")["intent"], "reliability"
        )
        self.assertTrue(self.ask("Show Amazon refunds above ₹1,000")["items"])
        self.assertTrue(
            all(
                i["expected"] > 100000 and i["merchant"] == "Amazon"
                for i in self.ask("Show Amazon refunds above ₹1,000")["items"]
            )
        )

    def test_forecast(self):
        merchants = {m["merchant"]: m for m in self.stats["merchants"]}
        self.assertEqual(merchants["Myntra"]["score"], 28.6)
        self.assertIsNone(merchants["Swiggy"]["score"])
        fs = {f["merchant"]: f for f in self.stats["forecasts"]}
        self.assertEqual(fs["Amazon"]["window"], [date(2026, 1, 12), date(2026, 1, 13)])
        self.assertIsNone(fs["Swiggy"]["window"])
        self.assertEqual(fs["Myntra"]["risk"], "Overdue")
        self.assertTrue(fs["Myntra"]["passed"])

    def test_history_and_corrections(self):
        r = tool.sample(self.today)[1]
        r.update(credits=[], manual_log=[])
        old = tool.describe(r, self.today)
        self.assertIsNone(old["duration"])
        self.assertIsNone(old["timely"])
        r.update(
            manual_log=[
                dict(day="2025-12-30", delta=r["received"] + 200),
                dict(day="2026-01-01", delta=-200),
            ]
        )
        stats = tool.analyze([tool.describe(r, self.today)], self.today)
        self.assertEqual(stats["trends"][-1]["recovered"], -200)
        self.assertEqual(stats["unknown"], 0)
        self.assertEqual(tool.analyze([], self.today)["balance"], 0)

    def test_chat(self):
        with patch.object(tool, "classify", return_value="unknown") as classify:
            first = self.ask("How much is outstanding for Amazon?")
            classify.assert_not_called()
            second = self.ask(
                "What about Myntra?", previous=first["intent"], context=first["context"]
            )
            self.assertIn("₹1,499", second["text"])
            self.assertIn(
                "2025-12",
                self.ask("What about Amazon?", previous="received", period="2025-12")[
                    "text"
                ],
            )
            self.assertNotIn(
                "Amazon",
                self.ask("What about Flipkart?", context="Amazon", previous="balance")[
                    "text"
                ],
            )
            self.assertEqual(self.ask("Show Flipkart refunds")["items"], [])
            self.assertEqual(
                self.ask("How much is outstanding?", gemini=True)["via"],
                "Local fallback",
            )
            classify.assert_called_once_with("How much is outstanding?")

    def test_scope(self):
        owner = uuid4()
        with (
            TestClient(app) as c,
            ledger.engine.connect() as db,
            patch.object(ledger, "engine") as engine,
        ):
            db.begin()
            engine.connect.side_effect = lambda: nullcontext(db)
            path = "/api/v1/insights"
            self.assertEqual(c.post(path, json={}).status_code, 401)
            app.dependency_overrides[ledger.current_user] = lambda: owner
            self.addCleanup(app.dependency_overrides.pop, ledger.current_user)
            for user in (owner, uuid4()):
                db.execute(
                    text(
                        "INSERT INTO refunds(user_id,merchant,expected_paise) VALUES(:u,'Test',12345)"
                    ),
                    dict(u=user),
                )
            result = c.post(path, json={})
            self.assertIn("no-store", result.headers["cache-control"])
            self.assertEqual(result.json()["balance"], 12345)
            self.assertEqual(
                c.post(path, json={"demo": True}).json()["balance"], 649700
            )
            self.assertEqual(
                c.post(path, json={"owner": str(uuid4())}).status_code, 422
            )
            db.rollback()
