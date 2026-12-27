import os
import unittest
from unittest.mock import patch
from app import merchant_shadow as m

TEXT = "We issued a refund of INR 500 for order AB12345"
C = dict(kind="refund", auto_safe=True, supported=True, merchant="Shop",
         sender="shop.test", amount="500", order="AB12345")


class TestShadow(unittest.TestCase):
    def test_boundary(self):
        for p, result in [(.89999,"defer"),(.9,"validated_only"),(.98999,"validated_only"),
                          (.99,"would_add"),(float("nan"),"unavailable")]:
            self.assertEqual(m.route(p,TEXT,C["sender"],C),result)

    def test_evidence(self):
        for key, value in dict(kind="credit",amount="400",order="AB12346",
                               sender="other.test",auto_safe=False).items():
            self.assertEqual(m.route(1,TEXT,C["sender"],{**C,key:value}),"insufficient")
        self.assertEqual(m.route(1,TEXT+". Transfer failed",C["sender"],C),"blocked")

    def test_no_interference(self):
        from app.mail_reader import classify
        msg = {"payload":{"headers":[],"body":{}}}
        with patch("app.mail_reader._classify",return_value=C), patch.dict(os.environ,GMAIL_V9_SHADOW="1"):
            with patch.object(m,"observe",side_effect=RuntimeError):
                self.assertIs(classify(msg),C)

    @unittest.skipUnless(os.getenv("MERCHANT_V9_DIR"), "requires pinned encoder")
    def test_encoder(self):
        self.assertGreater(m.score(TEXT), m.score("Your order has shipped"))
