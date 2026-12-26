"""Efeitos de consumíveis em português, montados com os campos estruturados da fonte."""

from wiki import Effects, EffectStat

# Só efeitos cujo termo aparece em nomes de itens do próprio jogo em português.
# Os pendentes, com os códigos, estão listados no README.
_LABELS = {
    "accuracy": "Precisão Total",
    "allMastery": "Maestria de Vida",
    "allResistance": "Todas as Resistências",
    "attackSpeedLevel": "Velocidade de Ataque",
    "castingSpeedLevel": "Velocidade de Conjuração",
    "combatExp": "EXP de Combate",
    "critDamage": "Dano do Ataque Crítico",
    "critLevel": "Acerto Crítico",
    "damageReduction": "Redução de Dano",
    "demihumanAp": "Poder de Ataque contra Humanoides",
    "evasion": "Evasão",
    "gatheringSpeed": "Velocidade de Coleta",
    "healthExp": "EXP de Saúde",
    "hiddenAp": "Ataque Total",
    "hpRecovery": "Recuperação de HP",
    "humanAp": "Poder de Ataque contra Humanos",
    "lifeExp": "EXP de Vida",
    "maxHp": "HP Máximo",
    "maxResource": "MP/WP/SP Máximo",
    "maxStamina": "Estamina Máxima",
    "monsterAp": "Poder de Ataque contra Monstros",
    "monsterDamageReductionRate": "Redução de Dano de Monstros",
    "mountExp": "EXP de Montaria",
    "movementSpeedLevel": "Velocidade de Movimento",
    "skillExp": "EXP de Habilidade",
    "weightLimit": "Peso Máximo",
}
_UNITS = {None: "", "%": "%", "LT": " LT", "sec": " s"}


def describe_effects(effects: Effects | None) -> list[str]:
    if not effects or not effects.stats or not effects.stats.stats:
        return []
    stats = effects.stats.stats
    known = [text for stat in stats if (text := _describe_stat(stat))]
    sentences = []
    if known:
        sentences.append(f"Efeitos: {'; '.join(known)}.")
    if len(known) < len(stats):
        prefix = "Há outros efeitos" if known else "Tem efeitos"
        sentences.append(f"{prefix} ainda sem nome confirmado em português.")
    if duration := _time(effects.durationMs):
        sentences.append(f"Duração de {duration}.")
    if cooldown := _time(effects.cooldownMs):
        sentences.append(f"Recarga de {cooldown}.")
    return sentences


def _describe_stat(stat: EffectStat) -> str | None:
    label = _LABELS.get(stat.statId or "")
    if not label or stat.value is None or stat.op not in ("+", "-") or stat.unit not in _UNITS:
        return None
    value = f"{stat.value:g}".replace(".", ",")
    return f"{label} {stat.op}{value}{_UNITS[stat.unit]}"


def _time(milliseconds: int | None) -> str | None:
    minutes, seconds = divmod((milliseconds or 0) // 1000, 60)
    parts = [f"{minutes} min"] if minutes else []
    if seconds:
        parts.append(f"{seconds} s")
    return " ".join(parts) or None
