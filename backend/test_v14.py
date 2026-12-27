"""Synthetic Gmail fixtures exercising delivery through the local queue."""

import unittest
import test_v13 as queue
from app import refund_evidence
from test_mail_evidence import amazon
import time


def notice(body, brand="Evergreen", domain=None):
    domain = domain or brand.lower() + ".test"
    m = amazon(body, sender=domain)
    m["payload"]["headers"][1]["value"] = f"{brand} <orders@{domain}>"
    m["internalDate"] = str(int(time.time() - 40) * 1000)
    return m


class FinalPolicy(unittest.TestCase):
    def setUp(self):
        self.q = queue.V13()
        self.q.setUp()
        self.addCleanup(self.q.doCleanups)

    def test_unfamiliar(self):
        q = self.q
        q.scan(
            {"initial": notice("We issued a refund of INR 921 for order #KT721901.")}
        )
        q.run_job()
        self.assertEqual(q.balance(), 0)
        for key, brand, amt, balance in [
            ("1", "Different", 921, 0),
            ("2", "Evergreen", 310, 31000),
            ("3", "Evergreen", 611, 92100),
        ]:
            m = queue.make(
                f"INR {amt} credited to your bank account for {brand} refund for order #KT721901. UTR: Z291048{key}",
                True,
                10 - int(key),
            )
            q.scan({key: m})
            q.run_job()
            self.assertEqual(q.balance(), balance)

    def test_queue(self):
        positive = [
            "We have refunded INR 137.25 to your card.",
            "Refund of ₹137.25 was processed today.",
            "Original price INR 400. Refund amount: INR 137.25. Refund issued.",
            "We sent Rs. 137.25 back to your bank.",
            "A partial refund of INR 137.25 has been initiated.",
            "Your refund has been issued. Amount: INR 137.25.",
            "INR 137.25 has been refunded. Please do not reply.",
            "We initiated a refund of INR 137.25. It will be credited within 4 days.",
            "We have reimbursed INR 137.25.",
            "Refund processed: INR 137.25.",
        ]
        negative = [
            "Refund of INR 137.25 will be processed.",
            "Refund issued? INR 137.25",
            "Your refund was issued but subsequently reversed. INR 137.25",
            "Refund issued. Shipping fee INR 137.25.",
            "Your refund of INR 137.25 failed.",
            "We refunded INR 137.25 and INR 500.",
            "Your refund of INR 137.25 has not been processed.",
            "Refund initiated. Original price INR 137.25.",
            "Please confirm whether you were refunded INR 137.25.",
            "You paid INR 137.25. Refund issued separately.",
        ]
        msgs = {}
        for brand in ["Evergreen", "Skyport", "Lakefront"]:
            for s in positive + negative:
                key = f"AB{100000 + len(msgs)}"
                msgs[key] = notice(f"Order #{key}. " + s, brand)
        q = self.q
        q.scan(msgs)
        q.run_job()
        self.assertEqual(
            q.scalar(
                "SELECT count(*) FROM refunds WHERE user_id=:u AND expected_paise=13725 AND right(reference,2)::int % 20 < 10"
            ),
            30,
        )
        self.assertEqual(q.scalar("SELECT count(*) FROM refunds WHERE user_id=:u"), 30)

    def test_identity(self):
        for domain in ["gmail.com", "other.test", "evergreen.test.example"]:
            m = notice("We refunded INR 500 for order #KT721901.", domain=domain)
            self.assertFalse(
                (refund_evidence.event(m, "m", None) or {}).get("auto_safe")
            )
