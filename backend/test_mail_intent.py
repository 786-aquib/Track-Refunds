from unittest import TestCase
from unittest.mock import patch

from app import mail_intent as mi
from mail_challenge import evaluate_suites


class IntentRegression(TestCase):
    def test_synthetic_regressions(self):
        results = evaluate_suites()
        self.assertEqual(sum(r["total"] for r in results), 133)
        for result in results:
            self.assertEqual(result["hits"], result["selected"])
            self.assertEqual(result["correct"], result["total"])
        self.assertGreaterEqual(sum(r["hits"] for r in results), 25)

    def test_no_unauthenticated_candidates(self):
        with patch.object(mi, "predict") as predict:
            result = mi.evaluate([], "store.example", "We issued a refund of INR 749 for order #HJ849201")
            self.assertEqual(result.decision, "unauthenticated")
            predict.assert_not_called()

    def test_no_invalid_similarity(self):
        headers = [{"name":"From","value":"sales@store.example"},
                   {"name":"Authentication-Results","value":"mx.google.com; dmarc=pass header.from=store.example"}]
        with patch.object(mi, "similarity", return_value=float("nan")):
            result = mi.evaluate(headers, "store.example", "We issued a refund of INR 749 for order #HJ849201")
            self.assertEqual(result.decision, "disagreement")
