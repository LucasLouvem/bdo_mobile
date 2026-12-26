"""DEV-012. Receitas que só diferem em um ingrediente viram uma, com as opções dele."""

from test_item_data import OfflineCase

A, B, C, D, E = 101, 102, 103, 104, 105


class RecipeOptionTests(OfflineCase):
    ITEM = 9601

    def recipes(self, *inputs, **common):
        """Cada entrada é uma lista de ingredientes, ou um dict com `inputs` e outros campos."""
        self.game.add(self.ITEM, "Refeição")
        for recipe in inputs:
            fields = recipe if isinstance(recipe, dict) else {"inputs": recipe}
            extra = {key: value for key, value in fields.items() if key != "inputs"}
            self.game.add_recipe(self.ITEM, *fields["inputs"], **{**common, **extra})
        return [
            (
                [int(recipe_id) for recipe_id in recipe["ids"]],
                [
                    (i["id"], i["quantity"], [option["id"] for option in i["alternatives"]])
                    for i in recipe["ingredients"]
                ],
            )
            for recipe in self.get(f"/items/{self.ITEM}/recipes")
        ]

    def test_balenos_meal(self):
        self.sources.arsha = {9282: ("Queijo Gratinado Gostoso", "Good Cheese Gratin")}
        rest = [(9404, 1), (9417, 1), (9241, 2), (9213, 2)]
        [(ids, ingredients)] = self.recipes([(9203, 1), *rest], [(9282, 1), *rest])
        self.assertEqual(ids, [0, 1])
        self.assertEqual(
            ingredients, [(9203, 1, [9282]), *[(item, count, []) for item, count in rest]]
        )
        [recipe] = self.get("/items/9601/recipes")
        self.assertEqual(recipe["ingredients"][0]["alternatives"], [{
            "id": 9282, "name": "Queijo Gratinado Gostoso", "nameEn": "Good Cheese Gratin",
            "iconUrl": "https://s1.pearlcdn.com/NAEU/TradeMarket/Common/img/BDO/item/9282.png",
        }])

    def test_three_options(self):
        self.assertEqual(
            self.recipes([(A, 1), (D, 2)], [(B, 1), (D, 2)], [(C, 1), (D, 2)]),
            [([0, 1, 2], [(A, 1, [B, C]), (D, 2, [])])],
        )

    def test_order_does_not_matter(self):
        self.assertEqual(
            self.recipes([(A, 1), (D, 2), (E, 3)], [(E, 3), (B, 1), (D, 2)]),
            [([0, 1], [(A, 1, [B]), (D, 2, []), (E, 3, [])])],
        )

    def test_equal_recipes_in_another_order_are_one(self):
        self.assertEqual(
            self.recipes([(A, 1), (D, 2)], [(D, 2), (A, 1)], [(B, 1), (D, 2)]),
            [([0, 1, 2], [(A, 1, [B]), (D, 2, [])])],
        )

    def test_kept_apart(self):
        common = {"inputs": [(A, 1), (D, 2)]}
        other = {"inputs": [(B, 1), (D, 2)]}
        for name, first, second in (
            ("quantidade da opção", [(A, 1), (D, 2)], [(B, 3), (D, 2)]),
            ("quantidade de outro", [(A, 1), (D, 2)], [(B, 1), (D, 9)]),
            ("só a quantidade", [(A, 1), (D, 2)], [(A, 5), (D, 2)]),
            ("duas posições", [(A, 1), (D, 2)], [(B, 1), (E, 2)]),
            ("ingrediente a mais", [(A, 1), (D, 2)], [(B, 1), (D, 2), (E, 1)]),
            ("ingrediente único", [(A, 1)], [(B, 1)]),
            ("aprimoramento da opção", [(A, 1, 2), (D, 2)], [(B, 1, 3), (D, 2)]),
            ("quantidade desconhecida", [(A, None), (D, 2)], [(B, 1), (D, 2)]),
            ("tipo", common, {**other, "kind": "ALCHEMY"}),
            ("oficina", {**common, "station": "X"}, {**other, "station": "Y"}),
            ("subproduto", common, {**other, "byproduct_of": 7}),
            ("principal", {**common, "byproduct_of": 8},
             {**other, "byproduct_of": 7}),
        ):
            with self.subTest(name):
                self.setUp()
                result = self.recipes(first, second)
                self.assertEqual([ids for ids, _ in result], [[0], [1]])
                self.assertFalse(any(options for _, i in result for *_, options in i))

    def test_variation_in_more_than_one_position_is_not_joined(self):
        # A receita 0 varia no primeiro ingrediente com a 1 e no segundo com a 2.
        result = self.recipes([(A, 1), (D, 2)], [(B, 1), (D, 2)], [(A, 1), (E, 2)])
        self.assertEqual([ids for ids, _ in result], [[0], [1], [2]])

    def test_unrelated_recipe_does_not_prevent_the_group(self):
        self.assertEqual(
            self.recipes([(A, 1), (D, 2)], [(C, 9), (E, 9)], [(B, 1), (D, 2)]),
            [([0, 2], [(A, 1, [B]), (D, 2, [])]), ([1], [(C, 9, []), (E, 9, [])])],
        )

    def test_item_repeated_with_another_quantity_gets_no_options(self):
        self.assertEqual(
            self.recipes([(A, 1), (A, 5)], [(B, 1), (A, 5)]),
            [([0, 1], [(A, 1, [B]), (A, 5, [])])],
        )

    def test_byproduct_of_the_same_item(self):
        self.assertEqual(
            self.recipes([(A, 1), (D, 2)], [(B, 1), (D, 2)], byproduct_of=7),
            [([0, 1], [(A, 1, [B]), (D, 2, [])])],
        )

    def test_unknown_quantities_are_joined_too(self):
        self.assertEqual(
            self.recipes([(A, None), (D, None)], [(B, None), (D, None)]),
            [([0, 1], [(A, None, [B]), (D, None, [])])],
        )

    def test_levels_of_the_same_item_are_different_recipes(self):
        self.assertEqual(len(self.recipes([(A, 1, 1)], [(A, 1, 2)], [(A, 1, 2)])), 2)
