"""QA-001 | Contrato HTTP externo, somente GET."""
import json
import os
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

BASE = os.getenv("BDO_API_URL", "http://127.0.0.1:8000").rstrip("/")
ITEM = int(os.getenv("BDO_ITEM_ID", "16001"))


class Contract(unittest.TestCase):
    def get(self, path, expected):
        try:
            response = urlopen(BASE + path, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.url, BASE + path)
            self.assertIn(response.status, expected)
            self.assertEqual(response.headers.get_content_type(), "application/json")
            body = json.load(response)
            print(path, response.status, body)
            return body

    def test_health(self):
        self.assertEqual(self.get("/health", (200,)), {"status": "ok"})

    def test_market_sa(self):
        body = self.get(f"/market/{ITEM}", (200,))
        self.assertEqual(body["id"], ITEM)
        self.assertEqual(body["region"], "SA")
        self.assertIn(type(body["name"]), (str, type(None)))
        rows = body["enhancements"]
        self.assertIsInstance(rows, list)
        self.assertTrue(rows)
        self.assertEqual(rows, sorted(rows, key=lambda row: row["sid"]))
        for row in rows:
            for key in ("sid", "minEnhance", "maxEnhance", "basePrice",
                        "currentStock", "totalTrades", "priceMin", "priceMax"):
                self.assertIs(type(row[key]), int)
                self.assertGreaterEqual(row[key], 0)
            self.assertLessEqual(row["minEnhance"], row["maxEnhance"])
            self.assertLessEqual(row["priceMin"], row["priceMax"])
            self.assertEqual(row["lastSoldAt"] is None, row["lastSoldPrice"] is None)
            if row["lastSoldAt"] is not None:
                self.assertIs(type(row["lastSoldPrice"]), int)
                self.assertTrue(row["lastSoldAt"].endswith("Z"))

    def test_invalid(self):
        for value in ("abc", "0", "-1", "1.5", "2147483648"):
            with self.subTest(value=value):
                self.check_error(value, 422, "INVALID_ITEM_ID")

    def test_missing(self):
        self.check_error("999999999", 404, "ITEM_NOT_FOUND")

    def check_error(self, value, status, code):
        error = self.get("/market/" + value, (status,))["error"]
        self.assertEqual(error["code"], code)
        self.assertTrue(error["message"].strip())
