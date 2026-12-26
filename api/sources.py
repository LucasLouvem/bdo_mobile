"""Onde conseguir um item sem fabricar: pesca, coleta, caça, nodes e NPCs."""

import re
from typing import Literal

import httpx
from pydantic import BaseModel

from catalog import Catalog
from errors import InvalidSource, ItemNotFound
from recipes import deadline
from wiki import ItemSources, Wiki, read_all

PREVIEW_SIZE = 3
PAGE_SIZE = 50
# Cada node exige uma leitura na fonte.
NODES_PAGE_SIZE = 10

type Method = Literal["fishing", "gathering", "hunting", "nodes", "vendors"]

_ZONE = re.compile(r"(?:Lv\. (?P<level>\d+) )?(?P<name>.+?)(?: \[(?P<variant>.+)\])?")


class Origin(BaseModel):
    """O que se coleta: planta, minério, animal ou objeto."""

    name: str
    # Identifica a origem ao pedir os lugares dela.
    nameEn: str


class SourceGroup(BaseModel):
    method: Method
    # Só na coleta.
    origin: Origin | None = None
    total: int
    # Os primeiros. Vazio nos nodes, cujos lugares só vêm a pedido.
    places: list[str] = []


class SourcePlaces(BaseModel):
    total: int
    places: list[str]
    # Nodes desta página cujo lugar a fonte não informa.
    unnamed: int = 0
    nextOffset: int | None


class Sources:
    def __init__(self, catalog: Catalog, wiki: Wiki) -> None:
        self._catalog = catalog
        self._wiki = wiki

    async def get(self, client: httpx.AsyncClient, item_id: int) -> list[SourceGroup]:
        sources = await self._sources(client, item_id)
        names = await self._catalog.translations(client)

        def preview(places: list[str]) -> list[str]:
            return _translate(places[:PREVIEW_SIZE], names)

        groups = [
            SourceGroup(
                method="fishing", total=len(sources.fishing), places=preview(sources.fishing)
            ),
            *(
                SourceGroup(
                    method="gathering",
                    origin=Origin(name=names.get(origin.casefold(), origin), nameEn=origin),
                    total=len(places),
                    places=preview(places),
                )
                for origin, places in sources.gathering.items()
            ),
            SourceGroup(
                method="hunting",
                total=len(sources.hunting),
                places=_to_zones(sources.hunting[:PREVIEW_SIZE], names),
            ),
            SourceGroup(method="nodes", total=len(sources.nodes)),
            # Nome de NPC é próprio: não se traduz.
            SourceGroup(
                method="vendors",
                total=len(sources.vendors),
                places=sources.vendors[:PREVIEW_SIZE],
            ),
        ]
        return [group for group in groups if group.total or group.origin]

    async def places(
        self,
        client: httpx.AsyncClient,
        item_id: int,
        method: Method,
        origin: str | None,
        offset: int,
    ) -> SourcePlaces:
        sources = await self._sources(client, item_id)
        if method == "nodes":
            return await self._node_places(client, sources.nodes, offset)
        if method == "gathering":
            if origin not in sources.gathering:
                raise InvalidSource
            places = sources.gathering[origin]
        else:
            places = {
                "fishing": sources.fishing,
                "hunting": sources.hunting,
                "vendors": sources.vendors,
            }[method]
        page = places[offset : offset + PAGE_SIZE]
        if method != "vendors":
            names = await self._catalog.translations(client)
            page = _to_zones(page, names) if method == "hunting" else _translate(page, names)
        return SourcePlaces(
            total=len(places), places=page, nextOffset=_next(offset, PAGE_SIZE, len(places))
        )

    async def _node_places(
        self, client: httpx.AsyncClient, nodes: list[str], offset: int
    ) -> SourcePlaces:
        page = nodes[offset : offset + NODES_PAGE_SIZE]
        async with deadline():
            records = await read_all(self._wiki.node(client, node) for node in page)
        named = [record.place for record in records if record and record.place]
        names = await self._catalog.translations(client) if named else {}
        return SourcePlaces(
            total=len(nodes),
            # Um lugar pode ter mais de um ponto de produção.
            places=_translate(list(dict.fromkeys(named)), names),
            unnamed=len(page) - len(named),
            nextOffset=_next(offset, NODES_PAGE_SIZE, len(nodes)),
        )

    async def _sources(self, client: httpx.AsyncClient, item_id: int) -> ItemSources:
        self._catalog.start_loading()
        item = await self._wiki.item(client, item_id)
        if not item:
            raise ItemNotFound
        return item.sources


def _next(offset: int, size: int, total: int) -> int | None:
    return offset + size if offset + size < total else None


def _translate(places: list[str], names: dict[str, str]) -> list[str]:
    """Um ponto de pesca pode citar dois lugares, separados por barra."""
    return [
        " / ".join(names.get(part.casefold(), part) for part in place.split(" / "))
        for place in places
    ]


def _to_zones(zones: list[str], names: dict[str, str]) -> list[str]:
    """Nome e nível da zona. A fonte não diz se o nível é o recomendado."""

    def zone(text: str) -> str:
        match = _ZONE.fullmatch(text)
        if not match:
            return text
        level, name, variant = match["level"], match["name"], match["variant"]
        shown = names.get(name.casefold(), name)
        if variant:
            shown += f" [{names.get(variant.casefold(), variant)}]"
        return f"{shown} · Nível {level}" if level else shown

    return [zone(text) for text in zones]
