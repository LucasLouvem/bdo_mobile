"""QA-004. Integração ASGI em processo com o catálogo da aplicação."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"
IRON = {"id": 4001, "name": "Minério de Ferro", "nameEn": "Iron Ore"}


class SearchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with patch.object(sys, "path", [str(API), *sys.path]):
            from main import app

        cls.client = cls.enterClassContext(TestClient(app))

    def search(self, query):
        response = self.client.get("/search", params={"q": query})
        self.assertEqual(response.status_code, 200, response.text[:200])
        results = response.json()
        self.assertIsInstance(results, list)
        for item in results:
            self.assertEqual(set(item), set(IRON))
            self.assertIs(type(item["id"]), int)
            for field in ("name", "nameEn"):
                self.assertIsInstance(item[field], str)
        return results

    def test_bilingual_search(self):
        for query in ("Minério de Ferro", "minerio de ferr", "MINÉRIO DE FERR",
                      "Iron Ore", "IRON OR"):
            with self.subTest(query=query):
                self.assertIn(IRON, self.search(query))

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
