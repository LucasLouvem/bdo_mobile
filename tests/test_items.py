"""QA-007. Ficha local independente da disponibilidade no mercado."""

import runpy
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import httpx
from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"


# Recortes sintéticos do formato JSON público, sem rede ou arquivos externos.
ORE = {'id': '4001',
 'name': 'Iron Ore',
 'category': 'Mine',
 'slug': 'iron-ore',
 'image': '/assets/game/icons/new_icon/03_etc/07_productmaterial/00004001.webp',
 'kind': 'items',
 'grade': 0,
 'description': 'Iron ore.',
 'data': {'category': 'Mine',
          'marketable': True,
          'weight': 0.3,
          'description': 'Iron ore.'}}
DAGGER = {'id': '695127',
 'name': 'Tuvala Dagger',
 'category': 'SubWeapon',
 'slug': 'tuvala-dagger',
 'image': '/assets/game/icons/new_icon/06_pc_equipitem/00_common/08_subweapon/00694127.webp',
 'kind': 'items',
 'grade': 3,
 'description': 'A dagger with a crow emblem. No Caphras Stones.',
 'data': {'category': 'SubWeapon',
          'classes': ['Ranger', 'Wizard', 'Witch'],
          'equipInfo': {'kind': 'Weapon', 'slot': 1, 'type': 'Dagger'},
          'marketable': False,
          'maxDurability': 100,
          'weight': 5,
          'description': 'A dagger with a crow emblem. No Caphras Stones.'},
 'enhancement': {'levels': [{'accuracy': 1,
                             'addedEvasion': 6,
                             'ap': 5,
                             'apMax': 6,
                             'apMin': 4,
                             'damageReduction': 2,
                             'dp': 4,
                             'durability': 100,
                             'enhanceChance': 1,
                             'evasion': 2,
                             'level': 0}]}}


