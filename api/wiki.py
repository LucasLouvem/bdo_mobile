"""Leitura do BDO Database por item, sob demanda."""

import asyncio
import re
from collections.abc import Coroutine, Iterable
from dataclasses import dataclass, field
from sys import intern
from typing import Any, Self

import httpx
from pydantic import (
    BaseModel,
    Field,
    PositiveInt,
    ValidationError,
    ValidatorFunctionWrapHandler,
    field_validator,
    model_validator,
)

from arsha import fetch
from cache import Cache
from errors import ApiError, UpstreamInvalidResponse, UpstreamNotFound
from store import Store

WIKI_URL = "https://bdodb.wiki"
TIMEOUT_SECONDS = 5.0
CACHE_SECONDS = 24 * 3600.0
CACHE_MAX_RECORDS = 1000
# Há item com 25 receitas, e cada uma exige uma leitura.
MAX_CONCURRENT_READS = 5

_IMAGE_PATTERN = r"^/assets/[\w/-]+(\.\w+)?$"
_ITEM_URN = re.compile(r"urn::item:([1-9]\d{0,9})", re.ASCII)


class Relation(BaseModel):
    role: str | None = None
    id: str | None = None
    key: str | None = None
    name: str | None = None


class Level(BaseModel):
    level: int
    ap: float | None = None
    apMin: float | None = None
    apMax: float | None = None
    dp: float | None = None
    accuracy: float | None = None
    evasion: float | None = None
    damageReduction: float | None = None
    maxHp: float | None = None


class Enhancement(BaseModel):
    levels: list[Level] = []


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


class ItemData(BaseModel):
    category: str | None = None
    classes: list[str] = []
    weight: float | None = None
    maxDurability: float | None = None
    maxEnhance: int | None = None
    gatheredFrom: list[str] = []
    effects: Effects | None = None

    @field_validator("effects", mode="wrap")
    @classmethod
    def _optional_effects(
        cls, value: Any, handler: ValidatorFunctionWrapHandler
    ) -> Effects | None:
        # Só completam a descrição: um formato novo não pode derrubar a ficha.
        try:
            return handler(value)
        except ValidationError:
            return None


_RECIPE_ROLES = ("madeBy", "byproductRecipes")


@dataclass(frozen=True)
class ItemSources:
    """Nomes em inglês e sem repetição, na ordem da fonte."""

    fishing: list[str] = field(default_factory=list)
    # Origem e seus lugares. Um animal costuma vir sem lugar.
    gathering: dict[str, list[str]] = field(default_factory=dict)
    # Zonas cujo loot tem o item, como "Lv. 75 Event Horizon".
    hunting: list[str] = field(default_factory=list)
    # IDs dos nodes que têm o item entre os próprios produtos.
    nodes: list[str] = field(default_factory=list)
    vendors: list[str] = field(default_factory=list)


class ItemRecord(BaseModel):
    id: str
    name: str
    slug: str = Field(pattern=r"^[a-z0-9-]+$")
    image: str | None = Field(default=None, pattern=_IMAGE_PATTERN)
    data: ItemData
    enhancement: Enhancement | None = None
    relations: list[Relation] = []
    # Calculado aqui, e só lido pronto do banco. A fonte não tem um campo com este nome.
    found_in: ItemSources | None = Field(default=None, alias="@sources")

    @model_validator(mode="after")
    def _compact(self) -> Self:
        # Um material comum lista centenas de usos e de pontos. O cache guarda só os nomes.
        if self.found_in is None:
            self.found_in = _to_sources(self.relations, self.data.gatheredFrom)
        self.data.gatheredFrom = []
        if self.enhancement:
            # A ficha só mostra os atributos sem aprimoramento.
            self.enhancement.levels = [e for e in self.enhancement.levels if e.level == 0]
        self.relations = [r for r in self.relations if r.role in _RECIPE_ROLES]
        return self

    @property
    def sources(self) -> ItemSources:
        return self.found_in or ItemSources()

    @property
    def recipe_ids(self) -> list[str]:
        return self._related("madeBy")

    @property
    def byproduct_recipe_ids(self) -> list[str]:
        return self._related("byproductRecipes")

    @property
    def image_url(self) -> str | None:
        return f"{WIKI_URL}{self.image}" if self.image else None

    def _related(self, role: str) -> list[str]:
        return list(dict.fromkeys(r.id for r in self.relations if r.role == role and r.id))


