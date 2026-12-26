"""DEV-009. Subprodutos nos dois sentidos e descrição de consumíveis, sem rede."""

import unittest

from offline import Sources, start_app

SEAL, AGILE, SAP, REAGENT = 694, 695, 5004, 4916


class ConsumableCase(unittest.TestCase):
    def setUp(self):
        self.sources = Sources()
        self.client = start_app(self, self.sources)
        self.sources.arsha = {
            SEAL: ("Elixir da Foca", "Elixir of Seal"),
            AGILE: ("Elixir da Foca Ágil", "Agile Seal Elixir"),
            SAP: ("Seiva de Bétula", "Birch Sap"),
        }

    def get(self, path, status=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status, response.text[:300])
        return response.json()


class ByproductTests(ConsumableCase):
    def setUp(self):
        super().setUp()
        sap = [(f"urn::item:{SAP}", 1)]
        self.sources.add_item(SEAL, "Elixir of Seal", ["694-0"], ["695-0"])
        self.sources.add_item(AGILE, "Agile Seal Elixir", ["695-0", "695-1"])
        self.sources.add_recipe("694-0", sap, kind="ALCHEMY")
        self.sources.add_recipe("695-0", sap, kind="ALCHEMY", byproductOf=f"urn::item:{SEAL}")
        self.sources.add_recipe("695-1", [(f"urn::item:{SEAL}", 3)], kind="SIMPLE_ALCHEMY")

    def test_byproduct_recipe_names_its_principal(self):
        byproduct, common = self.get(f"/items/{AGILE}/recipes")
        self.assertEqual(
            (byproduct["byproductOf"]["id"], byproduct["byproductOf"]["name"]),
            (SEAL, "Elixir da Foca"),
        )
        self.assertEqual([i["id"] for i in byproduct["ingredients"]], [SAP])
        self.assertEqual((common["ids"], common["byproductOf"]), (["695-1"], None))

    def test_principal_lists_byproduct_and_keeps_its_recipe(self):
        self.assertTrue(self.get(f"/items/{SEAL}")["hasByproducts"])
        [item] = self.get(f"/items/{SEAL}/byproducts")
        self.assertEqual(set(item), {"id", "name", "nameEn", "iconUrl"})
        self.assertEqual((item["id"], item["name"]), (AGILE, "Elixir da Foca Ágil"))
        self.assertEqual([r["ids"] for r in self.get(f"/items/{SEAL}/recipes")], [["694-0"]])

    def test_item_without_byproduct(self):
        self.assertFalse(self.get(f"/items/{AGILE}")["hasByproducts"])
        self.assertEqual(self.get(f"/items/{AGILE}/byproducts"), [])

    def test_output_comes_from_the_recipe_and_repeats_are_merged(self):
        # O ID da receita não diz qual é o subproduto.
        self.sources.add_item(SEAL, "Elixir of Seal", ["694-0"], ["695-0", "777-0", "778-0"])
        for recipe, output in (("777-0", AGILE), ("778-0", 779)):
            self.sources.add_recipe(
                recipe, [], byproductOf=f"urn::item:{SEAL}", output=f"urn::item:{output}",
                names={"urn::item:779": "Rare Elixir"},
            )
        self.assertEqual(
            [(i["id"], i["name"]) for i in self.get(f"/items/{SEAL}/byproducts")],
            [(AGILE, "Elixir da Foca Ágil"), (779, "Rare Elixir")],
        )

    def test_reference_that_is_not_an_item(self):
        group = "urn::item-group:3"
        self.sources.add_recipe("695-0", [], byproductOf=group, names={group: "Any Elixir"})
        principal = self.get(f"/items/{AGILE}/recipes")[0]["byproductOf"]
        self.assertEqual((principal["id"], principal["name"]), (None, "Any Elixir"))

    def test_mismatched_byproduct_is_refused(self):
        self.sources.recipes["695-0"]["data"]["byproductOf"] = "urn::item:1"
        error = self.get(f"/items/{SEAL}/byproducts", 502)
        self.assertEqual(error["type"], "UPSTREAM_INVALID_RESPONSE")

    def test_failure_is_isolated(self):
        self.get(f"/items/{SEAL}/recipes")
        self.sources.recipes["695-0"] = None
        self.get(f"/items/{SEAL}/byproducts", 502)
        self.get(f"/items/{SEAL}/recipes")
        self.get(f"/items/{SEAL}")

    def test_unknown_item(self):
        self.assertEqual(
            self.get("/items/999/byproducts", 404)["type"], "ITEM_NOT_FOUND"
        )


def effects(*stats, **times):
    return {**times, "hidden": {"title": ""}, "stats": {"title": "Stats", "stats": list(stats)}}


def stat(stat_id, value, unit=None, op="+"):
    return {"statId": stat_id, "stat": "Source English", "value": value, "op": op, "unit": unit}


class EffectTests(ConsumableCase):
    def describe(self, **data):
        self.sources.add_item(SEAL, "Elixir of Seal", **data)
        self.client = start_app(self, self.sources)
        description = self.get(f"/items/{SEAL}")["description"]
        self.assertNotIn("Source English", description or "")
        return description

    def test_fish_soup(self):
        self.assertEqual(
            self.describe(effects=effects(
                stat("healthExp", 75), stat("critLevel", 1),
                durationMs=3_600_000, cooldownMs=1_800_000,
            )),
            "Efeitos: EXP de Saúde +75; Acerto Crítico +1. "
            "Duração de 60 min. Recarga de 30 min.",
        )

    def test_units_and_operation(self):
        self.assertEqual(
            self.describe(effects=effects(
                stat("allResistance", 7.5, "%"), stat("weightLimit", 100, "LT"),
                stat("damageReduction", 5, op="-"), durationMs=90_000, cooldownMs=1000,
            )),
            "Efeitos: Todas as Resistências +7,5%; Peso Máximo +100 LT; Redução de Dano -5. "
            "Duração de 1 min 30 s. Recarga de 1 s.",
        )

    def test_unnamed_effects_are_announced_without_english(self):
        others = [stat("underwaterBreathing", 10, "sec"), stat(None, 7), stat("maxHp", 1, "mystery")]
        self.assertEqual(
            self.describe(effects=effects(*others, durationMs=600_000)),
            "Tem efeitos ainda sem nome confirmado em português. Duração de 10 min.",
        )
        self.assertEqual(
            self.describe(effects=effects(stat("maxHp", 100), *others)),
            "Efeitos: HP Máximo +100. Há outros efeitos ainda sem nome confirmado em português.",
        )

    def test_without_enough_data(self):
        for data in ({}, {"effects": None}, {"effects": effects(cooldownMs=1000)},
                     {"effects": {"stats": "inesperado"}}):
            with self.subTest(data=data):
                self.assertIsNone(self.describe(**data))
