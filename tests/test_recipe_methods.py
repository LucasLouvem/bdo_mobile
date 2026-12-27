"""Cada receita é um método completo. Só as exatamente iguais viram uma."""

from test_item_data import OfflineCase

A, B, C, D, E = 101, 102, 103, 104, 105


class RecipeMethodTests(OfflineCase):
    ITEM = 9601

    def methods(self, *recipes):
        """Os IDs e ingredientes de cada método. Cada entrada é (ingredientes, outros campos)."""
        self.game.add(self.ITEM, "Refeição")
        for inputs, fields in recipes:
            self.game.add_recipe(self.ITEM, *inputs, **fields)
        return [
            ([int(i) for i in recipe["ids"]], [(i["id"], i["quantity"]) for i in recipe["ingredients"]])
            for recipe in self.get(f"/items/{self.ITEM}/recipes")
        ]

    def test_one_swapped_ingredient_is_another_method(self):
        self.assertEqual(
            self.methods(([(A, 1), (D, 2)], {}), ([(B, 1), (D, 2)], {}), ([(C, 1), (D, 2)], {})),
            [([0], [(A, 1), (D, 2)]), ([1], [(B, 1), (D, 2)]), ([2], [(C, 1), (D, 2)])],
        )
        for recipe in self.get(f"/items/{self.ITEM}/recipes"):
            for ingredient in recipe["ingredients"]:
                self.assertNotIn("alternatives", ingredient)

    def test_equal_recipes_are_one_in_the_place_of_the_first(self):
        self.assertEqual(
            self.methods(([(A, 1), (D, 2)], {}), ([(B, 1)], {}), ([(D, 2), (A, 1)], {})),
            [([0, 2], [(A, 1), (D, 2)]), ([1], [(B, 1)])],
        )
        self.setUp()
        self.assertEqual(self.methods(([(A, None)], {}), ([(A, None)], {})), [([0, 1], [(A, None)])])

    def test_any_difference_keeps_them_apart(self):
        base = [(A, 1), (D, 2)]
        for name, first, second in (
            ("quantidade", (base, {}), ([(A, 5), (D, 2)], {})),
            ("quantidade desconhecida", (base, {}), ([(A, None), (D, 2)], {})),
            ("aprimoramento", ([(A, 1, 1)], {}), ([(A, 1, 2)], {})),
            ("ingrediente a mais", (base, {}), ([*base, (E, 1)], {})),
            ("tipo", (base, {}), (base, {"kind": "ALCHEMY"})),
            ("oficina", (base, {"station": "X"}), (base, {"station": "Y"})),
            ("subproduto", (base, {}), (base, {"byproduct_of": 7})),
            ("principal", (base, {"byproduct_of": 8}), (base, {"byproduct_of": 7})),
        ):
            with self.subTest(name):
                self.setUp()
                self.assertEqual([ids for ids, _ in self.methods(first, second)], [[0], [1]])