def _to_sources(relations: list[Relation], gathered_from: list[str]) -> ItemSources:
    def related(role: str) -> list[Relation]:
        return [relation for relation in relations if relation.role == role]

    def names(role: str) -> list[str]:
        # Os mesmos lugares voltam em muitos itens; intern guarda cada nome uma vez.
        return list(dict.fromkeys(intern(r.name) for r in related(role) if r.name))

    gathering: dict[str, dict[str, None]] = {}
    for name in names("gatheredAt"):
        origin, place = _split_point(name)
        places = gathering.setdefault(intern(origin), {})
        if place:
            places[intern(place)] = None
    for origin in gathered_from:
        gathering.setdefault(intern(origin), {})
    return ItemSources(
        fishing=names("fishedAt"),
        gathering={origin: list(places) for origin, places in gathering.items()},
        hunting=names("foundIn"),
        # gatherNodes também cita nodes que produzem outra coisa.
        nodes=list(dict.fromkeys(r.id for r in related("producedAt") if r.id)),
        vendors=names("vendors"),
    )


def _split_point(name: str) -> tuple[str, str | None]:
    """Separa "Origem (Lugar)". O lugar pode ter parênteses."""
    if name.endswith(")"):
        depth = 0
        for index in range(len(name) - 1, 0, -1):
            depth += (name[index] == ")") - (name[index] == "(")
            if depth == 0:
                origin, place = name[:index].strip(), name[index + 1 : -1].strip()
                return (origin, place) if origin and place else (name, None)
    return name, None


class NodeRecord(BaseModel):
    id: str
    relations: list[Relation] = []

    @field_validator("relations")
    @classmethod
    def _only_manager(cls, relations: list[Relation]) -> list[Relation]:
        return [relation for relation in relations if relation.role == "managerNode"]

    @property
    def place(self) -> str | None:
        """O node principal, que dá nome ao lugar. O próprio nome é só o tipo de produção."""
        return next((r.name for r in self.relations if r.name), None)


class RecipeInput(BaseModel):
    item: str
    count: PositiveInt


class RecipeData(BaseModel):
    type: str
    output: str
    station: str | None = None
    # Item principal, quando a saída desta receita é um subproduto dele.
    byproductOf: str | None = None
    inputs: list[RecipeInput]


class RecipeRecord(BaseModel):
    id: str
    data: RecipeData
    image: str | None = Field(default=None, pattern=_IMAGE_PATTERN)
    relations: list[Relation] = []

    @field_validator("relations")
    @classmethod
    def _only_named(cls, relations: list[Relation]) -> list[Relation]:
        return [r for r in relations if r.role in ("ingredient", "output", "byproductOf")]

    def related_name(self, role: str, urn: str) -> str | None:
        return next((r.name for r in self.relations if r.role == role and r.key == urn), None)


def item_id_from_urn(urn: str) -> int | None:
    match = _ITEM_URN.fullmatch(urn)
    return int(match[1]) if match else None


async def read_all[T](reads: Iterable[Coroutine[Any, Any, T]]) -> list[T]:
    """Leituras em paralelo. Na primeira falha, cancela as demais."""
    error: ApiError | None = None
    try:
        async with asyncio.TaskGroup() as group:
            tasks = [group.create_task(read) for read in reads]
    except* ApiError as failures:
        error = failures.exceptions[0]
    if error:
        raise error
    return [task.result() for task in tasks]


class Wiki:
    def __init__(self, store: Store) -> None:
        self._cache = Cache(store, "wiki", CACHE_SECONDS, CACHE_MAX_RECORDS)
        self._slots = asyncio.Semaphore(MAX_CONCURRENT_READS)

    async def item(self, client: httpx.AsyncClient, item_id: int) -> ItemRecord | None:
        return await self._read(client, "items", str(item_id), ItemRecord)

    async def recipe(self, client: httpx.AsyncClient, recipe_id: str) -> RecipeRecord | None:
        return await self._read(client, "recipes", recipe_id, RecipeRecord)

    async def node(self, client: httpx.AsyncClient, node_id: str) -> NodeRecord | None:
        return await self._read(client, "nodes", node_id, NodeRecord)

    async def _read[T: (ItemRecord, RecipeRecord, NodeRecord)](
        self, client: httpx.AsyncClient, kind: str, record_id: str, model: type[T]
    ) -> T | None:
        # O ID pode vir da fonte e entra na URL.
        if not re.fullmatch(r"[\w-]+", record_id, re.ASCII):
            raise UpstreamInvalidResponse
        path = f"{kind}/{record_id}"

        async def fetch_record() -> T | None:
            try:
                async with self._slots:
                    content = await fetch(
                        client,
                        f"{WIKI_URL}/api/catalogue/{path}",
                        {"locale": "en"},
                        TIMEOUT_SECONDS,
                    )
                record = model.model_validate_json(content)
            except UpstreamNotFound:
                return None
            except ValidationError as exc:
                raise UpstreamInvalidResponse from exc
            if record.id != record_id:
                raise UpstreamInvalidResponse
            return record

        return await self._cache.get(path, model, fetch_record)
