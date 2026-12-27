from unittest import TestCase
from app.mail_intent import evaluate
from app.mail_money import money


def check(text, domain="unseen-shop.example"):
    headers = [dict(name="From",value="sales@"+domain),
               dict(name="Authentication-Results",value="mx.google.com; dmarc=pass header.from="+domain)]
    return evaluate(headers,domain,text)


class GlobalTests(TestCase):
    def test_currency_is_preserved(self):
        for unit,code in [("AED 149.25","AED"),("149.25 AED","AED"),("١٤٩٫٢٥ د.إ","AED"),
                          ("USD 149.25","USD"),("€149.25","EUR"),("GBP 149.25","GBP"),
                          ("SAR 149.25","SAR"),("INR 149.25","INR")]:
            with self.subTest(unit=unit):
                r = check(f"We issued a refund of {unit} for order #UAE78214")
                self.assertEqual((r.decision,r.currency,r.amount_minor),("candidate",code,14925))
                self.assertEqual(r.amount_paise,14925 if code=="INR" else 0)

    def test_ambiguity(self):
        for t in ["$10","AED 40 and ₹500","AED 10.125","AED 0","CAD 5 AED 10",
                  "AED -10","AED 12,34","-AED 20","AED 10 and USD 10"]:
            self.assertIsNone(money(t),t)
        self.assertEqual(money("₹1,25,000.75"),("INR",12500075))

    def test_no_guessing(self):
        for body in ["أين استرداد المبلغ ١٤٩ درهم؟","تم إرجاع المبلغ ١٤٩ درهم",
                     "Can you confirm you issued a refund of AED 149?",
                     "We will issue a refund of AED 149",
                     "We issued a refund of AED 149 and USD 149"]:
            self.assertNotEqual(check(body+" for order #UAE78214").decision,"candidate")
