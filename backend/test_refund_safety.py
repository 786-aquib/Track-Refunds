from unittest import TestCase
from test_v14 import notice
from app.refund_evidence import event


class MerchantSafety(TestCase):
    def test_unsafe_messages(self):
        for text in (
            "The vendor was reimbursed INR 299.",
            "We issued a refund of INR 299 last year.",
            "We issued a refund of INR 299 but the bank returned it to us.",
            "Customer comment: You refunded INR 299.",
            "A refund of INR 299 is processed only after verification.",
            "We refunded INR 299 as store credit.",
            "We refunded INR 299. This is a sample.",
            "Refund issued. Please pay INR 299 for collection.",
        ):
            with self.subTest(text=text):
                result = event(notice("Order TE802618. " + text), "fixture", None)
                self.assertFalse((result or {}).get("auto_safe"))

    def test_current(self):
        data = event(notice("Order TE802618. We refunded INR 299."), "fixture", None)
        self.assertTrue(data["auto_safe"])

    def test_candidate_queue(self):
        import os
        from unittest.mock import patch
        import test_v13

        self.enterContext(patch.dict(os.environ, GMAIL_V16="1"))
        q = test_v13.V13()
        q.setUp()
        self.addCleanup(q.doCleanups)
        q.scan(
            {
                "one": notice("Hemos reembolsado INR 340 por el pedido SV90711."),
                "two": notice("The supplier was refunded INR 300 for order SV95711."),
            }
        )
        self.assertTrue(q.run_job())
        self.assertEqual(
            q.scalar("SELECT sum(expected_paise) FROM refunds WHERE user_id=:u"), 34000
        )
        self.assertEqual(q.balance(), 0)
