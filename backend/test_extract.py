import httpx
import base64
import io
import sys
import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient
from PIL import Image, ImageDraw, ImageFont
from app.main import app
from app.auth import current_user
from app.db import settings

message = (
    "Amazon refund of INR 2,499 for order #402-881 initiated within 5-7 business days"
)


class ExtractionTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        app.dependency_overrides[current_user] = uuid4
        self.addCleanup(app.dependency_overrides.pop, current_user)

    def send(self, **kwargs):
        return self.client.post("/api/v1/extract", json=kwargs)

    def test_text(self):
        response = self.send(text=message)
        self.assertEqual(
            response.json(),
            dict(
                fallback=False,
                merchant="Amazon",
                amount="2499",
                reference="402-881",
                timeline="5-7 business days",
                due=None,
                initiated_on=None,
                estimated_due=response.json()["estimated_due"],
                category="Shopping",
                status="initiated",
            ),
        )
        self.assertTrue(response.json()["estimated_due"])
        dated = self.send(
            text=message.replace("initiated", "initiated on 25 December 2026")
        ).json()
        self.assertEqual(dated["initiated_on"], "2026-12-25")
        self.assertEqual(dated["estimated_due"], "2027-01-05")
        explicit = self.send(text=message + " by 30 December 2026").json()
        self.assertEqual(explicit["due"], "2026-12-30")
        self.assertIsNone(explicit["estimated_due"])
        self.assertIsNone(self.send(text=message + " cost Rs. 4500").json()["amount"])
        self.assertEqual(self.send(text="Hello").status_code, 400)
        self.assertEqual(self.send(image="not an image").status_code, 400)
        with patch.object(settings, "google_api_key", None):
            self.assertTrue(self.send(text=message, gemini=True).json()["fallback"])

    @unittest.skipUnless(sys.platform == "darwin", "Apple Vision")
    def test_image(self):
        image = Image.new("RGB", (1650, 220), "white")
        font = ImageFont.truetype("/System/Library/Fonts/Supplemental/Arial.ttf", 36)
        ImageDraw.Draw(image).text((35, 75), message, fill="black", font=font)
        data = io.BytesIO()
        image.save(data, "PNG")
        result = self.send(image=base64.b64encode(data.getvalue()).decode()).json()
        self.assertEqual(result.get("merchant"), "Amazon", result)
        self.assertEqual(result["amount"], "2499")

    def test_provider(self):
        from pydantic import SecretStr

        sample = self.send(text=message).json()
        import json

        with (
            patch.object(settings, "google_api_key", SecretStr("fake")),
            patch("app.extract.httpx.post") as post,
        ):
            post.return_value.status_code = 200
            post.return_value.json.return_value = {
                "candidates": [{"content": {"parts": [{"text": json.dumps(sample)}]}}]
            }
            self.assertEqual(self.send(text=message, gemini=True).json(), sample)
            self.assertEqual(
                post.call_args.kwargs["json"]["contents"][0]["parts"],
                [{"text": message}],
            )
            self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "fake")
            post.return_value.status_code = 429
            self.assertTrue(self.send(text=message, gemini=True).json()["fallback"])
            self.assertEqual(post.call_count, 2)
            post.reset_mock()
            post.return_value.status_code = 503
            post.return_value.headers = {}
            post.return_value.raise_for_status.side_effect = httpx.HTTPError("service unavailable")
            result = self.send(text=message, gemini=True).json()
            self.assertEqual(post.call_count, 2)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["amount"], "2499")

    def test_deadline(self):
        def due(timeline, **options):
            return self.client.post(
                "/api/v1/deadline",
                json={"start": "2026-01-23", "timeline": timeline, **options},
            )

        self.assertEqual(due("1 business day").json()["due"], "2026-01-27")
        self.assertEqual(due("1 day").json()["due"], "2026-01-24")
        self.assertEqual(
            due("1 working day", closures=["2026-01-27"]).json()["due"], "2026-01-28"
        )
        self.assertEqual(due("7-5 days").status_code, 400)
        self.assertEqual(due("5 working days", state="ZZ").status_code, 400)


class PortableReaderTest(unittest.TestCase):
    def test_screenshot_fallback(self):
        from app.extract import gemini
        with patch.object(settings, "google_api_key", None), patch("app.extract.recognize", return_value=message):
            result = gemini({"image": b"fixture"})
            self.assertTrue(result["fallback"])
            self.assertEqual(result["draft"].amount, "2499")

    def test_reader(self):
        from app.extract import recognize
        with patch("app.extract.which", return_value="/bin/tesseract"), patch("app.extract.subprocess.run") as run:
            run.return_value.stdout = message.encode()
            self.assertEqual(recognize(b"image"), message)
            self.assertEqual(run.call_args.kwargs["input"], b"image")
            self.assertEqual(run.call_args.kwargs["timeout"], 12)

    def test_missing_reader(self):
        from app.extract import recognize, HTTPException
        with patch("app.extract.which", return_value=None), patch("app.extract.find_spec", return_value=None):
            with self.assertRaises(HTTPException) as result:
                recognize(b"image")
            self.assertEqual(result.exception.status_code, 503)

    def test_hosted_notice(self):
        from app.gmail import notice
        ticket = uuid4()
        response = notice(ticket)
        self.assertIn(b"hosted server", response.body)
        self.assertIn(str(ticket).encode(), response.body)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
