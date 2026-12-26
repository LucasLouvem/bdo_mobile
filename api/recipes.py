"""Receitas de um item e o que se faz com ele. Só o primeiro nível: o app navega de item em item."""

import asyncio
from collections import Counter, defaultdict
from collections.abc import Hashable
from typing import NamedTuple

from pydantic import BaseModel

from catalog import Catalog, Entry
from errors import ItemNotFound
from game import Game, GameInput, GameName, GameRecipe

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
    # Itens que servem no lugar deste, na mesma quantidade.
    alternatives: list[ItemRef]


class Recipe(BaseModel):
    # Receitas iguais, ou que só trocam um ingrediente, viram uma, com todos os IDs.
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
        return [_to_recipe(method, refs) for method in _methods(found.recipes)]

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


class _Method(NamedTuple):
    records: list[GameRecipe]
    # As opções do ingrediente que muda, contando a da primeira receita.
    options: list[GameInput]


def _to_recipe(method: _Method, refs: _Refs) -> Recipe:
    record = method.records[0]
    varying, *others = method.options or [None]
    return Recipe(
        ids=[str(same.id) for same in method.records],
        type=record.type,
        station=record.station,
        ingredients=[
            Ingredient(
                **refs.get(entry.id).model_dump(),
                quantity=entry.count,
                level=entry.level,
                alternatives=[refs.get(o.id) for o in others if o] if entry == varying else [],
            )
            for entry in record.inputs
        ],
        byproductOf=refs.get(record.byproduct_of) if record.byproduct_of else None,
    )


type _Input = tuple[int, int, int]


def _signature(record: GameRecipe, inputs: list[_Input]) -> Hashable:
    return (record.type, record.station, record.byproduct_of, tuple(inputs))


def _inputs(record: GameRecipe) -> list[_Input]:
    # Zero no lugar do que falta, que o jogo nunca usa, para poder ordenar.
    return sorted((entry.id, entry.count or 0, entry.level or 0) for entry in record.inputs)


def _methods(records: list[GameRecipe]) -> list[_Method]:
    """Junta receitas iguais e as que trocam um só ingrediente, sem depender da ordem deles."""
    equal: dict[Hashable, list[GameRecipe]] = defaultdict(list)
    for record in records:
        equal[_signature(record, _inputs(record))].append(record)
    recipes = list(equal.values())

    # Tirado um ingrediente, sobra o que a receita teria em comum com as outras opções.
    varying: dict[Hashable, dict[int, _Input]] = defaultdict(dict)
    for index, [record, *_] in enumerate(recipes):
        inputs = _inputs(record)
        for position, option in enumerate(inputs):
            rest = inputs[:position] + inputs[position + 1 :]
            if rest:
                # As opções têm a mesma quantidade e o mesmo aprimoramento.
                varying[option[1:], _signature(record, rest)][index] = option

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
            methods.append(_Method(same, []))
        elif index == min(group):
            members = [record for i in group for record in recipes[i]]
            options = [
                GameInput(id=item_id, count=count or None, level=level or None)
                for item_id, count, level in group.values()
            ]
            methods.append(_Method(members, options))
    return methods
