"""QA-006. Integração ASGI offline. Catálogo real somente na validação manual local."""

import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"
IRON = {"id": 4001, "name": "Minério de Ferro", "nameEn": "Iron Ore"}


# O elmo fica depois de 35 itens na ordenação alfabética.
TUVALA = {
    str(i): {"id": i, "locale_name": {"pt": f"Arma Tuvala {i}", "us": f"Tuvala Weapon {i}"}}
    for i in range(101, 136)
}
TUVALA["136"] = {"id": 136, "locale_name": {"pt": "Elmo Tuvala", "us": "Tuvala Helmet"}}


for dagger_id in (694127, 695127):
    TUVALA[str(dagger_id)] = {
        "id": dagger_id, "locale_name": {"pt": "Adaga Tuvala", "us": "Tuvala Dagger"},
    }


class SearchTests(unittest.TestCase):
    def setUp(self):
        # Cada caso recebe a aplicação real com cache novo, inclusive no cenário de falha.
        with patch.object(sys, "path", [str(API), *sys.path]):
            module = runpy.run_path(str(API / "main.py"))

        self.timeout = False

        async def offline_client():
            async with httpx.AsyncClient(transport=httpx.MockTransport(self.source)) as client:
                yield client

        app = module["app"]
        app.dependency_overrides[module["get_http_client"]] = offline_client
        self.client = self.enterContext(TestClient(app))

    def source(self, request):
        self.assertEqual(request.method, "GET")
        url = request.url
        if url.host == "raw.githubusercontent.com" and url.path.endswith("/items_all.json"):
            if self.timeout:
                raise httpx.ReadTimeout("Timeout simulado do catálogo", request=request)
            return httpx.Response(200, json=TUVALA)
        if url.host == "api.arsha.io" and url.path == "/v2/sa/market":
            name = {"pt": "Minério de Ferro", "en": "Iron Ore"}[url.params["lang"]]
            return httpx.Response(200, json=[{"id": 4001, "name": name}])
        self.fail(f"Requisição externa inesperada: {url}")

    def test_missing_item_with_incomplete_catalog(self):
        self.timeout = True
        response = self.client.get("/search", params={"q": "Tuvala Helmet"})
        self.assertEqual(response.status_code, 504)
        self.assertEqual(response.json()["type"], "UPSTREAM_TIMEOUT")
        self.assert_iron("Iron Ore")

    def search(self, query):
        response = self.client.get("/search", params={"q": query})
        self.assertEqual(response.status_code, 200, response.text[:200])
        results = response.json()
        self.assertIsInstance(results, list)
        for item in results:
            self.assertEqual(set(item), set(IRON) | {"iconUrl", "versions"})
            if item["iconUrl"] is not None:
                url = urlsplit(item["iconUrl"])
                self.assertEqual(url.scheme, "https")
                self.assertTrue(url.hostname)
            self.assertIs(type(item["id"]), int)
            for field in ("name", "nameEn"):
                self.assertIsInstance(item[field], str)
        return results

    def assert_iron(self, query):
        rows = self.search(query)
        self.assertIn(IRON, [{key: row[key] for key in IRON} for row in rows])

    def test_bilingual_search(self):
        for query in ("Minério de Ferro", "minerio de ferr", "MINÉRIO DE FERR",
                      "Iron Ore", "IRON OR"):
            with self.subTest(query=query):
                self.assert_iron(query)

    def test_dagger_thumbnails(self):
        rows = self.search("Adaga Tuvala")
        # Os dois registros de mesmo nome formam uma linha; 695127 é o completo.
        self.assertEqual([(row["id"], row["versions"]) for row in rows], [(695127, 2)])
        self.assertIsNotNone(rows[0]["iconUrl"])

    def test_no_matches(self):
        self.assertEqual(self.search("zzzinexistenteqaquatro"), [])

    def test_tuvala_prefix_keeps_all_matches(self):
        results = {}
        for query in ("tuva", "Tuvala"):
            with self.subTest(query=query):
                rows = self.search(query)
                results[query] = rows
                for item in rows:
                    self.assertTrue(
                        any(query.casefold() in item[key].casefold()
                            for key in ("name", "nameEn")),
                        item,
                    )
                with self.subTest(check="distinct_items"):
                    self.assertGreater(len({item["id"] for item in rows}), 30)
                with self.subTest(check="helmet"):
                    self.assertIn("Tuvala Helmet", [item["nameEn"] for item in rows])

        if len(results) == 2:
            missing = [row for row in results["Tuvala"] if row not in results["tuva"]]
            self.assertEqual(missing, [], "tuva deve incluir todos os itens de Tuvala")
