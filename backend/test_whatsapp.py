import hmac
import json
import time
from unittest import TestCase
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import SecretStr

from app import whatsapp as wa
from app.main import app


class WebhookTests(TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.enterContext(patch.multiple(
            wa.settings, whatsapp_link_key=None, whatsapp_verify_token=SecretStr("verify"),
            whatsapp_app_secret=SecretStr("test"), whatsapp_test_sender=SecretStr("123"),
            whatsapp_access_token=SecretStr("mock"), whatsapp_phone_id="456",
            whatsapp_graph_version="v1.0"))
        self.reply = self.enterContext(patch.object(wa, "reply", return_value=True))
        self.enterContext(patch.dict(wa._seen, clear=True))

    def send(self, sender="123", phone="456", age=1, body="ping", key=b"test"):
        msg = {"type": "text", "text": {"body": body}, "id": "example",
               "from": sender, "timestamp": str(int(time.time()) - age)}
        value = {"messaging_product": "whatsapp", "metadata": {"phone_number_id": phone},
                 "messages": [msg]}
        raw = json.dumps({"object": "whatsapp_business_account",
                          "entry": [{"changes": [{"field": "messages", "value": value}]}]}).encode()
        sig = "sha256=" + hmac.digest(key, raw, "sha256").hex()
        return self.client.post(wa.PATH, content=raw, headers={"X-Hub-Signature-256": sig})

    def test_challenge(self):
        params = {"hub.mode": "subscribe", "hub.verify_token": "verify", "hub.challenge": "00123"}
        self.assertEqual(self.client.get(wa.PATH, params=params).text, "00123")
        params["hub.verify_token"] = "wrong"
        self.assertEqual(self.client.get(wa.PATH, params=params).status_code, 403)

    def test_off_by_default(self):
        with patch.object(wa.settings, "whatsapp_app_secret", None):
            self.assertEqual(self.send().status_code, 404)

    def test_reject_unsigned_or_invalid(self):
        self.assertEqual(self.client.post(wa.PATH, content=b"{}").status_code, 403)
        self.assertEqual(self.send(key=b"bad").status_code, 403)
        self.reply.assert_not_called()

    def test_filter(self):
        for options in [dict(sender="789"), dict(phone="123"), dict(age=500), dict(body="balance")]:
            self.assertEqual(self.send(**options).status_code, 200)
        self.reply.assert_not_called()

    def test_duplicate(self):
        for _ in range(2):
            self.assertEqual(self.send().status_code, 200)
        self.reply.assert_awaited_once_with("v1.0", "456", "123", "mock")

    def test_retry(self):
        self.reply.side_effect = [False, True]
        self.assertEqual(self.send().status_code, 503)
        self.assertEqual(self.send().status_code, 200)


class ChatTests(TestCase):
    def setUp(self):
        from contextlib import contextmanager
        from uuid import uuid4
        from app import wa_chat
        from app.auth import current_user

        self.owner, self.other = uuid4(), uuid4()
        self.phone = "15550000123"
        self.wa = wa_chat
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.enterContext(patch.multiple(
            wa.settings, whatsapp_verify_token=SecretStr("verify"),
            whatsapp_app_secret=SecretStr("test"), whatsapp_test_sender=SecretStr(self.phone),
            whatsapp_access_token=SecretStr("mock"), whatsapp_phone_id="456",
            whatsapp_graph_version="v1.0", whatsapp_link_key=SecretStr("K"*32)))
        self.db = self.enterContext(wa_chat.engine.connect())
        self.db.begin()

        @contextmanager
        def connection():
            with self.db.begin_nested():
                yield self.db

        mock = self.enterContext(patch.object(wa_chat, "engine"))
        mock.begin.side_effect = mock.connect.side_effect = connection
        self.path = "/api/v1/whatsapp/"
        self.assertEqual(self.client.get(self.path+"status").status_code, 401)
        self.enterContext(patch.dict(app.dependency_overrides, {current_user: lambda: self.owner}))

    def pair(self):
        return self.client.post(self.path+"pair", json={"phone":self.phone,"consent":True}).json()["code"]

    def ask(self, body, mid=None, sender=None, image=False):
        from uuid import uuid4
        return self.wa.dispatch(sender or self.phone, mid or str(uuid4()), body, int(time.time())+1, image)

    def link(self):
        self.assertIn("Connected", self.ask("LINK "+self.pair()))

    def test_pair_controls(self):
        self.assertEqual(self.client.post(self.path+"pair",json={"phone":self.phone}).status_code,400)
        self.assertEqual(self.client.post(self.path+"pair",json={"phone":"15550000456","consent":True}).status_code,403)
        old = self.pair()
        new = self.pair()
        self.assertIn("invalid",self.ask("LINK "+old))
        self.assertIn("invalid",self.ask("LINK "+new,sender="15550000456"))
        self.assertIn("Connected",self.ask("LINK "+new))
        self.assertTrue(self.client.get(self.path+"status").json()["linked"])
        self.assertIn("disconnected",self.ask("STOP"))
        self.assertIn("invalid",self.ask("LINK "+new))
        self.assertIn("Welcome",self.ask("Pending"))

    def test_expiry_and_delete(self):
        from sqlalchemy import text
        code = self.pair()
        self.db.execute(text("UPDATE whatsapp_links SET expires=now() WHERE user_id=:u"),dict(u=self.owner))
        self.assertIn("invalid",self.ask("link "+code))
        self.link()
        self.db.execute(text("DELETE FROM profiles WHERE user_id=:u"),dict(u=self.owner))
        self.assertFalse(self.wa.connected(self.phone))

    def test_refunds_and_isolation(self):
        from sqlalchemy import text
        self.link()
        self.db.execute(text("""INSERT INTO refunds(user_id,merchant,expected_paise,received_paise,expected_by)
            VALUES (:u,'Hill Shop',123000,20000,current_date-2),(:v,'Secret Merchant',999,0,current_date-2)"""),
            dict(u=self.owner,v=self.other))
        self.assertNotIn("Secret Merchant",self.ask("pending"))
        self.assertIn("1,030.00",self.ask("overdue"))
        self.assertIn("200.00",self.ask("received"))
        self.assertIn("no bank email match",self.ask("Bank Hill Shop"))
        self.assertIn("Hill Shop",self.ask("Did I receive ₹1,230?"))
        self.assertIn("Hill Shop",self.ask("Bank INR 200"))
        self.assertIn("No matching",self.ask("Did I receive ₹999?"))
        self.assertIn("Draft only",self.ask("Draft Hill Shop"))
        self.assertIn("Hill Shop",self.ask("Did I receive my Hill Shop refund?"))
        self.assertIn("No new scan",self.ask("sync"))
        self.client.post(self.path+"disconnect",json={})
        self.assertIn("Welcome",self.ask("pending"))

    def test_preview_and_idempotency(self):
        self.link()
        msg = "Amazon refund of INR 500 initiated for order #ABC-123."
        self.assertIn("TRACK 500 ABC-123 Amazon", self.ask(msg))
        self.assertIn("No matching",self.ask("pending"))
        self.assertIn("Nothing saved",self.ask("TRACK 500 ABC-123 Amazon", image=True))
        self.assertIn("pending",self.ask("TRACK 500 ABC-123 Amazon","event"))
        self.assertIsNone(self.ask("TRACK 500 ABC-123 Amazon","event"))
        self.assertIn("duplicate",self.ask("TRACK 500 ABC-123 Amazon"))
        self.assertIn("500.00",self.ask("pending"))

    def test_signed_webhook(self):
        self.link()
        self.assertIn("pending",self.ask("TRACK 100 TX123 Metro"))
        with patch.object(wa,"reply",return_value=True) as reply:
            resp = WebhookTests.send(self, sender=self.phone, body="pending", age=0)
            self.assertEqual(resp.status_code,200)
            self.assertIn("Metro",reply.await_args.args[-1])

    def test_confirmed_bank_only_and_gmail_queue(self):
        from sqlalchemy import text
        self.link()
        args = dict(u=self.owner)
        args["id"] = self.db.scalar(text("""INSERT INTO refunds(user_id,merchant,expected_paise,received_paise)
            VALUES (:u,'Metro',30000,12000) RETURNING id"""),args)
        self.db.execute(text("""INSERT INTO statement_credits(user_id,refund_id,bank_reference,posted_on,
            amount_paise,source,gmail_received_at) VALUES (:u,:id,'TEST0001',current_date,12000,'Gmail',now())"""),args)
        self.assertIn("no bank email match",self.ask("bank metro"))
        self.db.execute(text("""INSERT INTO refund_activity(user_id,refund_id,merchant,reference,kind,
            posted_on,amount_paise,balance_paise,gmail_received_at)
            VALUES (:u,:id,'Metro','credit:TEST0001','partial',current_date,12000,18000,now())"""),args)
        self.assertIn("bank email matched ₹120.00",self.ask("bank metro"))
        self.db.execute(text("""INSERT INTO gmail_links(user_id,secret,monitoring,next_scan)
            VALUES (:u,'fake',true,now()+interval '1 day')"""),args)
        self.assertIn("queued",self.ask("sync"))
        self.assertTrue(self.db.scalar(text("SELECT next_scan<=now() FROM gmail_links WHERE user_id=:u"),args))

    def test_unlinked_photo_ignored_then_preview_only(self):
        raw = json.dumps({"object":"whatsapp_business_account","entry":[{"changes":[
            {"field":"messages","value":{"metadata":{"phone_number_id":"456"},
             "messaging_product":"whatsapp","messages":[{"id":"photo1","type":"image","from":self.phone,
             "timestamp":str(int(time.time())),"image":{"id":"123"}}]}}]}]})
        def photo(data):
            sig = "sha256="+hmac.digest(b"test",data.encode(),"sha256").hex()
            return self.client.post(wa.PATH,content=data,headers={"X-Hub-Signature-256":sig})
        with patch.object(wa,"reply",return_value=True) as reply, patch.object(
            wa,"read_image",return_value="Amazon refund INR 80 for order #ZX123") as read:
            self.assertEqual(photo(raw).status_code,200)
            read.assert_not_called()
            self.link()
            data = json.loads(raw)
            event = data["entry"][0]["changes"][0]["value"]["messages"][0]
            event.update(id="photo2",timestamp=str(int(time.time())))
            self.assertEqual(photo(json.dumps(data)).status_code,200)
            self.assertIn("TRACK 80 ZX123 Amazon",reply.await_args.args[-1])
            self.assertIn("No matching",self.ask("pending"))

class DiagnosticTests(TestCase):
    def test_private_status(self):
        from unittest.mock import AsyncMock
        import httpx
        client = TestClient(app)
        self.addCleanup(client.close)
        with patch.multiple(
                wa.settings, ops_metrics_token=SecretStr("secret"), whatsapp_phone_id="44444",
                whatsapp_graph_version="v25.0", whatsapp_access_token=SecretStr("mock")),                 patch.object(wa.wa_chat, "enabled", return_value=True),                 patch.object(wa.httpx.AsyncClient, "get", new_callable=AsyncMock) as get:
            url = "/ops/whatsapp?account=12345&app_id=23456"
            self.assertEqual(client.get(url).status_code, 404)
            get.assert_not_called()
            get.side_effect = [httpx.Response(400, json={"error":{"code":190,"message":"private"}}),
                               httpx.Response(200, json={"data":[{"whatsapp_business_api_data":{"id":"23456"}}]})]
            response = client.get(url, headers={"Authorization":"Bearer secret"})
            self.assertEqual(response.json(), {"enabled":True, "phone":400, "phone_error":190,
                                                "subscriptions":200, "subscribed":True, "more":False})
