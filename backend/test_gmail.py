import base64
import time
from contextlib import nullcontext
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4
import httpx2 as httpx
from fastapi.testclient import TestClient
from cryptography.fernet import Fernet
from pydantic import SecretStr
from sqlalchemy import text
from app import gmail, mail_reader
from app.auth import current_user
from app.main import app


def message(body, age=0):
    return dict(
        internalDate=str(int(time.time() - age) * 1000),
        payload=dict(
            mimeType="text/html",
            headers=[{"name": "From", "value": "Account <sender@example.org>"}],
            body={"data": base64.urlsafe_b64encode(body.encode()).decode()},
        ),
    )


notice = "<b>Amazon</b> refund of INR 2,499 for order #402-881 initiated on 25 December 2026. Will be credited to your bank within 5-7 business days. Ref: BANK0004"
credit = "INR 1,000.50 credited to your bank account for Amazon refund. UTR: TEST12345. Balance INR 5,000."


class GmailTest(TestCase):
    def test_classify(self):
        draft = mail_reader.classify(message(notice))
        self.assertEqual(
            (draft["kind"], draft["due"], draft["amount"]),
            ("refund", "2027-01-05", "2499"),
        )
        bank = mail_reader.classify(message(credit))
        self.assertEqual(
            (bank["kind"], bank["amount"], bank["reference"]),
            ("credit", "1000.50", "TEST12345"),
        )
        self.assertIsNone(mail_reader.classify(message("OTP: 000123 " + notice)))
        self.assertIsNone(mail_reader.classify(message("INR 5,000 salary credited")))

    def test_unlisted_merchant_review(self):
        raw = message("Your PEPPER refund of INR 2499 for order #402-881 has been initiated successfully. Refund details Merchant PEPPER Order #402-881")
        raw["payload"]["headers"].append(dict(name="Subject", value="PEPPER refund of INR 2,499 for order #402-881"))
        item = mail_reader.classify(raw)
        self.assertEqual((item["merchant"], item["amount"], item["reference"]), ("PEPPER", "2499", "402-881"))
        self.assertFalse(item["auto_safe"])
        self.assertIsNone(mail_reader.suggested_merchant("Your refund initiated", ""))
        self.assertIsNone(mail_reader.suggested_merchant("ABC refund initiated", "Merchant XYZ Order ID"))
        self.assertEqual(mail_reader.suggested_merchant("", "Merchant Green Shop Order ID"), "Green Shop")

    def test_contextual_review_only(self):
        examples = [
            ("Your money is on its way back. INR 450 for order #12345", "", "450"),
            ("₹1,299 is on its way back to your card for order #42001", "", "1299"),
            ("Razorpay processed a refund of INR 700 on behalf of Urban Cart for order #98765", "Urban Cart", "700"),
            ("Purchase ₹4,999 charges ₹500 Amount returning to your account ₹4,499", "", "4499"),
            ("Amazon partial refund approved for order #12345. Purchase amount INR 900", "Amazon", ""),
            ("Amazon refund approved for order #402-881. INR 100 or INR 200", "Amazon", ""),
            ("Refund approved for order #402-881. Check your bank.", "", ""),
            ("Amazon refund initiated. Refund amount: INR 500. Purchase INR 2,000", "Amazon", "500"),
        ]
        for body, merchant, amount in examples:
            with self.subTest(body=body):
                item = mail_reader.classify(message(body))
                self.assertEqual((item["merchant"], item["amount"]), (merchant, amount))
                self.assertFalse(item["auto_safe"])
                self.assertEqual(item["kind"], "refund")
        for body in ["Amazon refund request was rejected INR 500", "OTP for refund initiated INR 100",
                     "Earn money back with your next purchase of INR 500", "Return window closes tomorrow"]:
            self.assertIsNone(mail_reader.classify(message(body)))

    def test_full_flow(self):
        owner = uuid4()
        urls = []
        address = "demo@example.org"

        def google(req):
            urls.append(req.url.path)
            path = req.url.path

            def ok(**kwargs):
                return httpx.Response(200, json=kwargs)

            if path == "/token":
                form = parse_qs(req.content.decode())
                if form["grant_type"] == ["authorization_code"]:
                    self.assertIn("code_verifier", form)
                return ok(
                    refresh_token="test-refresh",
                    access_token="test-access",
                    token_type="Bearer",
                    expires_in=3600,
                    scope=gmail.SCOPE,
                )
            self.assertEqual(req.headers["authorization"], "Bearer test-access")
            if path.endswith("/profile"):
                return ok(emailAddress=address)
            if path.endswith("/messages"):
                self.assertIn("after:", req.url.params["q"])
                if "pageToken" not in req.url.params:
                    return ok(messages=[dict(id="a")], nextPageToken="more")
                return ok(messages=[dict(id=x) for x in "bcde"])
            return ok(
                **message(
                    credit if path.endswith("/b") else "Refund approved for order #12345" if path.endswith("/e") else notice,
                    31 * 86400 if path.endswith("/d") else 60,
                )
            )

        original = gmail.OAuth2Client

        def oauth(*args, **kwargs):
            return original(*args, **kwargs, transport=httpx.MockTransport(google))

        with (
            gmail.engine.connect() as db,
            patch.object(gmail, "engine") as engine,
            patch.object(gmail, "OAuth2Client", oauth),
            patch.object(
                gmail.settings,
                "gmail_encryption_key",
                SecretStr(Fernet.generate_key().decode()),
            ),
            patch.object(
                gmail.settings, "gmail_client_secret", SecretStr("test-secret")
            ),
            patch.object(gmail.settings, "gmail_client_id", "test"),
        ):
            db.begin()
            engine.begin.side_effect = engine.connect.side_effect = lambda: nullcontext(
                db
            )
            c = TestClient(app, base_url="http://127.0.0.1:8000")
            self.addCleanup(c.close)
            path = "/api/v1/gmail/"
            self.assertEqual(c.get(path + "status").status_code, 401)
            app.dependency_overrides[current_user] = lambda: owner
            self.addCleanup(app.dependency_overrides.pop, current_user)
            link = c.post(path + "connect").json()["url"]
            resp = c.get(link, follow_redirects=False)
            query = parse_qs(urlsplit(resp.headers["location"]).query)
            self.assertEqual(query["scope"], [gmail.SCOPE])
            self.assertEqual(query["code_challenge_method"], ["S256"])
            self.assertEqual(c.get(link, follow_redirects=False).status_code, 400)
            params = {"state": query["state"][0], "code": "dummy"}
            self.assertIn(
                "expired", TestClient(app).get(path + "callback", params=params).text
            )
            page = c.get(path + "callback", params=params).text
            pin = page.split("<h2>")[-1].split("<")[0]
            self.assertTrue(pin.isdigit())
            self.assertFalse(c.get(path + "status").json()["connected"])
            self.assertEqual(c.post(path + "pair", json={"code": pin}).status_code, 200)
            self.assertEqual(c.post(path + "pair", json={"code": pin}).status_code, 400)
            self.assertIn("expired", c.get(path + "callback", params=params).text)
            self.assertFalse(c.get(path + "status").json()["monitoring"])
            self.assertEqual(c.post(path + "scan").status_code, 200)
            status = c.get(path + "status").json()
            self.assertEqual(status["incomplete"], [])
            self.assertEqual((status["count"], len(status["items"])), (4, 2))
            self.assertNotIn("test-refresh", str(status))
            encrypted = db.execute(
                text("SELECT secret,report FROM gmail_links WHERE user_id=:u"),
                {"u": owner},
            ).one()
            self.assertNotIn(b"test-refresh", encrypted.secret)
            self.assertNotIn(b"Amazon", encrypted.report)
            self.assertEqual(
                c.post(path + "monitor", json={"enabled": True}).status_code, 200
            )
            # Exercise only this synthetic mailbox, even in a populated local DB.
            gmail.scan(owner, automatic=True)
            self.assertEqual(sum(x.endswith("/messages/a") for x in urls), 1)
            self.assertTrue(c.get(path + "status").json()["monitoring"])
            # A reconnect may renew the same mailbox, never silently switch it.
            address = "other@example.org"
            other = c.post(path + "connect", json={"platform": "native", "reconnect": True}).json()
            location = c.get(other["url"], follow_redirects=False).headers["location"]
            state = parse_qs(urlsplit(location).query)["state"][0]
            page = c.get(path + "callback", params={"state": state, "code": "dummy"})
            bad_pin = page.text.split("<h2>")[-1].split("<")[0]
            self.assertEqual(c.post(path + "pair", json={"code": bad_pin}).status_code, 409)
            address = "demo@example.org"
            self.assertEqual(c.get(path + "status").json()["address"], address)
            cancelled = c.post(path + "connect", json={"platform":"web","reconnect":True}).json()
            location = c.get(cancelled["url"], follow_redirects=False).headers["location"]
            cancelled_state = parse_qs(urlsplit(location).query)["state"][0]
            denied = c.get(path + "callback", params={"state":cancelled_state, "error":"access_denied"})
            self.assertIn("cancelled", denied.text)
            self.assertEqual(c.get(path + "status").json()["items"], status["items"])
            for platform, target in [
                ("web", "https://backsy-refunds.vercel.app/gmail-return"),
                ("native", "com.aquibmahmood.backsy://gmail"),
            ]:
                connection = c.post(path + "connect", json={
                    "platform": platform, "reconnect": True,
                }).json()
                redirect = c.get(connection["url"], follow_redirects=False)
                state = parse_qs(urlsplit(redirect.headers["location"]).query)["state"][0]
                page = c.get(path + "callback", params={"state": state, "code": "dummy"})
                pin = page.text.split("<h2>")[-1].split("<")[0]
                self.assertIn(target + "#" + connection["flow"] + "." + pin, page.text)
                self.assertNotIn("test-refresh", page.text)
                self.assertEqual(c.post(path + "pair", json={"code": pin}).status_code, 200)
                self.assertEqual(c.post(path + "pair", json={"code": pin}).status_code, 400)
                after = c.get(path + "status").json()
                self.assertTrue(after["monitoring"])
                self.assertEqual(after["items"], status["items"])
            c.post(path + "dismiss", json={"id": status["items"][0]["id"]})
            self.assertEqual(len(c.get(path + "status").json()["items"]), 1)
            app.dependency_overrides[current_user] = lambda: uuid4()
            self.assertFalse(c.get(path + "status").json()["connected"])
            app.dependency_overrides[current_user] = lambda: owner
            self.assertEqual(c.post(path + "clear").status_code, 200)
            clean = c.get(path + "status").json()
            self.assertTrue(clean["connected"])
            self.assertFalse(clean["monitoring"])
            self.assertEqual((clean["count"],clean["items"]), (0, []))
            self.assertEqual(c.post(path + "disconnect").status_code, 200)
            self.assertFalse(c.get(path + "status").json()["connected"])
            db.rollback()


