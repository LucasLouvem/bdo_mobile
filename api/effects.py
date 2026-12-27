"""Efeitos de consumíveis em português, montados com os campos estruturados do jogo."""

import re

from pydantic import BaseModel

from names import normalize

# Só efeitos cujo termo aparece em nomes de itens do próprio jogo em português.
# Ao lado, o que identifica cada um no texto do jogo, já sem acentos e em minúsculas.
_LABELS = {
    "accuracy": ("Precisão Total", r"precis"),
    "allMastery": ("Maestria de Vida", r"maestria"),
    "allResistance": ("Todas as Resistências", r"resist"),
    "attackSpeedLevel": ("Velocidade de Ataque", r"velocidade de ataque"),
    "castingSpeedLevel": ("Velocidade de Conjuração", r"conjura"),
    "combatExp": ("EXP de Combate", r"combate"),
    "critDamage": ("Dano do Ataque Crítico", r"critico"),
    "critLevel": ("Acerto Crítico", r"critico"),
    "damageReduction": ("Redução de Dano", r"reducao|\bpd\b"),
    "demihumanAp": ("Poder de Ataque contra Humanoides", r"humanoide"),
    "evasion": ("Evasão", r"evasao"),
    "gatheringSpeed": ("Velocidade de Coleta", r"coleta"),
    "healthExp": ("EXP de Saúde", r"saude"),
    "hiddenAp": ("Ataque Total", r"ataque|\bpa\b"),
    "hpRecovery": ("Recuperação de HP", r"\bhp\b|cura"),
    "humanAp": ("Poder de Ataque contra Humanos", r"humanos"),
    "lifeExp": ("EXP de Vida", r"vida"),
    "maxHp": ("HP Máximo", r"\bhp\b|vida"),
    "maxResource": ("MP/WP/SP Máximo", r"\bmp\b"),
    "maxStamina": ("Estamina Máxima", r"stamina|vigor"),
    "monsterAp": ("Poder de Ataque contra Monstros", r"mons?tro"),
    "monsterDamageReductionRate": ("Redução de Dano de Monstros", r"mons?tro"),
    "mountExp": ("EXP de Montaria", r"montaria"),
    "movementSpeedLevel": ("Velocidade de Movimento", r"movimento"),
    "skillExp": ("EXP de Habilidade", r"habilidade"),
    "weightLimit": ("Peso Máximo", r"peso"),
}
# Outros nomes do mesmo efeito no texto do jogo.
_ALIASES = {
    "hiddenAp": "pa total",
    "damageReduction": "reducao de todos os danos|pd total",
    "maxStamina": "stamina maxima",
}
_UNITS = {None: "", "%": "%", "LT": " LT", "sec": " s"}
_COOLDOWN = re.compile(r"recarga|espera|reuso")


class EffectStat(BaseModel):
    statId: str | None = None
    op: str | None = None
    value: float | None = None
    unit: str | None = None


class EffectStats(BaseModel):
    stats: list[EffectStat] = []


class Effects(BaseModel):
    durationMs: int | None = None
    cooldownMs: int | None = None
    stats: EffectStats | None = None

    @property
    def listed(self) -> list[EffectStat]:
        return self.stats.stats if self.stats else []


def describe_effects(effects: Effects | None) -> list[str]:
    """Frases para o item que o jogo não descreve."""
    if not effects or not effects.listed:
        return []
    known = [text for stat in effects.listed if (text := _describe_stat(stat))]
    sentences = []
    if known:
        sentences.append(f"Efeitos: {'; '.join(known)}.")
    if len(known) < len(effects.listed):
        prefix = "Há outros efeitos" if known else "Tem efeitos"
        sentences.append(f"{prefix} ainda sem nome confirmado em português.")
    return [*sentences, *(f"{text}." for text in _times(effects))]


def missing_effects(effects: Effects | None, text: str) -> list[str]:
    """Só o que o texto do jogo não diz."""
    if not effects or not effects.listed:
        return []
    lines = [normalize(line) for line in text.splitlines()]
    missing = [
        shown
        for stat in effects.listed
        if (shown := _describe_stat(stat)) and not _is_told(stat, lines)
    ]
    waits = [line for line in lines if _COOLDOWN.search(line)]
    others = [line for line in lines if not _COOLDOWN.search(line)]
    told = Effects(
        durationMs=None if _tells_time(effects.durationMs, others) else effects.durationMs,
        cooldownMs=None if _tells_time(effects.cooldownMs, waits) else effects.cooldownMs,
    )
    return missing + _times(told)


def _is_told(stat: EffectStat, lines: list[str]) -> bool:
    """Se uma linha cita o efeito com o mesmo valor, ou se já lhe dá outro: o texto prevalece."""
    label, pattern = _LABELS[stat.statId or ""]
    names = "|".join(filter(None, (normalize(label), _ALIASES.get(stat.statId or ""))))
    given = re.compile(rf"\b(?:{names})(?: em)? ?[+-] ?\d")
    value = _value(stat).replace(",", "[.,]")
    number = re.compile(rf"(?<![\d.,]){value}(?![.,]?\d)")
    return any(
        given.search(line) or (re.search(pattern, line) and number.search(line)) for line in lines
    )


def _tells_time(milliseconds: int | None, lines: list[str]) -> bool:
    seconds = (milliseconds or 0) // 1000
    forms = [
        rf"{seconds // size} ?{unit}"
        for size, unit in ((3600, "h"), (60, "min"), (1, "s"))
        if seconds and seconds % size == 0
    ]
    return any(re.search(rf"(?<!\d)(?:{'|'.join(forms)})", line) for line in lines if forms)


def _describe_stat(stat: EffectStat) -> str | None:
    label, _ = _LABELS.get(stat.statId or "", (None, None))
    if not label or stat.value is None or stat.op not in ("+", "-") or stat.unit not in _UNITS:
        return None
    return f"{label} {stat.op}{_value(stat)}{_UNITS[stat.unit]}"


def _value(stat: EffectStat) -> str:
    value = stat.value or 0
    return str(int(value)) if value == int(value) else str(value).replace(".", ",")


def _times(effects: Effects) -> list[str]:
    times = (("Duração de", effects.durationMs), ("Recarga de", effects.cooldownMs))
    return [f"{label} {text}" for label, value in times if (text := _time(value))]


def _time(milliseconds: int | None) -> str | None:
    minutes, seconds = divmod((milliseconds or 0) // 1000, 60)
    parts = [f"{minutes} min"] if minutes else []
    if seconds:
        parts.append(f"{seconds} s")
    return " ".join(parts) or None
