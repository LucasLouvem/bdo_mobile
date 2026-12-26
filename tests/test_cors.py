"""QA-003. Testes ASGI locais, sem consultar a Arsha."""

import os
import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"
ALLOWED = "https://web.example.org"
DENIED = "https://web.example.org.invalid"
ORIGIN = "access-control-allow-origin"


class CorsTests(unittest.TestCase):
    def setUp(self):
        with patch.dict(os.environ, BDO_ALLOWED_ORIGINS=ALLOWED), \
                patch.object(sys, "path", [str(API), *sys.path]):
            app = runpy.run_path(str(API / "main.py"))["app"]
            self.client = self.enterContext(TestClient(app))

    def preflight(self, origin, method):
        return self.client.options(
            "/market/16001",
            headers={"Origin": origin, "Access-Control-Request-Method": method},
        )

    def test_allowed_get(self):
        response = self.client.get("/health", headers={"Origin": ALLOWED})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers.get(ORIGIN), ALLOWED)
        self.assertIn(
            "X-Search-Incomplete", response.headers.get("Access-Control-Expose-Headers", "")
        )

    def test_denied_origin(self):
        response = self.client.get("/health", headers={"Origin": DENIED})
        self.assertNotIn(ORIGIN, response.headers)
        preflight = self.preflight(DENIED, "GET")
        self.assertIn(preflight.status_code, (400, 403))
        self.assertNotIn(ORIGIN, preflight.headers)

    def test_only_get_advertised(self):
        response = self.preflight(ALLOWED, "GET")
        self.assertIn(response.status_code, (200, 204))
        self.assertEqual(response.headers.get(ORIGIN), ALLOWED)
        self.assertEqual(response.headers.get("access-control-allow-methods"), "GET")

    def test_post_denied(self):
        self.assertIn(self.preflight(ALLOWED, "POST").status_code, (400, 403))
