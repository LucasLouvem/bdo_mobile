"""ID como chave: nomes, ficha, receitas, versões e preço, com o jogo e a Arsha simulados."""

import unittest
from unittest.mock import patch

from offline import Sources, price, start_app

BRONZE, COPPER, TIN = 4067, 4057, 4060
MARKET_ICON = "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/{}.png"


class OfflineCase(unittest.TestCase):
    def setUp(self):
        self.sources = Sources()
        self.game = self.sources.game
        self.sources.arsha = {1_000_000: ("Barco Qualquer", "Any Boat")}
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
        self.game.add(BRONZE, "Lingote de Bronze", icon=True)
        self.game.add(7, "Elmo Azul", icon=True)
        self.game.add(8)

    def test_market_name_prevails_and_every_name_finds_the_same_id(self):
        for query in ("Barra de Bronze", "Bronze Ingot", "lingote de brônze"):
            with self.subTest(query=query):
                [item] = self.search(query)
                self.assertEqual(
                    (item["id"], item["name"], item["nameEn"], item["iconUrl"]),
                    (BRONZE, "Barra de Bronze", "Bronze Ingot", MARKET_ICON.format(BRONZE)),
                )

    def test_untradable_item_comes_from_the_game_without_english(self):
        [item] = self.search("elmo")
        self.assertEqual(item, {
            "id": 7, "name": "Elmo Azul", "nameEn": "Elmo Azul", "iconUrl": "/items/7/icon", "versions": 1,
        })

    def test_noname_is_never_exposed(self):
        self.assertEqual(self.search("noname"), [])
        self.assertEqual(self.search("arsha")[0]["nameEn"], "Só Arsha")

    def test_game_answers_when_arsha_is_down(self):
        self.sources.down["arsha"] = 503
        [item] = self.search("lingote")
        self.assertEqual((item["id"], item["name"]), (BRONZE, "Lingote de Bronze"))

    def test_unnamed_item(self):
        item = self.get("/items/8")
        self.assertEqual((item["name"], item["nameEn"]), ("Item sem nome", "Item sem nome"))


class SheetTests(OfflineCase):
    def test_complete_equipment(self):
        self.game.add(
            3, "Adaga Azul", icon=True, category="Arma secundária", grade=3, weight=5, max_durability=100,
            max_enhance=20, classes=["Ranger", "DarkKnight", "Shai"], description="Adaga com um corvo.",
            base_stats={"apMin": 4, "apMax": 6, "ap": 5, "dp": 4, "accuracy": 1, "evasion": 2.5, "damageReduction": 0},
        )
        self.assertEqual(self.get("/items/3"), {
            "id": 3, "name": "Adaga Azul", "nameEn": "Adaga Azul", "category": "Arma secundária",
            "description": "Adaga com um corvo.", "effects": [], "iconUrl": "/items/3/icon", "grade": 3,
            "stats": {"PA": "4–6", "PD": "4", "Precisão": "1", "Evasão": "2,5", "Peso": "5 LT",
                      "Durabilidade": "100", "Aprimoramento": "até +20"},
            "classes": ["Caçadora", "Cavaleira das Trevas", "Shai"],
            "source": "Dados do jogo de 24/12/2026", "versions": 1, "hasByproducts": False,
        })

    def test_equipment_without_text_is_described_by_its_classes(self):
        self.game.add(3, "Adaga Azul", category="Arma secundária", classes=["Ranger", "Wizard", "Witch"])
        self.assertEqual(
            self.get("/items/3")["description"], "Arma secundária para Caçadora, Mago e Bruxa.",
        )

    def test_use_text_covers_a_missing_description_without_its_question(self):
        self.game.add(3, "Baú", use_text="Obtém uma flor.\n\nGostaria de abrir agora?")
        self.assertEqual(self.get("/items/3")["description"], "Obtém uma flor.")
        self.game.add(4, "Baú", description="Um baú.", use_text="Obtém uma flor.")
        self.assertEqual(self.get("/items/4")["description"], "Um baú.")
        self.game.add(5, "Baú", use_text="Deseja usar?")
        self.assertIsNone(self.get("/items/5")["description"])

    def test_market_category_and_english_name(self):
        self.sources.arsha = {5: ("Sopa", "Soup")}
        self.sources.sales = {5: (35, 4, 1)}
        self.game.add(5, "Sopa", icon=True)
        item = self.get("/items/5")
        self.assertEqual((item["nameEn"], item["category"], item["iconUrl"]), ("Soup", "Consumível", "/items/5/icon"))

    def test_unknown_and_invalid(self):
        self.assert_error("/items/999", 404, "ITEM_NOT_FOUND")
        for value in ("abc", "0", "-1", "2147483648"):
            with self.subTest(value=value):
                self.assert_error(f"/items/{value}", 422, "INVALID_ITEM_ID")

    def test_market_down_does_not_affect_what_the_game_knows(self):
        self.game.add(5, "Sopa")
        self.sources.down["arsha"] = "timeout"
        self.assertEqual(self.get("/items/5")["name"], "Sopa")
        # Sem o mercado, não dá para dizer que ele não tem o item.
        self.assert_error("/items/999", 504, "UPSTREAM_TIMEOUT")


