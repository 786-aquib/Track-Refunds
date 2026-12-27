from unittest import TestCase
from fastapi.testclient import TestClient
from app.main import app


class BrowserAccess(TestCase):
    def test_origins(self):
        client = TestClient(app)
        origin = "https://backsy-refunds.vercel.app"
        for site in [origin, origin + ".example.org", "https://unrelated.vercel.app"]:
            for method in ["GET", "POST", "PUT"]:
                response = client.options("/api/v1/profile", headers={
                    "Origin": site,
                    "Access-Control-Request-Method": method,
                    "Access-Control-Request-Headers": "authorization,content-type",
                })
                self.assertEqual(response.status_code, 200 if site == origin else 400)
                self.assertEqual(response.headers.get("access-control-allow-origin"),
                                 origin if site == origin else None)
        self.assertEqual(client.get("/api/v1/profile", headers={"Origin": origin}).status_code, 401)
