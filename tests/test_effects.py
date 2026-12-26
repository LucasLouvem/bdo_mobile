"""Efeitos na ficha: tudo quando o jogo não descreve o item, e só o que falta quando descreve."""

from test_item_data import OfflineCase

ITEM = 9418


def effects(*stats, **times):
    return {**times, "stats": {"stats": list(stats)}}


def stat(stat_id, value, unit=None, op="+"):
    return {"statId": stat_id, "value": value, "op": op, "unit": unit}


SOUP = effects(stat("healthExp", 75), stat("critLevel", 1), durationMs=3_600_000, cooldownMs=1_800_000)


class EffectTests(OfflineCase):
    def sheet(self, **fields):
        self.game.add(ITEM, "Sopa", **fields)
        item = self.get(f"/items/{ITEM}")
        return item["description"], item["effects"]

    def without_text(self, **fields):
        description, extra = self.sheet(**fields)
        self.assertEqual(extra, [], "a descrição já traz os efeitos")
        return description

    def missing(self, text, content):
        description, extra = self.sheet(description=text, effects=content)
        self.assertEqual(description, text)
        return extra

    def test_item_without_text(self):
        self.assertEqual(
            self.without_text(effects=SOUP),
            "Efeitos: EXP de Saúde +75; Acerto Crítico +1. Duração de 60 min. Recarga de 30 min.",
        )

    def test_units_and_operation(self):
        self.assertEqual(
            self.without_text(effects=effects(
                stat("allResistance", 7.5, "%"), stat("weightLimit", 100, "LT"),
                stat("damageReduction", 5, op="-"), durationMs=90_000, cooldownMs=1000,
            )),
            "Efeitos: Todas as Resistências +7,5%; Peso Máximo +100 LT; Redução de Dano -5. "
            "Duração de 1 min 30 s. Recarga de 1 s.",
        )

    def test_large_value_is_not_shortened(self):
        self.assertIn("+35420451.", self.without_text(effects=effects(stat("maxHp", 35420451))))

    def test_unnamed_effects_are_announced(self):
        others = [stat("underwaterBreathing", 10, "sec"), stat(None, 7), stat("maxHp", 1, "mystery")]
        self.assertEqual(
            self.without_text(effects=effects(*others, durationMs=600_000)),
            "Tem efeitos ainda sem nome confirmado em português. Duração de 10 min.",
        )
        self.assertEqual(
            self.without_text(effects=effects(stat("maxHp", 100), *others)),
            "Efeitos: HP Máximo +100. Há outros efeitos ainda sem nome confirmado em português.",
        )

    def test_without_enough_data(self):
        for content in (None, effects(cooldownMs=1000), {"stats": None}):
            with self.subTest(content=content):
                self.assertIsNone(self.without_text(effects=content))

    def test_text_keeps_only_what_it_does_not_say(self):
        text = "Sopa de peixe.\n\n- Efeito\n   Potencial de Acerto Crítico +1 Nv.\n\n- Duração: 60min\n- Recarga: 30min"
        self.assertEqual(self.missing(text, SOUP), ["EXP de Saúde +75"])

    def test_same_number_elsewhere_does_not_count(self):
        for text in ("Saúde em dia.\nTrigo x75", "EXP de Combate +75", "x175 de saúde", "Saúde 75,5"):
            with self.subTest(text=text):
                self.assertEqual(self.missing(text, effects(stat("healthExp", 75))), ["EXP de Saúde +75"])

    def test_other_ways_of_saying_the_same(self):
        for text, content in (
            ("PA Total +5", stat("hiddenAp", 5)), ("Stamina Máxima +150", stat("maxStamina", 150)), ("Peso Máximo + 100LT", stat("weightLimit", 100, "LT")),
            ("Taxa +2,5% de Resistência", stat("allResistance", 2.5, "%")),
            ("aumenta a EXP de Combate em 10%", stat("combatExp", 10, "%")),
        ):
            with self.subTest(text=text):
                self.assertEqual(self.missing(text, effects(content)), [])

    def test_text_prevails_over_another_value(self):
        content = effects(stat("hiddenAp", 2), stat("accuracy", 12), stat("evasion", 4))
        self.assertEqual(self.missing("PA Total +3\nAumento de Precisão Total em +6", content), ["Evasão +4"])

    def test_times(self):
        speed = stat("movementSpeedLevel", 1)
        for text, times, expected in (
            ("Movimento +1 por 2 horas.", {"durationMs": 7_200_000}, []),
            ("Movimento +1\n- Tempo de Espera: 30min", {"cooldownMs": 1_800_000}, []),
            # O mesmo tempo dito para a duração não vale para a recarga.
            ("Movimento +1\n- Duração: 10 min.", {"durationMs": 600_000, "cooldownMs": 600_000}, ["Recarga de 10 min"]),
            ("Movimento +1\n- Duração: 110 min", {"durationMs": 600_000}, ["Duração de 10 min"]),
        ):
            with self.subTest(text=text):
                self.assertEqual(self.missing(text, effects(speed, **times)), expected)
