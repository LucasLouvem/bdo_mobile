"""Onde conseguir um item sem fabricar: coleta, nodes e NPCs."""

from typing import Literal

from pydantic import BaseModel

from errors import ItemNotFound
from game import Game, GameSources

PREVIEW_SIZE = 3
PAGE_SIZE = 50

type Method = Literal["gathering", "nodes", "vendors"]
METHODS: tuple[Method, ...] = ("gathering", "nodes", "vendors")


class SourceGroup(BaseModel):
    method: Method
    total: int
    # Os primeiros. Na coleta, é o que se coleta: planta, minério, animal ou objeto.
    places: list[str]


class SourcePlaces(BaseModel):
    total: int
    places: list[str]
    nextOffset: int | None


class Sources:
    def __init__(self, game: Game) -> None:
        self._game = game

    async def get(self, item_id: int) -> list[SourceGroup]:
        sources = await self._sources(item_id)
        groups = [(method, getattr(sources, method)) for method in METHODS]
        return [
            SourceGroup(method=method, total=len(places), places=places[:PREVIEW_SIZE])
            for method, places in groups
            if places
        ]

    async def places(self, item_id: int, method: Method, offset: int) -> SourcePlaces:
        places = getattr(await self._sources(item_id), method)
        end = offset + PAGE_SIZE
        return SourcePlaces(
            total=len(places),
            places=places[offset:end],
            nextOffset=end if end < len(places) else None,
        )

    async def _sources(self, item_id: int) -> GameSources:
        sources = await self._game.sources(item_id)
        if not sources:
            raise ItemNotFound
        return sources
