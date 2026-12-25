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