class WithoutGameDataTests(OfflineCase):
    """Sem importação ou sem banco, como em produção: o mercado continua inteiro."""

    def setUp(self):
        super().setUp()
        self.game.down = True
        self.sources.arsha = {5: ("Sopa", "Soup"), 6: ("Sopa", "Soup")}
        self.sources.sales = {5: (35, 4, 1)}
        self.sources.prices[5] = price(5)

    def test_market_search_and_prices(self):
        response = self.client.get("/search", params={"q": "soup"})
        self.assertEqual([item["id"] for item in response.json()], [5])
        # Os itens fora do mercado não aparecem, e a busca avisa.
        self.assertEqual(response.headers["x-search-incomplete"], "true")
        empty = self.client.get("/search", params={"q": "elmo"})
        self.assertEqual((empty.status_code, empty.json()), (200, []))
        self.assertIn("x-search-incomplete", empty.headers)
        self.assertEqual(self.get("/browse")["total"], 1)
        self.get("/market/5")

    def test_sheet_has_what_the_market_knows(self):
        item = self.get("/items/5")
        self.assertEqual(
            (item["name"], item["nameEn"], item["category"], item["iconUrl"], item["versions"]),
            ("Sopa", "Soup", "Consumível", MARKET_ICON.format(5), 2),
        )
        self.assertEqual((item["description"], item["grade"], item["stats"]), (None, None, {}))
        self.assertIn("Arsha", item["source"])
        self.assertNotIn("jogo", item["source"])
        self.assertEqual([v["id"] for v in self.get("/items/5/versions")["versions"]], [6])

    def test_game_parts_say_what_is_missing(self):
        for path in ("/items/5/recipes", "/items/5/uses", "/items/5/byproducts", "/items/5/sources",
                     "/items/5/sources/nodes", "/items/999", "/items/999/versions"):
            with self.subTest(path=path):
                error = self.get(path, 503)
                self.assertEqual((error["type"], error["statusCode"]), ("GAME_DATA_UNAVAILABLE", 503))
                self.assertIn("dados do jogo", error["message"])
                self.assertNotRegex(error["message"] + error["action"], "internet|conex")

    def test_comes_back(self):
        self.get("/items/5/recipes", 503)
        self.game.down = False
        self.game.add(5, "Sopa")
        self.assertEqual(self.get("/items/5/recipes"), [])


class RecipeTests(OfflineCase):
    PATH = f"/items/{BRONZE}/recipes"

    def setUp(self):
        super().setUp()
        self.sources.arsha = {BRONZE: ("Barra de Bronze", "Bronze Ingot"), COPPER: ("Cobre", "Copper")}
        for item_id, name in ((BRONZE, "Barra de Bronze"), (COPPER, "Cobre"), (TIN, "Estanho")):
            self.game.add(item_id, name, icon=True)

    def test_bronze(self):
        self.game.add_recipe(BRONZE, (COPPER, 5), (TIN, 5), kind="HEAT")
        self.assertEqual(self.get(self.PATH), [{
            "ids": ["0"], "type": "HEAT", "station": None, "byproductOf": None,
            "ingredients": [
                {"id": COPPER, "name": "Cobre", "nameEn": "Copper", "iconUrl": MARKET_ICON.format(COPPER),
                 "quantity": 5, "level": None, "alternatives": []},
                {"id": TIN, "name": "Estanho", "nameEn": None, "iconUrl": f"/items/{TIN}/icon",
                 "quantity": 5, "level": None, "alternatives": []},
            ],
        }])

    def test_unknown_quantity_and_level(self):
        self.game.add_recipe(BRONZE, (COPPER, None), (TIN, None))
        self.game.add_recipe(BRONZE, (COPPER, 1, 3))
        unknown, level = self.get(self.PATH)
        self.assertEqual([i["quantity"] for i in unknown["ingredients"]], [None, None])
        self.assertEqual([(i["quantity"], i["level"]) for i in level["ingredients"]], [(1, 3)])

    def test_equal_methods_are_merged_and_different_ones_kept(self):
        self.game.add_recipe(BRONZE, (COPPER, 5), (TIN, 5))
        for _ in range(2):
            self.game.add_recipe(BRONZE, (COPPER, 5), (TIN, 5), kind="HOUSE", station="Oficina")
        self.game.add_recipe(BRONZE, (COPPER, 5))
        self.assertEqual(
            [(r["ids"], r["type"], r["station"], len(r["ingredients"])) for r in self.get(self.PATH)],
            [(["0"], "COOK", None, 2), (["1", "2"], "HOUSE", "Oficina", 2), (["3"], "COOK", None, 1)],
        )

    def test_item_without_recipe_and_unknown_item(self):
        self.assertEqual(self.get(self.PATH), [])
        self.assert_error("/items/999/recipes", 404, "ITEM_NOT_FOUND")
        self.assert_error("/items/0/recipes", 422, "INVALID_ITEM_ID")

    def test_market_down_only_takes_the_english_name(self):
        self.game.add_recipe(BRONZE, (COPPER, 5))
        self.sources.down["arsha"] = 503
        [ingredient] = self.get(self.PATH)[0]["ingredients"]
        self.assertEqual(
            (ingredient["name"], ingredient["nameEn"], ingredient["iconUrl"]),
            ("Cobre", None, f"/items/{COPPER}/icon"),
        )

    def test_unnamed_ingredient_is_kept(self):
        self.game.add(55)
        self.game.add_recipe(BRONZE, (55, 1))
        [ingredient] = self.get(self.PATH)[0]["ingredients"]
        self.assertEqual((ingredient["id"], ingredient["name"]), (55, None))


class VersionTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {30: ("Peixe", "Fish"), 70: ("Pedra", "Stone"), 71: ("Pedra", "Rock")}
        for item_id, name, category in (
            (10, "Peixe", None), (20, "PÉIXE ", "Material"), (30, "Peixe", None), (50, "Rosa", None),
            (51, "Rosa", None), (60, "Lírio", None), (61, "Lírio", "Material"), (70, "Pedra", None),
            (71, "Pedra", None), (72, "Pedra", None),
        ):
            self.game.add(item_id, name, category=category)

    def versions(self, item_id):
        return self.get(f"/items/{item_id}/versions")

    def test_group_has_one_row_and_keeps_every_id(self):
        self.assertEqual({row["id"]: row["versions"] for row in self.search("peixe")}, {30: 3})
        page = self.versions(30)
        self.assertEqual((page["total"], [v["id"] for v in page["versions"]]), (2, [20, 10]))
        self.assertEqual(self.get("/items/10")["versions"], 3)

    def test_two_english_names_do_not_decide_for_an_item_without_one(self):
        rows = {row["id"]: row["versions"] for row in self.search("pedra")}
        self.assertEqual(rows, {70: 1, 71: 1, 72: 1})

    def test_principal_is_tradable_then_has_category_then_lowest_id(self):
        for query, principal in (("peixe", 30), ("lirio", 61), ("rosa", 50)):
            with self.subTest(query=query):
                self.assertEqual(self.search(query)[0]["id"], principal)

    def test_versions_carry_real_data(self):
        self.game.add(10, "Peixe", weight=2)
        [version] = [v for v in self.versions(30)["versions"] if v["id"] == 10]
        self.assertEqual((version["tradable"], version["stats"]), (False, {"Peso": "2 LT"}))
        [version] = [v for v in self.versions(10)["versions"] if v["id"] == 30]
        self.assertTrue(version["tradable"])

    def test_pages(self):
        for item_id in range(100, 125):
            self.game.add(item_id, "Areia")
        pages = [self.get(f"/items/100/versions?offset={n}") for n in (0, 10, 20)]
        self.assertEqual([(p["total"], len(p["versions"])) for p in pages], [(24, 10), (24, 10), (24, 4)])
        self.assertEqual([v["id"] for p in pages for v in p["versions"]], list(range(101, 125)))

    def test_versions_of_unknown_item(self):
        self.assert_error("/items/999/versions", 404, "ITEM_NOT_FOUND")


class PriceCacheTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.prices[5] = price(5, 100)

    def base_price(self):
        return self.get("/market/5")["enhancements"][0]["basePrice"]

    def test_cache_expires(self):
        import prices
        self.assertLessEqual(prices.CACHE_SECONDS, 60)
        with patch("cache.monotonic", return_value=1000) as clock:
            self.assertEqual(self.base_price(), 100)
            self.sources.prices[5] = price(5, 150)
            self.assertEqual(self.base_price(), 100)
            clock.return_value += prices.CACHE_SECONDS
            self.assertEqual(self.base_price(), 150)

    def test_errors_are_not_cached(self):
        for failure, status in ((503, 502), ("timeout", 504)):
            self.sources.down["prices"] = failure
            self.get("/market/5", status)
        self.sources.down.clear()
        self.assertEqual(self.base_price(), 100)
