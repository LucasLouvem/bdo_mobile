"""DEV-008. ID como chave: nomes, receitas, versões e preço, sem rede."""

import unittest
from unittest.mock import patch

from offline import Sources, start_app, velia

BRONZE, COPPER, TIN = 4067, 4057, 4060


class OfflineCase(unittest.TestCase):
    def setUp(self):
        self.sources = Sources()
        self.client = start_app(self, self.sources)

    def get(self, path, status=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status, response.text[:300])
        return response.json()

    def search(self, query):
        response = self.client.get("/search", params={"q": query})
        self.assertEqual(response.status_code, 200, response.text[:300])
        return response.json()

    def assert_error(self, path, status, code):
        self.assertEqual(self.get(path, status)["type"], code)


class NameTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {BRONZE: ("Barra de Bronze", "Bronze Ingot"), 9: ("Só Arsha", "NONAME")}
        self.sources.velia = {
            BRONZE: velia("Lingote de Bronze", "Bronze Bar", 25),
            7: velia("Elmo Tuvala", "Tuvala Helmet"),
        }

    def test_arsha_name_prevails_and_every_name_finds_the_same_id(self):
        for query in ("Barra de Bronze", "Bronze Ingot", "Lingote de Bronze", "bronze bar"):
            with self.subTest(query=query):
                [item] = self.search(query)
                self.assertEqual(
                    (item["id"], item["name"], item["nameEn"]),
                    (BRONZE, "Barra de Bronze", "Bronze Ingot"),
                )

    def test_velia_fills_untradable_item(self):
        [item] = self.search("elmo")
        self.assertEqual((item["id"], item["name"], item["iconUrl"]), (7, "Elmo Tuvala", None))

    def test_noname_is_never_exposed(self):
        self.assertEqual(self.search("noname"), [])
        self.assertEqual(self.search("arsha")[0]["nameEn"], "Só Arsha")

    def test_velia_answers_when_arsha_is_down(self):
        self.sources.down["arsha"] = 503
        [item] = self.search("lingote")
        self.assertEqual((item["id"], item["name"]), (BRONZE, "Lingote de Bronze"))

    def test_sheet_uses_arsha_pt_and_wiki_en(self):
        self.sources.add_item(BRONZE, "Bronze Ingot Wiki")
        item = self.get(f"/items/{BRONZE}")
        self.assertEqual(
            (item["name"], item["nameEn"], item["category"]),
            ("Barra de Bronze", "Bronze Ingot Wiki", "Material"),
        )

    def test_sheet_survives_wiki_failure(self):
        self.sources.down["items"] = "timeout"
        item = self.get(f"/items/{BRONZE}")
        self.assertEqual((item["name"], item["nameEn"]), ("Barra de Bronze", "Bronze Ingot"))


