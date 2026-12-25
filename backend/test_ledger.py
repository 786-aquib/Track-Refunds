"""Exercise authenticated API requests inside one rolled-back PostgreSQL transaction."""
from contextlib import contextmanager, nullcontext
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import jwt
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.testclient import TestClient

from app import auth, ledger
from app.main import app


class LedgerTest(unittest.TestCase):
    def test_ownership_and_retries(self):
        key = ec.generate_private_key(ec.SECP256R1())
        issuer = "https://test.invalid/auth/v1"

        def headers():
            claims = dict(iss=issuer, aud="authenticated", sub=str(uuid4()), exp=int(time.time()) + 120)
            token = jwt.encode(claims, key, algorithm="ES256")
            return {"Authorization": f"Bearer {token}"}

        first, second = headers(), headers()
        account = str(uuid4())
        with ledger.engine.connect() as db, TestClient(app, base_url="http://testserver/api/v1/") as client:
            db.begin()
            with patch.object(auth, "issuer", issuer), patch.object(auth, "keys") as keys, \
                    patch.object(ledger, "engine") as engine:
                keys.get_signing_key_from_jwt.return_value = SimpleNamespace(key=key.public_key())
                engine.connect.side_effect = lambda: nullcontext(db)

                @contextmanager
                def savepoint():
                    with db.begin_nested():
                        yield db

                engine.begin.side_effect = savepoint
                self.assertEqual(client.get("me").status_code, 401)
                self.assertEqual(client.get("me", headers=first).status_code, 200)
                client.headers.update(first)
                self.assertEqual(client.put("profile", json={"display_name": "Demo"}).status_code, 200)
                self.assertIsNone(client.get("profile", headers=second).json()["display_name"])
                for name, identity, body in [
                    ("accounts", account, dict(institution="Demo", kind="bank", last_four="0123")),
                    ("transactions", uuid4(), dict(account_id=account, posted_on="2026-12-12",
                        direction="credit", amount_paise=49900, description="Demo credit")),
                    ("refunds", uuid4(), dict(account_id=account, merchant="Shop", expected_paise=49900)),
                ]:
                    path = f"{name}/{identity}"
                    for _ in range(2):
                        self.assertEqual(client.put(path, json=body).status_code, 200)
                    self.assertEqual(len(client.get(name).json()), 1)
                    self.assertEqual(client.get(name, headers=second).json(), [])
                    if name != "accounts":
                        response = client.put(f"{name}/{uuid4()}", json=body, headers=second)
                        self.assertEqual(response.status_code, 404)
                self.assertEqual(client.put(path, json=dict(body, expected_paise=1)).status_code, 409)
                self.assertEqual(client.put(path, json=dict(body, expected_paise=-1)).status_code, 422)
                credit = dict(bank_reference="bank-123", posted_on="2026-12-04",
                              amount_paise=20000, prior_received=0, linked=True)
                endpoint = path + "/credit"
                self.assertEqual(client.put(endpoint, json=credit, headers=second).status_code, 404)
                for _ in range(2):
                    self.assertEqual(client.put(endpoint, json=credit).status_code, 200)
                saved = client.get("refunds").json()[0]
                self.assertEqual(saved["received_paise"], 20000)
                self.assertEqual(len(saved["credits"]), 1)
                self.assertEqual(client.put(path + "/confirmation", json={"received_paise": 0}).status_code, 409)
                other = f"refunds/{uuid4()}"
                self.assertEqual(client.put(other, json=body).status_code, 200)
                self.assertEqual(client.put(other + "/credit", json=credit).status_code, 409)
                second_credit = dict(credit, bank_reference="bank-124", amount_paise=29900)
                self.assertEqual(client.put(endpoint, json=second_credit).status_code, 409)
                second_credit["prior_received"] = 20000
                self.assertEqual(client.put(endpoint, json=second_credit).status_code, 200)
                for _ in range(2):
                    response = client.put(endpoint, json=dict(credit, prior_received=49900, linked=False))
                    self.assertEqual(response.status_code, 200)
                results = {item["id"]: item for item in client.get("refunds").json()}
                self.assertEqual(results[str(identity)]["received_paise"], 29900)
