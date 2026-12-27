"""Receitas de um item e o que se faz com ele. Só o primeiro nível: o app navega de item em item."""

import asyncio
from collections import defaultdict
from collections.abc import Hashable

from pydantic import BaseModel

from catalog import Catalog, Entry
from errors import ItemNotFound
from game import Game, GameName, GameRecipe

USES_PAGE_SIZE = 30


class ItemRef(BaseModel):
    id: int
    # Nulo quando o próprio jogo não nomeia o item.
    name: str | None
    # Só o mercado tem o nome em inglês.
    nameEn: str | None
    iconUrl: str | None


class Ingredient(ItemRef):
    # Nulo quando o jogo não informa a quantidade.
    quantity: int | None
    # Aprimoramento que o ingrediente precisa ter.
    level: int | None = None


class Recipe(BaseModel):
    # Receitas iguais viram uma, com todos os IDs.
    # Um ID só distingue as receitas entre si: muda quando os dados do jogo são reimportados.
    ids: list[str]
    type: str
    station: str | None
    ingredients: list[Ingredient]
    # Preenchido quando o item sai como subproduto da receita de outro.
    byproductOf: ItemRef | None


class Method(BaseModel):
    type: str
    station: str | None


class Use(ItemRef):
    """Um item que se faz com o da consulta."""

    methods: list[Method]
    # Quanto vai do item da consulta. Nulo quando o jogo não informa ou quando muda entre as receitas.
    quantity: int | None
    # Aprimoramento que o item da consulta precisa ter, com a mesma regra.
    level: int | None


class Uses(BaseModel):
    total: int
    items: list[Use]
    nextOffset: int | None


class Recipes:
    def __init__(self, catalog: Catalog, game: Game) -> None:
        self._catalog = catalog
        self._game = game

    async def get(self, item_id: int) -> list[Recipe]:
        found, entries = await asyncio.gather(self._game.recipes(item_id), self._catalog.known())
        if not found:
            raise ItemNotFound
        refs = _Refs(found.names, entries)
        return [_to_recipe(equal, refs) for equal in _group_equal(found.recipes)]

    async def byproducts(self, item_id: int) -> list[ItemRef]:
        """Itens que podem sair ao fabricar este. O jogo não informa chance nem quantidade."""
        found, entries = await asyncio.gather(
            self._game.byproducts(item_id), self._catalog.known()
        )
        if not found:
            raise ItemNotFound
        refs = _Refs(found.names, entries)
        return [refs.get(i) for i in dict.fromkeys(recipe.output_id for recipe in found.recipes)]

    async def uses(self, item_id: int, offset: int) -> Uses:
        found, entries = await asyncio.gather(
            self._game.uses(item_id, offset, USES_PAGE_SIZE), self._catalog.known()
        )
        if not found:
            raise ItemNotFound
        refs = _Refs(found.names, entries)
        end = offset + USES_PAGE_SIZE
        return Uses(
            total=found.total,
            items=[
                Use(
                    **refs.get(use.output_id).model_dump(),
                    methods=[Method(**method._asdict()) for method in use.methods],
                    quantity=use.count,
                    level=use.level,
                )
                for use in found.uses
            ],
            nextOffset=end if end < found.total else None,
        )


class _Refs:
    """Os itens citados, com o que o mercado acrescenta."""

    def __init__(self, names: dict[int, GameName], entries: dict[int, Entry]) -> None:
        self._names = names
        self._entries = entries

    def get(self, item_id: int) -> ItemRef:
        game = self._names.get(item_id) or GameName(None, None)
        entry = self._entries.get(item_id)
        return ItemRef(
            id=item_id,
            name=entry.item.name if entry else game.name,
            nameEn=entry.name_en if entry else None,
            iconUrl=(entry and entry.item.iconUrl) or game.iconUrl,
        )


def _to_recipe(equal: list[GameRecipe], refs: _Refs) -> Recipe:
    record = equal[0]
    return Recipe(
        ids=[str(same.id) for same in equal],
        type=record.type,
        station=record.station,
        ingredients=[
            Ingredient(**refs.get(entry.id).model_dump(), quantity=entry.count, level=entry.level)
            for entry in record.inputs
        ],
        byproductOf=refs.get(record.byproduct_of) if record.byproduct_of else None,
    )


def _group_equal(records: list[GameRecipe]) -> list[list[GameRecipe]]:
    """Junta as receitas iguais, sem depender da ordem dos ingredientes."""
    groups: dict[Hashable, list[GameRecipe]] = defaultdict(list)
    for record in records:
        # Zero no lugar do que falta, que o jogo nunca usa, para poder ordenar.
        inputs = sorted((entry.id, entry.count or 0, entry.level or 0) for entry in record.inputs)
        groups[record.type, record.station, record.byproduct_of, tuple(inputs)].append(record)
    return list(groups.values())