class PrivacyTests(TestCase):
    def test_expiry_boundary(self):
        now = gmail.DAYS + 100
        data = {"seen":{"old":99,"current":100},"items":[{"timestamp":99},{"timestamp":100}]}
        assert gmail.recent(data,now) == {"seen":{"current":100},"items":[{"timestamp":100}]}


class IncrementalTest(TestCase):
    def test_no_change_then_history_expiry(self):
        calls = []

        def google(req):
            method = req.url.path.split("/")[-1]
            calls.append(method)
            if method == "history" and req.url.params["startHistoryId"] == "102":
                return httpx.Response(404)
            return httpx.Response(200, json=dict(historyId="102" if method == "history" else "101"))

        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            before = mail_reader.discover(client, {})
            self.assertEqual(calls, ["profile", "messages"])
            unchanged = mail_reader.discover(client, before)
            self.assertEqual(calls[2:], ["history"])
            self.assertEqual(unchanged["history_id"], "102")
            mail_reader.discover(client, unchanged)
            self.assertEqual(calls[3:], ["history", "profile", "messages"])

    def test_legacy_skips_rechecked_once_without_restoring_dismissals(self):
        now = int(time.time())
        calls = []
        def google(req):
            key = req.url.path.split("/")[-1]
            calls.append(key)
            return httpx.Response(200, json={
                "profile": {"historyId": "12"}, "history": {"historyId": "12"},
                "messages": {"messages": [{"id": "miss"}, {"id": "dismissed"}]},
                "miss": message("Refund initiated INR 2499 Merchant PEPPER Order #402-881", 60),
                "dismissed": message(notice, 60),
            }[key])
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            old = dict(seen={"miss": now-60, "dismissed": now-60}, history_id="10", full_check=now)
            updated = mail_reader.discover(client, old, now)
            self.assertEqual([i["merchant"] for i in updated["items"]], ["PEPPER"])
            self.assertEqual(mail_reader.discover(client, updated, now)["read"], 0)
            self.assertEqual(calls.count("miss"), 1)

    def test_changed_mail_is_filtered_and_seen_ids_are_skipped(self):
        calls = []

        def google(req):
            method = req.url.path.split("/")[-1]
            calls.append(method)
            return httpx.Response(200, json={
                "history": {"history": [{"id": "12"}]},
                "profile": {"historyId": "12"},
                "messages": {"messages": [{"id": "old"}, {"id": "new"}]},
                "new": message(credit, 60),
            }[method])

        now = int(time.time())
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            result = mail_reader.discover(client, dict(
                merchant_v2=True, seen={"old": now}, history_id="10", full_check=now))
        self.assertEqual(calls, ["history", "profile", "messages", "new"])
        self.assertEqual(result["read"], 1)
        self.assertEqual(result["history_id"], "12")


