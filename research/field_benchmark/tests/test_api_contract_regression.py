"""
Unit & Integration Test: API Contract Consistency Regression Suite.
Verifies HTTP status codes and response schemas between FastAPI, gateway expectations, and error contracts.
Enforces RFC 9110 status code compliance across all 8 mandatory diagnostic failure modes.
"""

import unittest
from unittest.mock import patch
import os
import sys
import uuid

# Ensure root is on path
sys.path.insert(0, os.path.abspath("."))

from starlette.testclient import TestClient
import api_server


import io
import random
from PIL import Image

def make_unique_png(tag: str = "") -> bytes:
    """Creates a tiny valid PNG image with random color and text to avoid idempotency hash collisions."""
    buf = io.BytesIO()
    color = (random.randint(10, 250), random.randint(10, 250), random.randint(10, 250))
    img = Image.new("RGB", (10, 10), color=color)
    img.save(buf, format="PNG")
    return buf.getvalue()


class TestAPIContractRegression(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(api_server.app)

    def test_empty_image_payload_returns_400(self):
        """Missing or empty image file must return HTTP 400."""
        response = self.client.post("/api/predict", data={"crop": "Corn"})
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertIn("detail", data)

    def test_corrupted_image_returns_400(self):
        """Corrupted image bytes must return HTTP 400."""
        corrupted_bytes = b"NOT_A_VALID_JPEG_HEADER_CORRUPTED"
        files = {"image": ("corrupted.jpg", corrupted_bytes, "image/jpeg")}
        response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files)
        self.assertEqual(response.status_code, 400)

    def test_oversized_image_handling_returns_413(self):
        """
        Oversized images (>15MB) must return HTTP 413 (Payload Too Large) per RFC 9110
        and GARI_API_CONTRACT_RECONCILIATION.md.
        """
        huge_bytes = b"0" * (16 * 1024 * 1024)
        files = {"image": ("huge.jpg", huge_bytes, "image/jpeg")}
        response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files)
        self.assertEqual(response.status_code, 413)
        data = response.json()
        self.assertIn("detail", data)

    def test_memory_saturation_returns_503(self):
        """Simulated memory pressure > 2,600 MB must return HTTP 503."""
        with patch("gari_model_lifecycle.get_current_rss_mb", return_value=2700.0):
            files = {"image": ("test_mem.png", make_unique_png("mem"), "image/png")}
            headers = {"X-Idempotency-Key": f"key_{uuid.uuid4().hex}"}
            response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files, headers=headers)
            self.assertEqual(response.status_code, 503)
            data = response.json()
            self.assertIn("detail", data)

    def test_queue_saturation_returns_503(self):
        """When inference queue depth exceeds limit, must return HTTP 503."""
        files = {"image": ("test_queue.png", make_unique_png("queue"), "image/png")}
        headers = {"X-Idempotency-Key": f"key_{uuid.uuid4().hex}"}
        with patch.object(api_server, "MAX_INFERENCE_QUEUE_DEPTH", 0):
            response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files, headers=headers)
            self.assertEqual(response.status_code, 503)
            data = response.json()
            self.assertIn("detail", data)

    def test_idempotency_conflict_returns_409(self):
        """Concurrent in-progress request with identical key returns HTTP 409."""
        files = {"image": ("test_idem.png", make_unique_png("idem"), "image/png")}
        headers = {"X-Idempotency-Key": f"key_{uuid.uuid4().hex}"}
        with patch("gari_idempotency.begin_or_get_idempotency", return_value=("IN_PROGRESS", None, 1)):
            response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files, headers=headers)
            self.assertEqual(response.status_code, 409)
            data = response.json()
            self.assertIn("detail", data)

    def test_idempotency_payload_mismatch_returns_422(self):
        """Reusing Idempotency-Key with different payload returns HTTP 422."""
        files = {"image": ("test_mismatch.png", make_unique_png("mismatch"), "image/png")}
        headers = {"X-Idempotency-Key": f"key_{uuid.uuid4().hex}"}
        with patch("gari_idempotency.begin_or_get_idempotency", return_value=("PAYLOAD_MISMATCH", None, 1)):
            response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files, headers=headers)
            self.assertEqual(response.status_code, 422)
            data = response.json()
            self.assertIn("detail", data)

    def test_quota_exhausted_returns_429(self):
        """Exhausted user or guest diagnostic quota returns HTTP 429."""
        files = {"image": ("test_quota.png", make_unique_png("quota"), "image/png")}
        headers = {"X-Idempotency-Key": f"key_{uuid.uuid4().hex}"}
        fake_quota = {
            "can_classify": False,
            "quota_limit": 5,
            "used_count": 5,
            "exhausted_message_vi": "Bạn đã dùng hết lượt phân loại miễn phí.",
            "resets_in_human": "ngày mai",
            "cycle_end_formatted": "2026-11-21 00:00:00"
        }
        with patch("gari_quota.check_quota_pre_flight", return_value=(False, fake_quota)):
            response = self.client.post("/api/predict", data={"crop": "Corn"}, files=files, headers=headers)
            self.assertEqual(response.status_code, 429)

    def test_health_check_returns_200(self):
        """Health check returns 200 with operational metrics."""
        response = self.client.get("/api/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("status", data)
        self.assertEqual(data["status"], "healthy")


if __name__ == "__main__":
    unittest.main()
