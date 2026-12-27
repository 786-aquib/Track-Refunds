from datetime import datetime, timezone
from unittest import TestCase

import httpx2 as httpx

from app import mail_reader
from test_gmail import message


def amazon(body, subject="", sender="amazon.in"):
    raw = message(body)
    raw["payload"]["headers"] = [
        dict(name="Subject", value=subject),
        dict(name="From", value=f"Amazon <alerts@{sender}>"),
        dict(name="Authentication-Results", value=f"mx.google.com; dmarc=pass header.from={sender}"),
    ]
    return raw


class EvidenceTests(TestCase):
    def test_amazon_noise_does_not_reach_the_ledger_or_manual_queue(self):
        for body in (
            "Amazon refund approved for order #ABC-12345. Check back for the amount.",
            "Your Amazon order was successfully processed for INR 2,499. See refund policy.",
            "Amazon return initiated for order #ABC-12345. Purchase total INR 200. Refund after inspection.",
            "Amazon refund of INR 500 will be initiated after return pickup for order #ABC-12345.",
            "Amazon refund of INR 500 not initiated for order #ABC-12345.",
            "Amazon refund of INR 500 initiated for order #ABC-12345. Refund of INR 800 initiated.",
            "Amazon refund of INR 500 initiated for order #ABC-12345. Order #XYZ-33333.",
            "Amazon refund request received for order #ABC-12345. INR 300.",
            "Amazon sale: cashback credited to your bank account INR 200. UTR: 12345678.",
            "If your refund of INR 300 was issued for Amazon order #ABC-12345 check status here.",
            "Amazon refund initiated. Original price INR 700. Order #ABC-12345.",
        ):
            with self.subTest(body=body):
                result = mail_reader.classify(amazon(body))
                self.assertFalse(result and result["supported"])

    def test_verified_sender_can_supply_missing_store_name(self):
        raw = amazon("Your refund of INR 599 has been issued for order #ABC-12345.")
        result = mail_reader.classify(raw)
        self.assertEqual(result["merchant"], "Amazon")
        self.assertTrue(result["auto_safe"])
        raw["payload"]["headers"].pop()
        self.assertFalse(mail_reader.classify(raw)["auto_safe"])

    def test_receipt_uses_gmail_instant_not_header_body_or_scan_day(self):
        raw = amazon(
            "Amazon refund of INR 2499 initiated on 25 December 2026 for order #ABC-12345.",
            "Amazon refund of INR 2,499 for order #ABC-12345",
        )
        raw["payload"]["headers"].append(dict(name="Date", value="Mon, 21 Dec 2026 09:30:00 GMT"))
        instant = datetime(2026, 12, 26, 18, 35, 44, 123000, tzinfo=timezone.utc)
        raw["internalDate"] = str(int(instant.timestamp() * 1000))
        item = mail_reader.classify(raw)
        self.assertTrue(item["auto_safe"])
        self.assertEqual(item["start"], "2026-12-25")
        self.assertEqual(item["date"], "2026-12-27")
        self.assertEqual(mail_reader.receipt_time(item), instant)

    def test_mismatched_sender_and_future_credit_are_never_proof_of_payment(self):
        text = "Amazon refund of INR 750 issued for order #ABC-12345. Will be credited to your bank. UTR: 12345678"
        self.assertEqual(mail_reader.classify(amazon(text))["kind"], "refund")
        self.assertFalse(mail_reader.classify(amazon(text, sender="gmail.com"))["auto_safe"])

    def test_old_suggestions_rescan_without_restoring_dismissed_messages(self):
        now = 1800000000
        previous = dict(merchant_v2=True, history_id="1", full_check=now, seen={"weak":now-2,"good":now-3,"hidden":now-4},
                        items=[{"timestamp":now-2}, {"timestamp":now-3}])
        def google(req):
            key = req.url.path.split("/")[-1]
            if key == "profile":
                return httpx.Response(200,json={"historyId":"2"})
            if key == "messages":
                return httpx.Response(200,json={"messages":[{"id":k} for k in previous["seen"]]})
            self.assertIn(key, ("weak","good"))
            raw = amazon("Amazon refund initiated for order #ABC-12345." if key == "weak" else
                         "Amazon refund of INR 200 issued for order #ABC-12345.")
            raw["internalDate"] = str(previous["seen"][key] * 1000)
            return httpx.Response(200,json=raw)
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            result = mail_reader.discover(client, previous, now)
        self.assertEqual(result["read"], 2)
        self.assertEqual([i["amount"] for i in result["items"]], ["200"])