class GmailResponseTests(TestCase):
    def test_empty_projection_retries_same_search(self):
        calls = []
        def google(request):
            if request.url.path.endswith("/profile"):
                return httpx.Response(200, json={"historyId": "10"})
            calls.append(dict(request.url.params))
            if len(calls) == 1:
                return httpx.Response(200, content=b"")
            return httpx.Response(200, json={"resultSizeEstimate": 0})
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            report = mail_reader.discover(client, {})
        self.assertEqual(report["read"], 0)
        self.assertEqual(report["history_id"], "10")
        self.assertIn("resultSizeEstimate", calls[0].pop("fields"))
        self.assertEqual(calls[0], calls[1])

    def test_invalid_response_never_commits_empty_scan(self):
        calls = []
        def google(request):
            calls.append(request)
            return httpx.Response(200, content=b"<html>error</html>")
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            with self.assertRaises(ValueError):
                mail_reader.discover(client, {})
        self.assertEqual(len(calls), 2)

    def test_does_not_retry_permission_errors(self):
        calls = []
        def google(request):
            calls.append(request)
            return httpx.Response(403)
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            with self.assertRaises(httpx.HTTPStatusError):
                mail_reader.discover(client, {})
        self.assertEqual(len(calls), 1)


class ReturnedNoticeTest(TestCase):
    body = ("We cancelled the shipment and sent ₹1,230.00 back to your original payment method. "
            "Your bank may take 3–5 business days. Merchant – Hill Shop - Order ID – DEMO-2431 "
            "- Original order value – ₹1,430 - Non-refundable delivery charges – ₹200 "
            "- Amount returned – ₹1,230.00")

    def test_no_payment_or_conflicting_notices(self):
        for body in (self.body.replace("returned – ₹1,230", "returned – ₹1,231"),
                     self.body + " Order #TEST-3333", "Refund failed. " + self.body,
                     self.body.replace("and sent", "and never sent")):
            item = mail_reader.classify(message(body))
            self.assertFalse(item and item["supported"])

    @patch.dict("os.environ", GMAIL_V13="1", GMAIL_V16="1")
    def test_seen_notice_recovers_once_without_settling_or_reappearing(self):
        now = int(time.time())
        raw = message(self.body, 10)
        raw["payload"]["headers"] = [dict(name="From", value="shop@gmail.com"),
            dict(name="Authentication-Results", value="mx.google.com; dmarc=pass header.from=gmail.com")]
        def google(req):
            return httpx.Response(200, json={
                "profile": {"historyId": "7"}, "history": {"historyId": "7"},
                "messages": {"messages": [{"id": "old"}]}, "old": raw
            }[req.url.path.split("/")[-1]])
        with httpx.Client(transport=httpx.MockTransport(google)) as client:
            state = mail_reader.discover(client, dict(merchant_v2=True, seen={"old": now-10}), now)
            item, = state["items"]
            self.assertEqual((item["merchant"], item["amount"], item["order"], item["timeline"]),
                             ("Hill Shop", "1230.00", "DEMO-2431", "3-5 business days"))
            self.assertTrue(item["review_notice"])
            self.assertEqual(item["kind"], "refund")
            self.assertFalse(item["auto_safe"])
            self.assertEqual(state["_events"], [])
            state["items"] = []
            self.assertFalse(mail_reader.discover(client, state, now)["items"])