class ItemTests(unittest.TestCase):
    def setUp(self):
        with patch.object(sys, "path", [str(API), *sys.path]):
            module = runpy.run_path(str(API / "main.py"))

        self.failure = None
        self.details = []

        async def offline_client():
            transport = httpx.MockTransport(self.source)
            async with httpx.AsyncClient(transport=transport) as client:
                yield client

        app = module["app"]
        app.dependency_overrides[module["get_http_client"]] = offline_client
        self.client = self.enterContext(TestClient(app))

    def test_complete_tuvala_dagger(self):
        item_id = 695127
        response = self.client.get(f"/items/{item_id}")
        self.assertEqual(response.status_code, 200, response.text[:200])
        item = response.json()
        self.assertEqual(item["id"], item_id)
        self.assertEqual(item["name"], "Adaga Tuvala")
        self.assertIsInstance(item["description"], str)
        self.assertRegex(
            item["description"].casefold(),
            r"\b(adaga|uma|arma|aventureiros?|temporada|de|para|que)\b",
        )
        self.assertIn("corvo", item["description"].casefold())
        self.assertIn("caphras", item["description"].casefold())
        self.assertEqual(item["nameEn"], "Tuvala Dagger")
        self.assertEqual(item["category"], "Arma secundária")
        self.assertEqual(item["sourceUrl"], "https://bdodb.wiki/items/tuvala-dagger")
        self.check_icon(item)
        expected = {
            "PA": "4–6", "PD": "4", "Precisão": "1",
            "Evasão": "2", "Redução de dano": "2",
            "Peso": "5 LT", "Durabilidade": "100",
        }
        for label, value in expected.items():
            self.assertEqual(item["stats"][label], value)
        for value in item["stats"].values():
            self.assertIsInstance(value, str)
        self.assertCountEqual(item["classes"], ["Caçadora", "Mago", "Bruxa"])

    def test_empty_tuvala_record_shows_only_its_own_data(self):
        response = self.client.get("/items/694127")
        self.assertEqual(response.status_code, 200, response.text[:200])
        self.assertEqual(response.json(), {
            "id": 694127, "name": "Adaga Tuvala", "nameEn": "Tuvala Dagger",
            "category": None, "description": None, "iconUrl": None,
            "stats": {}, "classes": [], "versions": 2, "hasByproducts": False,
            "sourceUrl": "https://bdodb.wiki/items/tuvala-dagger-variant-1",
        })

    def check_icon(self, item):
        self.assertIsInstance(item["iconUrl"], str)
        url = urlsplit(item["iconUrl"])
        self.assertEqual(url.scheme, "https")
        self.assertTrue(url.hostname)

    def source(self, request):
        if self.failure == "timeout":
            raise httpx.ReadTimeout("Timeout simulado", request=request)
        if self.failure:
            return httpx.Response(self.failure)
        if request.url.host == "bdodb.wiki":
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.scheme, "https")
            self.assertEqual(request.url.params["locale"], "en")
            item_id = request.url.path.split("/")[-1]
            self.assertEqual(request.url.path, f"/api/catalogue/items/{item_id}")
            self.details.append(item_id)
            if item_id == "4001":
                return httpx.Response(200, json=ORE)
            if item_id in ("695127", "900007"):
                return httpx.Response(200, json={**DAGGER, "id": item_id})
            if item_id == "694127":
                return httpx.Response(200, json={
                    "id": item_id, "name": "Tuvala Dagger", "category": "",
                    "slug": "tuvala-dagger-variant-1", "data": {"grade": 0, "weight": 0},
                })
            return httpx.Response(404)
        if request.url.path.endswith("/items_all.json"):
            return httpx.Response(200, json={
                "694127": {"id": 694127, "locale_name": {"pt": "Adaga Tuvala", "us": "Tuvala Dagger"}},
                "695127": {"id": 695127, "locale_name": {"pt": "Adaga Tuvala", "us": "Tuvala Dagger"}},
                "4001": {"id": 4001, "locale_name": {"pt": "Minério de Ferro", "us": "Iron Ore"}},
                "900008": {"id": 900008, "locale_name": {"pt": "Item local", "us": "Local item"}},
            })
        if request.url.path == "/v2/sa/market":
            name = {"pt": "Minério de Ferro", "en": "Iron Ore"}[request.url.params["lang"]]
            return httpx.Response(200, json=[{"id": 4001, "name": name}])
        self.fail(f"Fonte inesperada: {request.url}")

    def test_catalog_only(self):
        response = self.client.get("/items/900008")
        self.assertEqual(response.status_code, 200)
        self.assertIn("900008", self.details)
        item = response.json()
        self.assertEqual(item["name"], "Item local")
        self.assertEqual(item["nameEn"], "Local item")
        for key in ("description", "category", "sourceUrl"):
            self.assertIsNone(item[key])
        self.assertEqual(item["stats"], {})
        self.assertEqual(item["classes"], [])

    def test_equipment_from_public_json(self):
        # ID sintético fora das duas fichas locais para exercitar a conversão do JSON.
        response = self.client.get("/items/900007")
        self.assertEqual(response.status_code, 200)
        self.assertIn("900007", self.details)
        item = response.json()
        self.assertEqual(item["id"], 900007)
        self.assertEqual(item["category"], "Arma secundária")
        self.assertCountEqual(item["classes"], ["Caçadora", "Mago", "Bruxa"])
        self.assertEqual(item["stats"]["PA"], "4–6")
        self.assertEqual(item["stats"]["PD"], "4")
        self.assertEqual(item["stats"]["Peso"], "5 LT")
        self.assertEqual(item["stats"]["Durabilidade"], "100")

    def test_iron_ore_from_public_json(self):
        response = self.client.get("/items/4001")
        self.assertEqual(response.status_code, 200)
        self.assertIn("4001", self.details)
        item = response.json()
        self.assertEqual(item["id"], 4001)
        self.assertEqual(item["name"], "Minério de Ferro")
        self.assertEqual(item["nameEn"], "Iron Ore")
        self.check_icon(item)
        self.assertTrue(item["iconUrl"].endswith(ORE["image"]))
        self.assertEqual(item["sourceUrl"], "https://bdodb.wiki/items/iron-ore")
        self.assertIsInstance(item["stats"], dict)
        self.assertEqual(item["classes"], [])

    def check_error(self, item_id, status, code):
        response = self.client.get(f"/items/{item_id}")
        self.assertEqual(response.status_code, status)
        error = response.json()
        self.assertEqual(error["type"], code)
        self.assertTrue(error["message"].strip())

    def test_unknown(self):
        self.check_error(999999999, 404, "ITEM_NOT_FOUND")
        self.assertIn("999999999", self.details)

    def test_invalid(self):
        for value in ("abc", "0", "-1", "2147483648"):
            with self.subTest(value=value):
                self.check_error(value, 422, "INVALID_ITEM_ID")

    def test_unavailable(self):
        self.failure = 503
        self.check_error(4001, 502, "UPSTREAM_UNAVAILABLE")

    def test_rate_limit(self):
        self.failure = 429
        self.check_error(4001, 503, "UPSTREAM_RATE_LIMITED")

    def test_timeout(self):
        self.failure = "timeout"
        self.check_error(4001, 504, "UPSTREAM_TIMEOUT")
