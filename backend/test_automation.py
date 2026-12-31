from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from unittest import TestCase
from unittest.mock import patch
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from sqlalchemy import text

from app import automation, ledger, mail_reader, gmail
from app.main import app
from test_gmail import message


def mail(credit=False, value=750, ref="TEST123456", domain=None):
    body = (f"INR {value} credited to bank account for Amazon refund for order #ABC-12345. UTR: {ref}"
            if credit else "Amazon refund of INR 2,000 initiated for order #ABC-12345.")
    raw = message(body, 10)
    sender = domain or ("hdfcbank.com" if credit else "amazon.in")
    raw["payload"]["headers"] = [
        dict(name="From", value="alert@" + sender),
        dict(name="Authentication-Results", value="mx.google.com; dmarc=pass header.from=" + sender),
    ]
    return mail_reader.classify(raw)


class AutomationTest(TestCase):
    def setUp(self):
        self.owner = uuid4()
        self.db = ledger.engine.connect()
        self.addCleanup(self.db.close)
        self.db.begin()
        self.db.execute(text("INSERT INTO gmail_links(user_id,secret) VALUES(:u,'test')"),
                        {"u": self.owner})

        @contextmanager
        def connection():
            with self.db.begin_nested():
                yield self.db

        mock = self.enterContext(patch.object(ledger, "engine"))
        self.enterContext(patch.object(gmail, "engine", mock))
        mock.begin.side_effect = mock.connect.side_effect = connection
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.path = "/api/v1/gmail/"
        self.assertEqual(self.client.get(self.path+"activity").status_code, 401)
        app.dependency_overrides[ledger.current_user] = lambda: self.owner
        self.addCleanup(app.dependency_overrides.pop, ledger.current_user)
        self.since = datetime.now(timezone.utc) - timedelta(minutes=1)

    def events(self):
        return self.client.get(self.path+"activity").json()

    def apply(self, *items):
        automation.apply(self.db, self.owner, list(items), self.since)

    def balance(self):
        return self.db.scalar(text("SELECT received_paise FROM refunds WHERE user_id=:u"),
                              {"u":self.owner})

    def test_split_undo_and_isolation(self):
        notice, first = mail(), mail(True)
        self.assertTrue(notice["auto_safe"])
        self.assertTrue(first["auto_safe"])
        self.apply(first, notice)
        self.assertEqual(self.balance(), 75000)
        final = mail(True, 1250, "TEST654321")
        self.apply(first, notice, final)
        self.apply(first, notice, final)
        self.assertEqual(self.balance(), 200000)
        events = self.events()
        self.assertEqual([e["kind"] for e in events], ["completed","partial","created"])
        saved = self.client.get("/api/v1/refunds").json()[0]
        self.assertTrue(all(c["bank_email_match"] for c in saved["credits"]))
        def millis(row):
            return round(datetime.fromisoformat(row["gmail_received_at"]).timestamp() * 1000)
        self.assertEqual(millis(events[-1]), notice["received_at_ms"])
        self.assertEqual(millis(saved), notice["received_at_ms"])
        self.assertCountEqual([millis(c) for c in saved["credits"]],
                              [first["received_at_ms"], final["received_at_ms"]])
        urls = [self.path+"activity/"+e["id"] for e in events]
        self.assertEqual(self.client.post(urls[2]+"/undo").status_code,409)
        app.dependency_overrides[ledger.current_user] = lambda: uuid4()
        self.assertFalse(self.events())
        self.assertEqual(self.client.post(urls[0]+"/undo").status_code,404)
        app.dependency_overrides[ledger.current_user] = lambda: self.owner
        self.client.post(urls[0]+"/read")
        self.assertTrue(self.events()[0]["read_at"])
        for url in urls:
            self.assertEqual(self.client.post(url+"/undo").status_code,200)
            self.assertEqual(self.client.post(url+"/undo").status_code,200)
        self.apply(first, notice, final)
        self.assertIsNone(self.balance())
        self.assertTrue(all(e["undone_at"] for e in self.events()))

    def test_unsafe_or_ambiguous_stays_in_review(self):
        self.apply(mail(domain="untrusted.test"))
        self.apply(mail(), mail())
        self.assertFalse(self.events())
        self.apply(mail())
        for candidate in [dict(mail(True),order="ABC-99999"),mail(True,2100),
                          mail(True,domain="untrusted.test"),dict(mail(True),merchant="Myntra")]:
            self.apply(candidate)
        self.apply(mail(True),mail(True))
        self.assertEqual(self.balance(),0)
        self.assertEqual(len(self.events()),1)

    def test_only_new_messages_after_explicit_consent(self):
        item = mail()
        automation.apply(self.db,self.owner,[item],None)
        self.assertIsNone(self.balance())
        path = self.path+"automation"
        self.assertEqual(self.client.post(path,json={"enabled":True}).status_code,200)
        since = self.db.scalar(text("SELECT automate_after FROM gmail_links WHERE user_id=:u"),
                               {"u":self.owner})
        self.assertIsNotNone(since)
        automation.apply(self.db,self.owner,[item],since)
        self.assertFalse(self.events())
        self.client.post(self.path+"clear")
        self.assertIsNone(self.db.scalar(text("SELECT automate_after FROM gmail_links WHERE user_id=:u"),
                                         {"u":self.owner}))

    def test_manual_unlink_suppresses_replay(self):
        item = mail(True)
        self.apply(mail(),item)
        event = self.events()[0]
        with self.db.begin_nested():
            ledger.apply_credit(self.db, UUID(event["refund_id"]),
                ledger.StatementCredit(source="Gmail",bank_reference=item["reference"],
                posted_on=item["date"],amount_paise=75000,prior_received=75000,linked=False),
                self.owner)
        self.apply(item)
        self.assertEqual(self.balance(),0)
        self.assertTrue(self.events()[0]["undone_at"])

    def test_background_scan_and_clear(self):
        from cryptography.fernet import Fernet
        items = [mail(), mail(True)]
        with (patch.object(gmail, "vault", return_value=Fernet(Fernet.generate_key())),
              patch.object(gmail, "oauth") as oauth,
              patch.object(gmail, "discover", return_value={"items": items, "seen": {}})):
            oauth.return_value.__enter__.return_value.refresh_token.return_value = {}
            self.db.execute(text("""UPDATE gmail_links SET monitoring=true,
                secret=:secret,automate_after=:since WHERE user_id=:u"""),
                dict(u=self.owner, since=self.since, secret=gmail.seal({
                    "refresh":"fake", "address":"example@example.org"})))
            for _ in range(2):
                self.assertTrue(gmail.scan(self.owner, automatic=True)["ok"])
            self.assertEqual(len(self.events()), 2)
            self.assertEqual(self.balance(),75000)
            self.assertEqual(self.client.get(self.path+"status").json()["items"], [])
            self.assertEqual(self.client.get(self.path+"status").json()["unread_updates"], 2)
            self.assertEqual(self.client.post(self.path+"clear").status_code,200)
            status = self.client.get(self.path+"status").json()
            self.assertFalse(status["monitoring"])
            self.assertFalse(status["automation"])
            self.assertFalse(status["items"])
            self.assertEqual(len(self.events()), 2)
            self.assertEqual(self.balance(),75000)

    def test_noise_and_unverified_mail(self):
        for domain in ["amazon.in.invalid", "gmail.com", "outlook.com"]:
            self.assertFalse(mail(domain=domain)["auto_safe"])
        headers = [dict(name="From",value="Amazon <alert@amazon.in>")]
        text = "Amazon refund of INR 2,000 initiated for order #ABC-12345."
        def trusted():
            return automation.eligible_message(headers, text, "amazon.in", "Amazon", False)
        self.assertFalse(trusted())
        headers.append(dict(name="Authentication-Results", value="mx.google.com; dmarc=fail header.from=amazon.in"))
        self.assertFalse(trusted())
        headers[1]["value"] = "mx.google.com; dmarc=pass header.from=amazon.in"
        self.assertTrue(trusted())
        text += " Refund failed."
        self.assertFalse(trusted())
