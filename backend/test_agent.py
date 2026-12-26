import json
from datetime import date
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app import agent, insights, ledger
from app.agent_tools import Filters, run_tool
from app.main import app


def calls(*functions):
    return {
        "role": "model",
        "parts": [
            {
                "thoughtSignature": "synthetic",
                "functionCall": {"name": name, "args": args, "id": str(i)},
            }
            for i, (name, args) in enumerate(functions)
        ],
    }


def done(text):
    return calls(("finish", {"answer": text}))


class AgentEvaluation(TestCase):
    today = date(2026, 12, 26)

    def setUp(self):
        self.rows = [
            insights.describe(r, self.today) for r in insights.sample(self.today)
        ]
        self.trace = self.enterContext(patch.object(agent.reconcile, "start_trace"))
        self.generate = self.enterContext(patch.object(agent, "generate"))

    def ask(self, q, **kwargs):
        return agent.run(
            agent.Ask(question=q, demo=True, **kwargs), self.rows, self.today
        )

    def test_parallel(self):
        args = dict(merchants=["Amazon", "Myntra"], months=3)
        self.generate.side_effect = [
            calls(("compare_merchants", args), ("prioritize_overdue_refunds", args)),
            done("Here's where I'd start. [E2] Here's how the merchants compare. [E1]"),
        ]
        result = self.ask(
            "Compare Amazon and Myntra for three months. Who should I follow up with first?"
        )
        self.assertEqual(result["via"], "Gemini agent")
        self.assertIn("Start with Myntra", result["text"])
        self.assertIn("₹1,499", result["text"])
        self.assertIn("2026-10", result["text"])
        self.assertEqual(result["items"][0]["id"], "Myntra-0")
        messages = self.generate.call_args.args[0]
        self.assertEqual(messages[1]["parts"][0]["thoughtSignature"], "synthetic")
        self.assertEqual(messages[2]["parts"][1]["functionResponse"]["id"], "1")
        for private in ["Myntra-0", "249900", "₹", "2026-10", "Swiggy"]:
            self.assertNotIn(private, json.dumps(messages, ensure_ascii=False))
        metadata = str(self.trace.return_value.update.call_args)
        self.assertNotIn("Myntra", metadata)
        self.assertIn("compare_merchants", metadata)

    def test_sequential(self):
        self.generate.side_effect = [
            calls(("prioritize_overdue_refunds", {})),
            calls(("generate_recovery_plan", {})),
            done("[E1] [E2]"),
        ]
        result = self.ask("Who should I follow up with and how?")
        self.assertEqual(
            result["tools"], ["prioritize_overdue_refunds", "generate_recovery_plan"]
        )
        self.assertIn("trace reference", result["text"])
        self.assertEqual(len(result["items"]), 1)

    def test_memory(self):
        self.generate.side_effect = [calls(("get_refunds", {})), done("[E1]")]
        result = self.ask("Show that one", history=["Who is late?"], focus="Myntra-0")
        self.assertEqual(len(result["items"]), 1)
        self.assertNotIn("Myntra-0", str(self.generate.call_args_list[0]))
        self.assertIn("Who is late?", str(self.generate.call_args_list[0]))

    def test_guards(self):
        for name, args in [
            ("send_message", {}),
            ("get_refunds", {"owner": "other"}),
            ("get_refunds", {"months": 63}),
            ("get_refunds", {"merchants": ["Fabricated"]}),
        ]:
            self.generate.return_value = calls((name, args))
            result = self.ask("How much is outstanding?")
            self.assertEqual(result["via"], "Local fallback")
            self.assertFalse(result["tools"])
        self.generate.side_effect = [
            calls(("get_refunds", {})),
            done("Send ₹5000 to bad.example [E1]"),
        ]
        result = self.ask("Show refunds")
        self.assertNotIn("bad.example", result["text"])
        self.assertIn("₹6,497", result["text"])

    def test_tools(self):
        def tool(name, **kwargs):
            return run_tool(name, Filters(**kwargs), self.rows, self.today)

        self.assertIn("2026-11", tool("analyze_refund_trends", last_month=True)["text"])
        self.assertIn(
            "2026-12-28", tool("predict_refund_arrival", merchants=["Amazon"])["text"]
        )
        self.assertIn(
            "Need a start date",
            tool("predict_refund_arrival", merchants=["Swiggy"])["text"],
        )
        self.assertEqual(tool("get_refunds", above=2499)["items"], [])
        self.assertEqual(
            tool("generate_recovery_plan", merchants=["Amazon"])["status"], "empty"
        )

    def test_outage_and_limit(self):
        self.generate.side_effect = httpx.ReadTimeout("test")
        self.assertIn("₹6,497", self.ask("How much is outstanding?")["text"])
        self.generate.side_effect = None
        self.generate.return_value = calls(("get_refunds", {}))
        self.generate.reset_mock()
        self.assertIn("stopped early", self.ask("Show refunds")["text"])
        self.assertEqual(self.generate.call_count, 2)

    def test_endpoint(self):
        with TestClient(app) as client:
            path = "/api/v1/insights/agent"
            self.assertEqual(
                client.post(path, json={"question": "hello"}).status_code, 401
            )
            owner = uuid4()
            app.dependency_overrides[ledger.current_user] = lambda: owner
            self.addCleanup(app.dependency_overrides.pop, ledger.current_user)
            self.assertEqual(
                client.post(
                    path, json={"question": "hello", "owner": str(uuid4())}
                ).status_code,
                422,
            )
            self.assertEqual(
                client.post(
                    path, json={"question": "hello", "history": ["x"] * 6}
                ).status_code,
                422,
            )
            self.generate.side_effect = [calls(("get_refunds", {})), done("[E1]")]
            with patch.object(insights, "records", return_value=[]) as db:
                response = client.post(path, json={"question": "Show refunds"})
                db.assert_called_once_with(owner)
                self.assertIn("no-store", response.headers["cache-control"])
                self.assertEqual(response.json()["items"], [])
