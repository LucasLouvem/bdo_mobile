"""Ficha de um item: características do jogo, sem depender do mercado."""

import asyncio
from datetime import date

from pydantic import BaseModel

from catalog import Catalog, Entry
from effects import describe_effects, missing_effects
from errors import GameDataUnavailable, ItemNotFound
from game import BaseStats, Game, GameItem

VERSIONS_PAGE_SIZE = 10

# Nomes usados no próprio jogo, tirados dos itens "[Classe] ...".
_CLASSES = {
    "Warrior": "Guerreiro",
    "Ranger": "Caçadora",
    "Sorceress": "Feiticeira",
    "Tamer": "Domadora",
    "Musa": "Musah",
    "Valkyrie": "Valquíria",
    "Wizard": "Mago",
    "Witch": "Bruxa",
    "DarkKnight": "Cavaleira das Trevas",
    "Striker": "Lutador",
    "Mystic": "Mística",
    "Archer": "Arqueiro",
    "Guardian": "Guardiã",
    "Corsair": "Corsária",
    "Woosa": "Wu-Sa",
    "Maegu": "Me-Gu",
    "Dosa": "Do-Sa",
    "Scholar": "Erudita",
    "Seraph": "Serafim",
}


class ItemInfo(BaseModel):
    id: int
    name: str
    nameEn: str
    category: str | None = None
    # O texto do jogo ou, na falta dele, um montado com os efeitos e as classes.
    description: str | None = None
    # O que o texto do jogo não diz.
    effects: list[str] = []
    iconUrl: str | None = None
    # Grau do item no jogo, de 0 em diante. Define a cor do nome por lá.
    grade: int | None = None
    stats: dict[str, str] = {}
    classes: list[str] = []
    # De onde vieram os dados desta ficha, em texto para exibir.
    source: str
    versions: int = 1
    # Evita que o app consulte os subprodutos de quem não tem.
    hasByproducts: bool = False


class ItemVersion(ItemInfo):
    tradable: bool


class ItemVersions(BaseModel):
    total: int
    versions: list[ItemVersion]


class ItemDetails:
    def __init__(self, catalog: Catalog, game: Game) -> None:
        self._catalog = catalog
        self._game = game

    async def get(self, item_id: int) -> tuple[ItemInfo, bool]:
        """A ficha, e se ela está completa."""
        (records, error), known = await asyncio.gather(
            self._records([item_id]), self._catalog.known()
        )
        record, entry = records.get(item_id), known.get(item_id)
        if not record and not entry:
            # Falta saber se o mercado conhece o item.
            entry = await self._catalog.find(item_id)
            if not entry:
                raise error or ItemNotFound
        return _to_info(item_id, record, entry), self._catalog.complete and not error

    async def versions(self, item_id: int, offset: int) -> tuple[ItemVersions, bool]:
        """Outros registros de mesmo nome, em páginas, e se estão completos."""
        entry = await self._catalog.find(item_id)
        if not entry:
            # Um registro interno do jogo abre pelo link, mas não faz parte de grupo nenhum.
            if await self._game.items([item_id]):
                return ItemVersions(total=0, versions=[]), self._catalog.complete
            raise ItemNotFound
        others = [other for other in entry.group if other != item_id]
        page = others[offset : offset + VERSIONS_PAGE_SIZE]
        (records, error), entries = await asyncio.gather(self._records(page), self._catalog.known())
        versions = ItemVersions(
            total=len(others),
            versions=[
                ItemVersion(
                    **_to_info(other, records.get(other), entries.get(other)).model_dump(),
                    tradable=other in entries and entries[other].tradable,
                )
                for other in page
                if other in records or other in entries
            ],
        )
        return versions, self._catalog.complete and not error

    async def _records(
        self, item_ids: list[int]
    ) -> tuple[dict[int, GameItem], GameDataUnavailable | None]:
        """Os registros do jogo ou o motivo de não haver: o mercado ainda pode ter o item."""
        try:
            return await self._game.items(item_ids), None
        except GameDataUnavailable as exc:
            return {}, exc


def _to_info(item_id: int, record: GameItem | None, entry: Entry | None) -> ItemInfo:
    name = (entry and entry.item.name) or (record and record.name) or "Item sem nome"
    info = ItemInfo(
        id=item_id, name=name, nameEn=name, source="Arsha, com dados do Mercado Central da SA"
    )
    if entry:
        info.nameEn = entry.item.nameEn
        info.category = entry.category
        info.iconUrl = entry.item.iconUrl
        info.versions = entry.item.versions
    if record:
        info.category = info.category or record.category
        info.iconUrl = record.iconUrl or info.iconUrl
        info.grade = record.grade
        info.classes = [_CLASSES.get(name, name) for name in record.classes]
        info.stats = _stats(record)
        info.hasByproducts = record.has_byproducts
        info.source = _source(record.patch)
        if text := record.description or _without_question(record.use_text):
            info.description = text
            info.effects = missing_effects(record.effects, text)
        else:
            info.description = _describe(record, info.category, info.classes)
    return info


def _source(patch: date) -> str:
    return f"Dados do jogo na SA, patch de {patch:%d/%m/%Y}"


def _without_question(text: str | None) -> str | None:
    """O texto de uso termina perguntando se a pessoa quer usar o item."""
    lines = (text or "").splitlines()
    while lines and (not lines[-1].strip() or lines[-1].rstrip().endswith("?")):
        lines.pop()
    return "\n".join(lines) or None


def _describe(record: GameItem, category: str | None, classes: list[str]) -> str | None:
    """Texto próprio, montado só com campos estruturados do jogo."""
    sentences = []
    if classes:
        *others, last = classes
        names = f"{', '.join(others)} e {last}" if others else last
        sentences.append(f"{category or 'Item'} para {names}.")
    sentences += describe_effects(record.effects)
    return " ".join(sentences) or None


def _stats(record: GameItem) -> dict[str, str]:
    """Atributos sem aprimoramento. Ausente não é zero: o que falta fica de fora."""
    base = record.base_stats or BaseStats()
    attack = _number(base.ap)
    if base.apMin is not None and base.apMax is not None:
        low, high = _number(base.apMin), _number(base.apMax)
        attack = low if low == high else f"{low}–{high}"
    weight = _number(record.weight)
    stats = {
        "PA": attack if base.apMax or base.ap else None,
        "PD": _number(base.dp),
        "Precisão": _number(base.accuracy),
        "Evasão": _number(base.evasion),
        "Redução de dano": _number(base.damageReduction),
        "Vida máxima": _number(base.maxHp),
        "Peso": weight and f"{weight} LT",
        "Durabilidade": _number(record.max_durability),
        "Aprimoramento": f"até +{record.max_enhance}" if record.max_enhance else None,
    }
    return {label: value for label, value in stats.items() if value}


def _number(value: float | None) -> str | None:
    if not value:
        return None
    return str(int(value)) if value == int(value) else str(value).replace(".", ",")
