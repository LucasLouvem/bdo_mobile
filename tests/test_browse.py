"""DEV-010. Categorias e lista para explorar, só com a lista do mercado e sem rede."""

import unittest
from unittest.mock import patch

from offline import Sources, start_app, velia


class BrowseTests(unittest.TestCase):
    def setUp(self):
        self.sources = Sources()
        self.client = start_app(self, self.sources)

    def add(self, item_id, main, sub, trades, name=None, name_en=None):
        name = name or f"Item {item_id}"
        self.sources.arsha[item_id] = (name, name_en or f"{name} EN")
        self.sources.sales[item_id] = (main, sub, trades)

    def get(self, status=200, path="/browse", **params):
        response = self.client.get(path, params=params)
        self.assertEqual(response.status_code, status, response.text[:300])
        return response.json()

    def ids(self, **params):
        return [item["id"] for item in self.get(**params)["items"]]

    def test_categories(self):
        categories = self.get(path="/categories")
        self.assertEqual(
            [category["name"] for category in categories],
            ["Todos", "Alquimia", "Culinária", "Poções", "Materiais", "Aprimoramento",
             "Cristais", "Equipamentos", "Ferramentas", "Outros"],
        )
        self.assertEqual(self.sources.calls, [], "categorias não dependem de fonte")
        subs = {c["key"]: [sub["name"] for sub in c["subs"]] for c in categories}
        self.assertEqual(len(subs["materiais"]), 11)
        self.assertEqual(len(subs["equipamentos"]), 5)
        self.assertEqual(subs["todos"], [])

    def test_mapping(self):
        codes = {
            "alquimia": [(35, 1), (35, 2), (35, 3), (45, 1), (45, 4)],
            "culinaria": [(35, 4), (35, 5)],
            "pocoes": [(35, 6)],
            "materiais": [(25, 1), (25, 11), (25, 99)],
            "aprimoramento": [(30, 1)],
            "cristais": [(50, 2)],
            "equipamentos": [(1, 1), (5, 1), (10, 1), (15, 6), (20, 4)],
            "ferramentas": [(40, 9)],
            "outros": [(35, 7), (35, 99), (55, 1), (70, 1), (999, 1)],
        }
        expected, item_id = {}, 0
        for category, pairs in codes.items():
            for main, sub in pairs:
                item_id += 1
                self.add(item_id, main, sub, 1000 - item_id)
                expected.setdefault(category, []).append(item_id)
        # Sem os campos de categoria, o item vai para Outros.
        self.sources.arsha[500] = ("Sem categoria", "No category")
        expected["outros"].append(500)
        for category, ids in expected.items():
            with self.subTest(category=category):
                self.assertEqual(self.ids(category=category), ids)
        listed = [i for category, ids in expected.items() if category != "outros" for i in ids]
        self.assertEqual(self.ids(), listed, "Todos não traz Outros")

    def test_every_sub_filter_selects_part_of_its_category(self):
        for number, (main, sub) in enumerate(
            [(25, n) for n in range(1, 12)] + [(n, 1) for n in (1, 5, 10, 15, 20)]
            + [(35, 1), (45, 1)], 1,
        ):
            self.add(number, main, sub, 1)
        for category in self.get(path="/categories"):
            if category["subs"]:
                with self.subTest(category=category["key"]):
                    found = [
                        i for sub in category["subs"]
                        for i in self.ids(category=category["key"], sub=sub["key"])
                    ]
                    self.assertCountEqual(found, self.ids(category=category["key"]))

    def test_order_by_sales_with_stable_tie(self):
        for item_id, trades in ((9, 5), (3, 5), (7, 50), (1, 0)):
            self.add(item_id, 25, 1, trades)
        self.assertEqual(self.ids(), [7, 3, 9, 1])

    def test_pages_cover_everything_once(self):
        for item_id in range(1, 71):
            self.add(item_id, 35, 4, item_id % 7)
        pages = [self.get(category="culinaria", offset=n) for n in (0, 30, 60, 90)]
        self.assertEqual([len(page["items"]) for page in pages], [30, 30, 10, 0])
        self.assertEqual({page["total"] for page in pages}, {70})
        ids = [item["id"] for page in pages for item in page["items"]]
        self.assertEqual(sorted(ids), list(range(1, 71)))

    def test_item_has_the_search_format(self):
        self.add(4067, 25, 1, 9, "Barra de Bronze", "Bronze Ingot")
        [item] = self.get()["items"]
        [found] = self.client.get("/search", params={"q": "bronze"}).json()
        self.assertEqual(item, found)

    def test_duplicates_form_one_row_with_the_best_seller(self):
        self.add(1, 25, 1, 5, "Pedra", "Stone")
        self.add(2, 25, 1, 80, "PEDRA", "stone")
        self.add(3, 25, 1, 7, "Pedra", "Other Stone")
        page = self.get()
        self.assertEqual([(i["id"], i["versions"]) for i in page["items"]], [(2, 2), (3, 1)])
        self.assertEqual(page["total"], 2)

    def test_invalid_filters(self):
        for params, code in (
            ({"category": "nada"}, "INVALID_CATEGORY"),
            ({"category": "materiais", "sub": "nada"}, "INVALID_CATEGORY"),
            ({"category": "culinaria", "sub": "minerios"}, "INVALID_CATEGORY"),
            ({"offset": -1}, "INVALID_OFFSET"),
        ):
            with self.subTest(params=params):
                self.assertEqual(self.get(422, **params)["type"], code)
        self.assertEqual(self.sources.calls, [])

    def test_does_not_touch_other_sources(self):
        self.add(1, 25, 1, 5)
        self.sources.down["velia"] = "timeout"
        self.assertEqual(self.ids(), [1])
        self.assertEqual(set(self.sources.calls), {"/v2/sa/market"})

    def test_list_is_shared_with_the_search(self):
        self.add(1, 25, 1, 5)
        self.sources.velia = {2: velia("Item extra", "Extra item")}
        self.ids()
        self.client.get("/search", params={"q": "item"})
        self.ids()
        self.assertEqual(self.sources.calls.count("/v2/sa/market"), 2, "uma vez por idioma")

    def test_one_language_is_enough(self):
        self.add(1, 25, 1, 5, "Pedra", "Stone")
        self.add(2, 25, 1, 4, "Pedra", "Rock")
        self.sources.down["arsha-en"] = 503
        # Sem o nome em inglês não dá para dizer que são duplicados.
        self.assertEqual(self.ids(), [1, 2])

    def test_source_down_is_an_error_and_recovers(self):
        self.add(1, 25, 1, 5)
        with patch("listing.monotonic", return_value=1000.0) as clock:
            self.sources.down["arsha"] = "timeout"
            self.assertEqual(self.get(504)["type"], "UPSTREAM_TIMEOUT")
            self.sources.down.clear()
            clock.return_value += 60
            self.assertEqual(self.ids(), [1])
            # Depois de carregada, a lista antiga vale mais que um erro.
            self.sources.down["arsha"] = 503
            clock.return_value += 7 * 24 * 3600
            self.assertEqual(self.ids(), [1])
