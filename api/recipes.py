"""Receitas de um item. Só o primeiro nível: o app navega de ingrediente em ingrediente."""

import asyncio
from collections import Counter, defaultdict
from collections.abc import AsyncIterator, Hashable
from contextlib import asynccontextmanager
from typing import NamedTuple

import httpx
from pydantic import BaseModel

from catalog import Catalog, Entry
from errors import ItemNotFound, UpstreamInvalidResponse, UpstreamTimeout
from wiki import WIKI_URL, ItemRecord, RecipeRecord, Wiki, item_id_from_urn, read_all

# Folga para o app, que espera 25 s. O que já foi lido fica em cache para a próxima tentativa.
DEADLINE_SECONDS = 20.0


class ItemRef(BaseModel):
    # Nulo quando a fonte aponta para algo que não é um item, como um grupo.
    id: int | None
    name: str | None
    nameEn: str | None
    iconUrl: str | None


class Ingredient(ItemRef):
    quantity: int
    # Itens que servem no lugar deste, na mesma quantidade.
    alternatives: list[ItemRef]


class Recipe(BaseModel):
    # Receitas iguais, ou que só trocam um ingrediente, viram uma, com todos os IDs.
    ids: list[str]
    type: str
    station: str | None
    ingredients: list[Ingredient]
    # Preenchido quando o item sai como subproduto da receita de outro.
    byproductOf: ItemRef | None


class Recipes:
    def __init__(self, catalog: Catalog, wiki: Wiki) -> None:
        self._catalog = catalog
        self._wiki = wiki

    async def get(self, client: httpx.AsyncClient, item_id: int) -> list[Recipe]:
        self._catalog.start_loading()
        async with deadline():
            item = await self._item(client, item_id)
            records = await self._recipes(client, item.recipe_ids)
            if any(item_id_from_urn(record.data.output) != item_id for record in records):
                raise UpstreamInvalidResponse
        entries = await self._catalog.known(client) if records else {}
        return [_to_recipe(method, entries) for method in _methods(records)]

    async def byproducts(self, client: httpx.AsyncClient, item_id: int) -> list[ItemRef]:
        """Itens que podem sair ao fabricar este. A fonte não informa chance nem quantidade."""
        self._catalog.start_loading()
        async with deadline():
            item = await self._item(client, item_id)
            records = await self._recipes(client, item.byproduct_recipe_ids)
            if any(item_id_from_urn(r.data.byproductOf or "") != item_id for r in records):
                raise UpstreamInvalidResponse
        entries = await self._catalog.known(client) if records else {}
        items: dict[str, ItemRef] = {}
        for record in records:
            output = _to_ref(record, "output", record.data.output, entries)
            if not output.iconUrl and record.image:
                output.iconUrl = f"{WIKI_URL}{record.image}"
            items.setdefault(record.data.output, output)
        return list(items.values())

    async def _item(self, client: httpx.AsyncClient, item_id: int) -> ItemRecord:
        item = await self._wiki.item(client, item_id)
        if not item:
            raise ItemNotFound
        return item

    async def _recipes(
        self, client: httpx.AsyncClient, recipe_ids: list[str]
    ) -> list[RecipeRecord]:
        reads = await read_all(self._wiki.recipe(client, recipe_id) for recipe_id in recipe_ids)
        records = [record for record in reads if record]
        # Uma receita listada e ausente não pode sumir em silêncio.
        if len(records) != len(recipe_ids):
            raise UpstreamInvalidResponse
        return records


@asynccontextmanager
async def deadline() -> AsyncIterator[None]:
    try:
        async with asyncio.timeout(DEADLINE_SECONDS):
            yield
    except TimeoutError as exc:
        raise UpstreamTimeout from exc


def _to_ref(record: RecipeRecord, role: str, urn: str, entries: dict[int, Entry]) -> ItemRef:
    item_id = item_id_from_urn(urn)
    known = entries.get(item_id) if item_id else None
    name_en = record.related_name(role, urn) or (known.item.nameEn if known else None)
    return ItemRef(
        id=item_id,
        name=known.item.name if known else name_en,
        nameEn=name_en,
        iconUrl=known.item.iconUrl if known else None,
    )


class _Method(NamedTuple):
    records: list[RecipeRecord]
    # O ingrediente que muda e uma receita para cada opção dele, contando a primeira.
    options: dict[tuple[str, int], RecipeRecord]


def _to_recipe(method: _Method, entries: dict[int, Entry]) -> Recipe:
    record = method.records[0]
    varying, *others = method.options or [None]
    alternatives = [
        _to_ref(method.options[option], "ingredient", option[0], entries)
        for option in others
        if option
    ]
    principal = record.data.byproductOf
    return Recipe(
        ids=[same.id for same in method.records],
        type=record.data.type,
        station=record.data.station,
        ingredients=[
            Ingredient(
                **_to_ref(record, "ingredient", entry.item, entries).model_dump(),
                quantity=entry.count,
                alternatives=alternatives if (entry.item, entry.count) == varying else [],
            )
            for entry in record.data.inputs
        ],
        byproductOf=_to_ref(record, "byproductOf", principal, entries) if principal else None,
    )


def _signature(record: RecipeRecord, inputs: list[tuple[str, int]]) -> Hashable:
    data = record.data
    return (data.type, data.station, data.byproductOf, tuple(inputs))


def _methods(records: list[RecipeRecord]) -> list[_Method]:
    """Junta receitas iguais e as que trocam um só ingrediente, sem depender da ordem deles."""
    equal: dict[Hashable, list[RecipeRecord]] = defaultdict(list)
    for record in records:
        equal[_signature(record, _inputs(record))].append(record)
    recipes = list(equal.values())

    # Tirado um ingrediente, sobra o que a receita teria em comum com as outras opções.
    varying: dict[Hashable, dict[int, tuple[str, int]]] = defaultdict(dict)
    for index, [record, *_] in enumerate(recipes):
        inputs = _inputs(record)
        for position, option in enumerate(inputs):
            rest = inputs[:position] + inputs[position + 1 :]
            if rest:
                varying[option[1], _signature(record, rest)][index] = option

    groups = [group for group in varying.values() if len(group) > 1]
    # Quem varia em mais de uma posição não entra: o cartão sugeriria combinações inexistentes.
    positions = Counter(index for group in groups for index in group)
    joined = {
        index: group for group in groups if all(positions[i] == 1 for i in group) for index in group
    }

    methods = []
    for index, same in enumerate(recipes):
        group = joined.get(index)
        if not group:
            methods.append(_Method(same, {}))
        elif index == min(group):
            members = [record for i in group for record in recipes[i]]
            methods.append(_Method(members, {option: recipes[i][0] for i, option in group.items()}))
    return methods


def _inputs(record: RecipeRecord) -> list[tuple[str, int]]:
    return sorted((entry.item, entry.count) for entry in record.data.inputs)
