"""Subprodutos nos dois sentidos."""

from test_item_data import OfflineCase

SEAL, AGILE, SAP = 694, 695, 5004


class ByproductTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {SEAL: ("Elixir da Foca", "Elixir of Seal")}
        self.game.add(SEAL, "Elixir da Foca", has_byproducts=True)
        self.game.add(AGILE, "Elixir da Foca Ágil", icon=True)
        self.game.add(SAP, "Seiva de Bétula")
        self.game.add_recipe(SEAL, (SAP, 1), kind="ALCHEMY")
        self.game.add_recipe(AGILE, (SAP, 1), kind="ALCHEMY", byproduct_of=SEAL)
        self.game.add_recipe(AGILE, (SEAL, 3), kind="SIMPLE_ALCHEMY")

    def test_byproduct_recipe_names_its_principal(self):
        byproduct, common = self.get(f"/items/{AGILE}/recipes")
        self.assertEqual(
            (byproduct["byproductOf"]["id"], byproduct["byproductOf"]["name"]), (SEAL, "Elixir da Foca"),
        )
        self.assertEqual([i["id"] for i in byproduct["ingredients"]], [SAP])
        self.assertEqual((common["ids"], common["byproductOf"]), (["2"], None))

    def test_principal_lists_each_byproduct_once_and_keeps_its_recipe(self):
        self.game.add_recipe(AGILE, (SAP, 9), byproduct_of=SEAL)
        self.assertTrue(self.get(f"/items/{SEAL}")["hasByproducts"])
        self.assertEqual(self.get(f"/items/{SEAL}/byproducts"), [{
            "id": AGILE, "name": "Elixir da Foca Ágil", "nameEn": None, "iconUrl": f"/items/{AGILE}/icon",
        }])
        self.assertEqual([r["ids"] for r in self.get(f"/items/{SEAL}/recipes")], [["0"]])

    def test_item_without_byproduct_and_unknown_item(self):
        self.assertFalse(self.get(f"/items/{AGILE}")["hasByproducts"])
        self.assertEqual(self.get(f"/items/{AGILE}/byproducts"), [])
        self.assert_error("/items/999/byproducts", 404, "ITEM_NOT_FOUND")
