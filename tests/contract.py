"""Contrato HTTP de preços. Serve à suíte, com respostas simuladas, e ao npm run test:live."""


class MarketContract:
    ITEM = 16001

    def get(self, path, status):
        """Corpo JSON da resposta, já com status e tipo conferidos."""
        raise NotImplementedError

    def test_health(self):
        self.assertEqual(self.get("/health", 200), {"status": "ok"})

    def test_market_sa(self):
        body = self.get(f"/market/{self.ITEM}", 200)
        self.assertEqual(body["id"], self.ITEM)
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
        error = self.get("/market/" + value, status)
        self.assertEqual(error["type"], code)
        self.assertEqual(error["statusCode"], status)
        for field in ("message", "action"):
            self.assertTrue(error[field].strip())
