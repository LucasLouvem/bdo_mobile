"""DEV-011. Todo erro da API sai com type, message, action e statusCode, sem rede."""

import os
import unittest
from unittest.mock import patch

from offline import Sources, start_app

ORIGIN = "https://web.example.org"


class ErrorTests(unittest.TestCase):
    def setUp(self):
        self.sources = Sources()
        self.sources.arsha = {1: ("Pedra", "Stone")}
        with patch.dict(os.environ, BDO_ALLOWED_ORIGINS=ORIGIN):
            self.client = start_app(self, self.sources)

    def check(self, path, status, error_type, method="GET", **params):
        response = self.client.request(
            method, path, params=params, headers={"Origin": ORIGIN}
        )
        self.assertEqual(response.status_code, status, response.text[:300])
        self.assertEqual(response.headers["content-type"], "application/json")
        # Sem este cabeçalho, o navegador mostraria "sem conexão" no lugar do erro.
        self.assertEqual(response.headers.get("access-control-allow-origin"), ORIGIN)
        body = response.json()
        self.assertEqual(set(body), {"type", "message", "action", "statusCode"})
        self.assertEqual((body["type"], body["statusCode"]), (error_type, status))
        for field in ("message", "action"):
            self.assertRegex(body[field], r"^[A-ZÀ-Ú].+\.$")
        return response

    def test_source_failures(self):
        for source, path in (
            ("prices", "/market/1"), ("arsha", "/browse"),
        ):
            for failure, status, error_type in (
                ("timeout", 504, "UPSTREAM_TIMEOUT"),
                (500, 502, "UPSTREAM_UNAVAILABLE"),
                (404, 502, "UPSTREAM_UNAVAILABLE"),
                (429, 503, "UPSTREAM_RATE_LIMITED"),
            ):
                with self.subTest(source=source, failure=failure):
                    self.sources.down = {source: failure}
                    with patch.dict(os.environ, BDO_ALLOWED_ORIGINS=ORIGIN):
                        self.client = start_app(self, self.sources)
                    self.check(path, status, error_type)

    def test_invalid_source_response(self):
        self.sources.prices[1] = "não é json"
        self.check("/market/1", 502, "UPSTREAM_INVALID_RESPONSE")

    def test_game_data_unavailable(self):
        self.sources.game.down = True
        body = self.check("/items/1/recipes", 503, "GAME_DATA_UNAVAILABLE").json()
        self.assertEqual(body["message"], "Os dados do jogo não estão disponíveis no momento.")
        self.assertEqual(body["action"], "Consulte os preços ou volte mais tarde.")

    def test_item_not_found(self):
        self.sources.prices[1] = {
            "name": "Pedra", "id": 1, **dict.fromkeys(
                ("sid", "minEnhance", "maxEnhance", "basePrice", "currentStock", "totalTrades",
                 "priceMin", "priceMax", "lastSoldPrice", "lastSoldTime"), 0),
        }
        not_traded = self.check("/market/1", 404, "ITEM_NOT_FOUND").json()
        self.assertIn("Mercado Central", not_traded["message"])
        for path in ("/items/999", "/items/999/recipes", "/items/999/versions", "/items/999/icon"):
            with self.subTest(path=path):
                unknown = self.check(path, 404, "ITEM_NOT_FOUND").json()
                self.assertNotIn("Mercado", unknown["message"])

    def test_each_parameter(self):
        for path, params, error_type in (
            ("/search", {}, "INVALID_QUERY"),
            ("/search", {"q": "  "}, "INVALID_QUERY"),
            ("/search", {"q": "x" * 101}, "INVALID_QUERY"),
            ("/browse", {"offset": "x"}, "INVALID_OFFSET"),
            ("/items/1/versions", {"offset": -1}, "INVALID_OFFSET"),
            ("/items/1/uses", {"offset": -1}, "INVALID_OFFSET"),
            ("/browse", {"category": "nada"}, "INVALID_CATEGORY"),
            ("/browse", {"sub": "nada"}, "INVALID_CATEGORY"),
            ("/items/1/sources/nada", {}, "INVALID_SOURCE"),
            *((path, {}, "INVALID_ITEM_ID") for path in (
                "/items/0", "/items/x/recipes", "/items/0/uses", "/items/0/byproducts", "/items/-1/versions", "/items/0/sources", "/items/x/icon",
                "/market/2147483648",
            )),
        ):
            with self.subTest(path=path, params=params):
                self.check(path, 422, error_type, **params)
        self.assertEqual(self.sources.calls, [])

    def test_route_and_method(self):
        self.check("/nada", 404, "ROUTE_NOT_FOUND")
        response = self.check("/health", 405, "METHOD_NOT_ALLOWED", method="POST")
        self.assertEqual(response.headers["allow"], "GET")

    def test_unexpected_error_does_not_leak(self):
        with (
            patch.object(Sources, "respond", side_effect=RuntimeError("senha-secreta")),
            self.assertLogs("bdo_api", "ERROR") as logs,
        ):
            response = self.check("/market/1", 500, "INTERNAL_ERROR")
        self.assertNotIn("senha", response.text)
        self.assertNotIn("RuntimeError", response.text)
        self.assertIn("RuntimeError", "".join(logs.output), "a causa fica no log")

    def test_openapi_documents_the_format(self):
        schema = start_app(self, self.sources, docs="on").get("/openapi.json").json()
        self.assertNotIn("HTTPValidationError", schema["components"]["schemas"])
        error = schema["components"]["schemas"]["ErrorResponse"]
        self.assertEqual(set(error["required"]), {"type", "message", "action", "statusCode"})
        for path, operations in schema["paths"].items():
            for status, response in operations["get"]["responses"].items():
                if status != "200":
                    with self.subTest(path=path, status=status):
                        ref = response["content"]["application/json"]["schema"]["$ref"]
                        self.assertTrue(ref.endswith("/ErrorResponse"))
