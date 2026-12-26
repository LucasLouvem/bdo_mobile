"""DEV-012. Receitas que só diferem em um ingrediente viram uma, com as opções dele."""

from test_item_data import OfflineCase

A, B, C, D, E = 101, 102, 103, 104, 105
GROUP = "urn::item-group:3"


class RecipeOptionTests(OfflineCase):
    ITEM = 9601

    def recipes(self, *inputs, item=ITEM, **common):
        """Cada entrada é uma lista de (item, quantidade), ou um dict com `inputs` e outros campos."""
        ids = [f"{item}-{n}" for n in range(len(inputs))]
        self.sources.add_item(item, "Meal", ids)
        for recipe_id, recipe in zip(ids, inputs, strict=True):
            fields = recipe if isinstance(recipe, dict) else {"inputs": recipe}
            pairs = [
                (ref if isinstance(ref, str) else f"urn::item:{ref}", count)
                for ref, count in fields["inputs"]
            ]
            extra = {key: value for key, value in fields.items() if key != "inputs"}
            self.sources.add_recipe(recipe_id, pairs, **{"kind": "COOK", **common, **extra})
        return [
            (
                [int(recipe_id.split("-")[1]) for recipe_id in recipe["ids"]],
                [
                    (i["id"], i["quantity"], [option["id"] for option in i["alternatives"]])
                    for i in recipe["ingredients"]
                ],
            )
            for recipe in self.get(f"/items/{item}/recipes")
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

    def test_grilled_bird_meat_keeps_english_name_without_translation(self):
        names = {"urn::item:9022": "Cottonseed Oil"}
        self.sources.velia = {9016: {"locale_name": {"pt": "Óleo para Fritura", "us": "Deep Frying Oil"}}}
        self.recipes(
            [(7921, 2), (9016, 6), (9017, 2), (9001, 1)],
            [(7921, 2), (9022, 6), (9017, 2), (9001, 1)],
            item=9492, names=names,
        )
        [recipe] = self.get("/items/9492/recipes")
        oil = recipe["ingredients"][1]
        self.assertEqual((oil["name"], oil["quantity"]), ("Óleo para Fritura", 6))
        self.assertEqual([option["name"] for option in oil["alternatives"]], ["Cottonseed Oil"])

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
            ("tipo", common, {**other, "kind": "ALCHEMY"}),
            ("oficina", {**common, "station": "X"}, {**other, "station": "Y"}),
            ("subproduto", common, {**other, "byproductOf": "urn::item:7"}),
            ("principal", {**common, "byproductOf": "urn::item:8"},
             {**other, "byproductOf": "urn::item:7"}),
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
            self.recipes([(A, 1), (D, 2)], [(B, 1), (D, 2)], byproductOf="urn::item:7"),
            [([0, 1], [(A, 1, [B]), (D, 2, [])])],
        )

    def test_option_that_is_not_an_item(self):
        self.recipes([(A, 1), (D, 2)], [(GROUP, 1), (D, 2)], names={GROUP: "Any Cheese"})
        [recipe] = self.get(f"/items/{self.ITEM}/recipes")
        self.assertEqual(
            recipe["ingredients"][0]["alternatives"],
            [{"id": None, "name": "Any Cheese", "nameEn": "Any Cheese", "iconUrl": None}],
        )