class RecipeTests(OfflineCase):
    PATH = f"/items/{BRONZE}/recipes"

    def setUp(self):
        super().setUp()
        self.sources.arsha = {
            BRONZE: ("Barra de Bronze", "Bronze Ingot"),
            COPPER: ("Fragmento do Cobre Derretido", "Melted Copper Shard"),
            TIN: ("Fragmento do Estanho Derretido", "Melted Tin Shard"),
        }
        self.sources.velia = {1: velia("Prata", "Silver")}
        self.inputs = [(f"urn::item:{COPPER}", 5), (f"urn::item:{TIN}", 5)]
        self.sources.add_item(BRONZE, "Bronze Ingot", ["4067-0"])
        self.sources.add_recipe("4067-0", self.inputs)

    def test_bronze(self):
        icon = "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/{}.png"
        self.assertEqual(self.get(self.PATH), [{
            "ids": ["4067-0"], "type": "HEAT", "station": None, "byproductOf": None,
            "ingredients": [
                {"id": COPPER, "name": "Fragmento do Cobre Derretido",
                 "nameEn": "Melted Copper Shard", "iconUrl": icon.format(COPPER), "quantity": 5,
                 "alternatives": []},
                {"id": TIN, "name": "Fragmento do Estanho Derretido",
                 "nameEn": "Melted Tin Shard", "iconUrl": icon.format(TIN), "quantity": 5,
                 "alternatives": []},
            ],
        }])

    def test_equal_methods_are_merged_and_different_ones_kept(self):
        self.sources.add_item(BRONZE, "Bronze Ingot", ["4067-0", "4067-1", "4067-2", "4067-3"])
        for recipe in ("4067-1", "4067-2"):
            self.sources.add_recipe(recipe, self.inputs, kind="HOUSE", station="Mineral Workshop")
        self.sources.add_recipe("4067-3", self.inputs[:1])
        self.assertEqual(
            [(r["ids"], r["type"], r["station"], len(r["ingredients"])) for r in self.get(self.PATH)],
            [(["4067-0"], "HEAT", None, 2),
             (["4067-1", "4067-2"], "HOUSE", "Mineral Workshop", 2),
             (["4067-3"], "HEAT", None, 1)],
        )

    def test_item_without_recipe(self):
        self.sources.add_item(COPPER, "Melted Copper Shard")
        self.assertEqual(self.get(f"/items/{COPPER}/recipes"), [])

    def test_unknown_item(self):
        self.assert_error("/items/999/recipes", 404, "ITEM_NOT_FOUND")
        self.assert_error("/items/0/recipes", 422, "INVALID_ITEM_ID")

    def test_source_failure_is_an_error_not_an_empty_list(self):
        for source, failure, status, code in (
            ("items", 503, 502, "UPSTREAM_UNAVAILABLE"),
            ("recipes", 429, 503, "UPSTREAM_RATE_LIMITED"),
            ("recipes", "timeout", 504, "UPSTREAM_TIMEOUT"),
        ):
            with self.subTest(source=source, failure=failure):
                self.sources.down = {source: failure}
                self.assert_error(self.PATH, status, code)
        self.sources.down = {}
        self.assertEqual(len(self.get(self.PATH)), 1, "falha não pode ficar em cache")

    def test_listed_recipe_missing_or_invalid(self):
        for body in (None, "não é json", "{}"):
            with self.subTest(body=body):
                self.sources.recipes["4067-0"] = body
                self.assert_error(self.PATH, 502, "UPSTREAM_INVALID_RESPONSE")

    def test_recipe_of_another_item_is_refused(self):
        self.sources.recipes["4067-0"]["data"]["output"] = "urn::item:1"
        self.assert_error(self.PATH, 502, "UPSTREAM_INVALID_RESPONSE")

    def test_unusual_ingredients_are_kept(self):
        self.sources.add_recipe(
            "4067-0",
            [("urn::item-group:3", 2), ("urn::item:55", 1), ("urn::item:56", 1)],
            names={"urn::item-group:3": "Any Ore", "urn::item:55": "Mystery"},
        )
        [recipe] = self.get(self.PATH)
        self.assertEqual(
            [(i["id"], i["name"], i["nameEn"], i["quantity"]) for i in recipe["ingredients"]],
            [(None, "Any Ore", "Any Ore", 2), (55, "Mystery", "Mystery", 1), (56, None, None, 1)],
        )

    def test_recipe_survives_catalog_failure(self):
        self.sources.down = {"arsha": 503, "velia": 503}
        self.sources.recipes["4067-0"]["relations"] = [
            {"key": f"urn::item:{COPPER}", "role": "ingredient", "name": "Melted Copper Shard"}
        ]
        first = self.get(self.PATH)[0]["ingredients"][0]
        self.assertEqual((first["id"], first["name"]), (COPPER, "Melted Copper Shard"))

    def test_concurrency_limit_and_cache(self):
        recipes = [f"4067-{n}" for n in range(25)]
        self.sources.add_item(BRONZE, "Bronze Ingot", recipes)
        for n, recipe in enumerate(recipes):
            self.sources.add_recipe(recipe, [(f"urn::item:{COPPER}", n + 1)])
        self.sources.delay = 0.01
        self.assertEqual(len(self.get(self.PATH)), 25)
        self.assertGreater(self.sources.peak, 1)
        self.assertLessEqual(self.sources.peak, 5)
        self.sources.calls.clear()
        self.assertEqual(len(self.get(self.PATH)), 25)
        self.assertEqual(self.sources.calls, [])

    def test_cycle_reads_only_one_level(self):
        self.sources.add_item(COPPER, "Melted Copper Shard", ["4057-0"])
        self.sources.add_recipe("4057-0", [(f"urn::item:{BRONZE}", 1)])
        self.sources.calls.clear()
        self.assertEqual(self.get(self.PATH)[0]["ingredients"][0]["id"], COPPER)
        self.assertNotIn("/api/catalogue/recipes/4057-0", self.sources.calls)
        self.assertEqual(self.get("/items/4057/recipes")[0]["ingredients"][0]["id"], BRONZE)


class VersionTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {30: ("Peixe", "Fish")}
        self.sources.velia = {
            10: velia("Peixe", "Fish"), 20: velia("PÉIXE ", "fish", 25), 30: velia("Peixe", "Fish"),
            40: velia("Peixe", "Another Fish"),
            50: velia("Rosa", "Rose"), 51: velia("Rosa", "Rose"),
            60: velia("Lírio", "Lily"), 61: velia("Lírio", "Lily", 25),
            694105: velia("Elmo Tuvala", "Tuvala Helmet"), 695105: velia("Elmo Tuvala", "Tuvala Helmet"),
            694127: velia("Adaga Tuvala", "Tuvala Dagger"), 695127: velia("Adaga Tuvala", "Tuvala Dagger"),
        }

    def versions(self, item_id):
        return self.get(f"/items/{item_id}/versions")

    def test_group_has_one_row_and_keeps_every_id(self):
        rows = {row["id"]: row["versions"] for row in self.search("peixe")}
        self.assertEqual(rows, {30: 3, 40: 1})
        page = self.versions(30)
        self.assertEqual((page["total"], [v["id"] for v in page["versions"]]), (2, [20, 10]))
        self.assertEqual(self.versions(40), {"total": 0, "versions": []})

    def test_principal_rule(self):
        for query, principal in (
            ("fish", 30),  # negociável
            ("lily", 61),  # com categoria
            ("rose", 50),  # menor ID
            ("tuvala helmet", 695105),  # par Tuvala: o registro novo é o completo
            ("tuvala dagger", 695127),
        ):
            with self.subTest(query=query):
                self.assertEqual(self.search(query)[0]["id"], principal)

    def test_versions_carry_real_data(self):
        self.sources.add_item(10, "Fish", weight=2)
        [version] = [v for v in self.versions(30)["versions"] if v["id"] == 10]
        self.assertEqual((version["tradable"], version["stats"]), (False, {"Peso": "2 LT"}))
        [version] = [v for v in self.versions(10)["versions"] if v["id"] == 30]
        self.assertTrue(version["tradable"])

    def test_versions_are_paged_to_limit_external_reads(self):
        self.sources.velia = {i: velia("Pedra", "Stone") for i in range(100, 125)}
        first = self.versions(100)
        self.assertEqual((first["total"], len(first["versions"])), (24, 10))
        self.assertLessEqual(sum("/catalogue/items/" in path for path in self.sources.calls), 10)
        rest = [self.get(f"/items/100/versions?offset={n}")["versions"] for n in (10, 20)]
        ids = [v["id"] for page in (first["versions"], *rest) for v in page]
        self.assertEqual(ids, list(range(101, 125)))

    def test_versions_of_unknown_item(self):
        self.assert_error("/items/999/versions", 404, "ITEM_NOT_FOUND")


class PriceCacheTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.price(100)

    def price(self, base):
        self.sources.prices[5] = {
            "name": "X", "id": 5, "sid": 0, "minEnhance": 0, "maxEnhance": 0, "basePrice": base,
            "currentStock": 0, "totalTrades": 0, "priceMin": 1, "priceMax": 200,
            "lastSoldPrice": 0, "lastSoldTime": 0,
        }

    def base_price(self):
        return self.get("/market/5")["enhancements"][0]["basePrice"]

    def test_cache_expires(self):
        import prices
        self.assertLessEqual(prices.CACHE_SECONDS, 60)
        with patch("cache.monotonic", return_value=1000) as clock:
            self.assertEqual(self.base_price(), 100)
            self.price(150)
            self.assertEqual(self.base_price(), 100)
            clock.return_value += prices.CACHE_SECONDS
            self.assertEqual(self.base_price(), 150)

    def test_errors_are_not_cached(self):
        for failure, status in ((503, 502), ("timeout", 504)):
            self.sources.down["prices"] = failure
            self.get("/market/5", status)
        self.sources.down.clear()
        self.assertEqual(self.base_price(), 100)
