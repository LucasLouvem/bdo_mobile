"""O que dá para fazer com um item. Tudo inventado, pelo importador de verdade."""

from test_game_data import GameDataCase
from test_game_import import item, recipe

FLOUR, ALLOY = 1, 8


class UsesTests(GameDataCase):
    def setUp(self):
        super().setUp()
        self.data["items"] = [
            item(FLOUR, "Farinha Azul"), item(2, "Zimbro", marketable=True), item(3, "Água Azul", marketable=True),
            item(4, "Avelã Azul", marketable=True), item(5, "Abacate"), item(6, "Azeite Extra"), item(7, "Sal"),
            item(ALLOY, "Liga"),
        ]
        self.data["recipes"] = [
            recipe(2, (FLOUR, {"count": 3}), (7, {"count": 9}), type="SHAKE"),
            # Igual na quantidade, com outro ingrediente: uma linha só.
            recipe(3, (FLOUR, {"count": 2}), (7, {"count": 1}), n=1),
            recipe(3, (FLOUR, {"count": 2}), (4, {"count": 1}), n=2),
            # A quantidade muda.
            recipe(4, (FLOUR, {"count": 1}), n=1, type="HOUSE", station="Moinho"),
            recipe(4, (FLOUR, {"count": 4}), n=2, type="COOK"),
            # Uma das duas não informa.
            recipe(5, (FLOUR, {"count": 6}), n=1),
            recipe(5, (FLOUR, {}), n=2, countsUnknown=True),
            # Subproduto do 5, e a própria farinha.
            recipe(6, (FLOUR, {"count": 6}), byproductOf="urn::item:5"),
            recipe(FLOUR, (FLOUR, {"count": 1}), (7, {"count": 1})),
            recipe(2, (ALLOY, {"count": 1, "level": 5}), n=3),
            recipe(3, (ALLOY, {"count": 1, "level": 5}), n=4),
            recipe(3, (ALLOY, {"count": 1}), n=5),
        ]
        self.sources.arsha = {3: ("Água Azul", "Blue Water")}

    def uses(self, item_id, offset=0):
        return self.get(f"/items/{item_id}/uses?offset={offset}").json()

    def test_one_row_for_each_product(self):
        self.start()
        page = self.uses(FLOUR)
        self.assertEqual((page["total"], page["nextOffset"]), (4, None))
        shown = {row["name"]: (row["methods"], row["quantity"]) for row in page["items"]}
        cook = {"type": "COOK", "station": None}
        self.assertEqual(shown, {
            "Zimbro": ([{"type": "SHAKE", "station": None}], 3),
            "Água Azul": ([cook], 2),
            "Avelã Azul": ([{"type": "HOUSE", "station": "Moinho"}, cook], None),
            "Abacate": ([cook], None),
        })

    def test_traded_first_then_by_name_ignoring_accents(self):
        self.start()
        self.assertEqual([row["name"] for row in self.uses(FLOUR)["items"]], ["Água Azul", "Avelã Azul", "Zimbro", "Abacate"])

    def test_market_adds_its_name_and_image(self):
        self.start()
        self.get("/search", params={"q": "azul"})
        water = self.uses(FLOUR)["items"][0]
        self.assertEqual((water["id"], water["nameEn"]), (3, "Blue Water"))
        self.assertTrue(water["iconUrl"].startswith("https://"))

    def test_level_only_when_it_is_always_the_same(self):
        self.start()
        self.assertEqual([(r["id"], r["level"]) for r in self.uses(ALLOY)["items"]], [(3, None), (2, 5)])

    def test_pages_never_repeat_nor_skip(self):
        made = range(100, 165)
        # Nomes iguais: só o ID desempata.
        self.data["items"] += [item(i, "Bolo", marketable=i % 2 == 0) for i in made]
        self.data["recipes"] = [recipe(i, (FLOUR, {}), countsUnknown=True) for i in made]
        self.start()
        pages = [self.uses(FLOUR, offset) for offset in (0, 30, 60)]
        self.assertEqual([(p["total"], len(p["items"]), p["nextOffset"]) for p in pages], [(65, 30, 30), (65, 30, 60), (65, 5, None)])
        ids = [row["id"] for page in pages for row in page["items"]]
        self.assertEqual(ids, sorted(made, key=lambda i: (i % 2, i)))
        self.assertEqual(self.uses(FLOUR, 90), {"total": 65, "items": [], "nextOffset": None})

    def test_unused_and_unknown(self):
        self.start()
        self.assertEqual(self.uses(6), {"total": 0, "items": [], "nextOffset": None})
        self.assertEqual(self.get("/items/99/uses", 404).json()["type"], "ITEM_NOT_FOUND")
