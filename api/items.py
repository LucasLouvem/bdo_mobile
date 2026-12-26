"""Ficha de um item: características do jogo, sem depender do mercado."""

import asyncio
import logging

import httpx
from pydantic import BaseModel

from catalog import TUVALA_DAGGER_ICON_URL, TUVALA_DAGGER_ID, Catalog
from effects import describe_effects
from errors import ApiError, ItemNotFound
from wiki import WIKI_URL, ItemData, ItemRecord, Level, Wiki

logger = logging.getLogger("bdo_api")

VERSIONS_PAGE_SIZE = 10

# Só as categorias que correspondem sem dúvida às do jogo em português.
_CATEGORIES = {
    "MainWeapon": "Arma principal",
    "SubWeapon": "Arma secundária",
    "Armor": "Armadura",
    "Accessory": "Acessório",
}

# Nomes usados no próprio jogo, tirados dos itens "[Classe] ..." das fontes de nomes.
_CLASSES = {
    "Warrior": "Guerreiro",
    "Ranger": "Caçadora",
    "Sorceress": "Feiticeira",
    "Tamer": "Domadora",
    "Musa": "Musah",
    "Valkyrie": "Valquíria",
    "Wizard": "Mago",
    "Witch": "Bruxa",
    "Dark Knight": "Cavaleira das Trevas",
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
    description: str | None = None
    iconUrl: str | None = None
    stats: dict[str, str] = {}
    classes: list[str] = []
    sourceUrl: str | None = None
    versions: int = 1
    # Evita que o app consulte os subprodutos de quem não tem.
    hasByproducts: bool = False


# Ficha em texto próprio. O registro 694127, de mesmo nome, está quase vazio na fonte e
# não herda estes dados.
_TUVALA_DAGGER = ItemInfo(
    id=TUVALA_DAGGER_ID,
    name="Adaga Tuvala",
    nameEn="Tuvala Dagger",
    category="Arma secundária",
    description=(
        "Adaga de temporada para Caçadora, Mago e Bruxa, com um corvo gravado. "
        "Não aceita Pedras de Caphras."
    ),
    iconUrl=TUVALA_DAGGER_ICON_URL,
    stats={
        "PA": "4–6",
        "PD": "4",
        "Precisão": "1",
        "Evasão": "2",
        "Redução de dano": "2",
        "Peso": "5 LT",
        "Durabilidade": "100",
    },
    classes=["Caçadora", "Mago", "Bruxa"],
    sourceUrl=f"{WIKI_URL}/items/tuvala-dagger",
)


class ItemVersion(ItemInfo):
    tradable: bool


class ItemVersions(BaseModel):
    total: int
    versions: list[ItemVersion]


class ItemDetails:
    def __init__(self, catalog: Catalog, wiki: Wiki) -> None:
        self._catalog = catalog
        self._wiki = wiki

    async def get(self, client: httpx.AsyncClient, item_id: int) -> ItemInfo:
        if item_id == TUVALA_DAGGER_ID:
            entry = (await self._catalog.known(client)).get(item_id)
            versions = entry.item.versions if entry else 1
            return _TUVALA_DAGGER.model_copy(update={"versions": versions})

        record, known = await asyncio.gather(
            self._wiki.item(client, item_id), self._catalog.known(client), return_exceptions=True
        )
        if isinstance(known, BaseException):
            raise known
        if isinstance(record, BaseException) and not isinstance(record, ApiError):
            raise record
        entry = known.get(item_id)
        error = record if isinstance(record, ApiError) else None
        record = None if isinstance(record, ApiError) else record

        if not record and not entry:
            # Só falta a Velia, e ninguém mais conhece o item.
            try:
                entry = await self._catalog.find(client, item_id)
            except ApiError as exc:
                error = error or exc
            if not entry:
                raise error or ItemNotFound()
        info = ItemInfo(
            id=item_id,
            name=entry.item.name if entry else record.name,
            nameEn=record.name if record else entry.item.nameEn,
        )
        if entry:
            info.category = entry.category
            info.iconUrl = entry.item.iconUrl
            info.versions = entry.item.versions
        if record:
            info.category = _CATEGORIES.get(record.data.category or "") or info.category
            info.classes = [_CLASSES.get(name, name) for name in record.data.classes]
            info.description = _describe(record.data, info.category, info.classes)
            info.stats = _stats(record)
            info.hasByproducts = bool(record.byproduct_recipe_ids)
            info.sourceUrl = f"{WIKI_URL}/items/{record.slug}"
            info.iconUrl = record.image_url or info.iconUrl
        return info

    async def icons(self, client: httpx.AsyncClient, item_ids: list[int]) -> dict[int, str]:
        """Imagens do BDO Database. Só completam a tela: quem falha fica de fora."""

        async def icon(item_id: int) -> str | None:
            try:
                record = await self._wiki.item(client, item_id)
            except ApiError as exc:
                logger.warning("Imagem de %s indisponível: %s", item_id, exc)
                return None
            return record.image_url if record else None

        ids = list(dict.fromkeys(item_ids))
        found = await asyncio.gather(*map(icon, ids))
        return {item_id: url for item_id, url in zip(ids, found, strict=True) if url}

    async def versions(
        self, client: httpx.AsyncClient, item_id: int, offset: int
    ) -> ItemVersions:
        """Outros registros de mesmo nome. Cada um exige uma leitura, daí as páginas."""
        entry = await self._catalog.find(client, item_id)
        if not entry:
            raise ItemNotFound
        others = [other for other in entry.group if other != item_id]
        page = others[offset : offset + VERSIONS_PAGE_SIZE]
        entries = await self._catalog.known(client)
        infos = await asyncio.gather(*(self.get(client, other) for other in page))
        return ItemVersions(
            total=len(others),
            versions=[
                ItemVersion(**info.model_dump(), tradable=entries[info.id].tradable)
                for info in infos
            ],
        )


def _describe(data: ItemData, category: str | None, classes: list[str]) -> str | None:
    """Texto próprio, montado só com campos estruturados da fonte."""
    sentences = []
    if classes:
        *others, last = classes
        names = f"{', '.join(others)} e {last}" if others else last
        sentences.append(f"{category or 'Item'} para {names}.")
    sentences += describe_effects(data.effects)
    if data.maxEnhance:
        sentences.append("Aceita aprimoramento.")
    return " ".join(sentences) or None


def _stats(record: ItemRecord) -> dict[str, str]:
    """Atributos sem aprimoramento. Ausente não é zero: o que falta fica de fora."""
    levels = record.enhancement.levels if record.enhancement else []
    base = next((level for level in levels if level.level == 0), Level(level=0))
    attack = _number(base.ap)
    if base.apMin is not None and base.apMax is not None:
        low, high = _number(base.apMin), _number(base.apMax)
        attack = low if low == high else f"{low}–{high}"
    weight = _number(record.data.weight)
    stats = {
        "PA": attack if base.apMax or base.ap else None,
        "PD": _number(base.dp),
        "Precisão": _number(base.accuracy),
        "Evasão": _number(base.evasion),
        "Redução de dano": _number(base.damageReduction),
        "Vida máxima": _number(base.maxHp),
        "Peso": weight and f"{weight} LT",
        "Durabilidade": _number(record.data.maxDurability),
    }
    return {label: value for label, value in stats.items() if value}


def _number(value: float | None) -> str | None:
    if not value:
        return None
    return str(int(value)) if value == int(value) else str(value).replace(".", ",")
