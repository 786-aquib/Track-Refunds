from unittest import TestCase
from unittest.mock import patch, MagicMock
from types import SimpleNamespace
import httpx
from app import catalogue, reconcile


class CatalogueTest(TestCase):
    def test_outage(self):
        with (
            patch.object(catalogue.settings, "qdrant_url", "http://localhost:6333"),
            patch.object(
                catalogue, "connection", side_effect=httpx.ConnectError("unavailable")
            ),
        ):
            self.assertEqual(catalogue.lookup([[0.1]]), {})
        entry = dict(description="Amazon", bank_reference="TEST", amount_paise=100)
        refund = SimpleNamespace(
            id="one", merchant="Amazon India", reference=None, balance=100
        )
        report = reconcile.rank(
            dict(entries=[entry], refunds=[refund], candidates=[{"one": 0.71}])
        )
        self.assertEqual(
            report["entries"][0]["matches"][0]["reason"], "Similar merchant text"
        )

    def test_cloud_fetches_only_public_points(self):
        client = MagicMock()
        client.__enter__.return_value = client
        client.post.return_value.raise_for_status.return_value.json.return_value = {
            "result": {
                "points": [
                    {"payload": {"label": "bundl technologies"}, "vector": [1, 0]}
                ]
            }
        }
        with (
            patch.object(catalogue.settings, "qdrant_url", "https://example.invalid"),
            patch.object(catalogue, "connection", return_value=(client, False)),
        ):
            self.assertEqual(catalogue.lookup([[1, 0], [0, 1]]), {0: "swiggy"})
            client.post.assert_called_once_with(
                catalogue.COLLECTION + "/points/scroll",
                json={"limit": 100, "with_payload": True, "with_vector": True},
            )
