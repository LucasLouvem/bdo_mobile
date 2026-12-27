"""Dados do jogo, importados para o nosso banco. É a fonte de tudo que não é preço."""

import gzip
import json
import logging
import zlib
from collections.abc import Awaitable, Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from datetime import date, datetime
from itertools import accumulate
from typing import Any, NamedTuple

import asyncpg
from pydantic import BaseModel, Json

from building import build
from effects import Effects
from errors import GameDataUnavailable
from store import Store

logger = logging.getLogger("bdo_api")

# Um produto por linha. O subproduto fica de fora, porque a linha do item principal já leva a ele;
# e também a receita que produz o próprio ingrediente, que já está na ficha.
# A ordem não depende da Arsha: se ela mudasse entre duas páginas, itens sumiriam ou se repetiriam.
_USES = """
WITH uses AS (
    SELECT r.id, output_id, type, station, (i->>'count')::int AS count, (i->>'level')::int AS level
    FROM game_recipes r, json_array_elements(inputs) AS i
    WHERE (i->>'id')::int = $1 AND byproduct_of IS NULL AND output_id <> $1
), products AS (
    SELECT output_id,
        array_agg(type ORDER BY id) AS types, array_agg(station ORDER BY id) AS stations,
        CASE WHEN count(count) = count(*) AND min(count) = max(count) THEN min(count) END AS count,
        CASE WHEN count(level) = count(*) AND min(level) = max(level) THEN min(level) END AS level
    FROM uses GROUP BY output_id
), page AS (
    SELECT p.*, g.name, g.image, g.category, g.market_category,
        row_number() OVER (ORDER BY g.marketable DESC, g.name COLLATE "pt-x-icu", g.id) AS position
    FROM products p JOIN game_items g ON g.id = output_id
    ORDER BY position LIMIT $3 OFFSET $2
)
SELECT total, page.* FROM (SELECT count(*) AS total FROM products) AS t LEFT JOIN page ON true ORDER BY position
"""

TIMEOUT_SECONDS = 3.0
# Meio megabyte de uma vez, e só a cada importação.
NAMES_TIMEOUT_SECONDS = 6.0

# Categorias do jogo, no singular usado na ficha. As demais ficam como estão.
_CATEGORIES = {
    "Animal": "Montaria",
    "Aprimoramentos Gerais": "Aprimoramento",
    "Arma Desperta": "Arma despertada",
    "Arma Principal": "Arma principal",
    "Arma Secundária": "Arma secundária",
    "Consumíveis": "Consumível",
    "Cristal Mágico": "Cristal mágico",
    "Ferramentas": "Ferramenta",
    "Item de Pérola": "Item de pérola",
    "Pedra de Alquimia": "Pedra de alquimia",
}
# Para o equipamento que o jogo não põe em uma categoria do mercado.
_EQUIPMENT = {
    "MainWeapon": "Arma principal",
    "SubWeapon": "Arma secundária",
    "Armor": "Armadura",
    "Accessory": "Acessório",
}


class BaseStats(BaseModel):
    """Atributos sem aprimoramento."""

    ap: float | None = None
    apMin: float | None = None
    apMax: float | None = None
    dp: float | None = None
    accuracy: float | None = None
    evasion: float | None = None
    damageReduction: float | None = None
    maxHp: float | None = None


class GameName(NamedTuple):
    # Nulo em registros que o próprio jogo não nomeia.
    name: str | None
    iconUrl: str | None
    category: str | None = None


class GameItem(BaseModel):
    id: int
    name: str | None = None
    iconUrl: str | None = None
    category: str | None = None
    description: str | None = None
    use_text: str | None = None
    grade: int = 0
    weight: float | None = None
    classes: list[str] = []
    max_durability: int | None = None
    max_enhance: int | None = None
    base_stats: Json[BaseStats] | BaseStats | None = None
    effects: Json[Effects] | Effects | None = None
    has_byproducts: bool = False
    # Data do patch de onde os dados saíram.
    patch: date


class GameInput(BaseModel):
    id: int
    # Nulo quando o jogo não informa a quantidade.
    count: int | None = None
    # Aprimoramento exigido.
    level: int | None = None


class GameRecipe(BaseModel):
    # Posição na importação. Muda a cada uma: só serve para distinguir as receitas entre si.
    id: int
    output_id: int
    type: str
    station: str | None = None
    byproduct_of: int | None = None
    inputs: Json[list[GameInput]] | list[GameInput]


class GameRecipes(NamedTuple):
    recipes: list[GameRecipe]
    # Todos os itens citados.
    names: dict[int, GameName]


class GameMethod(NamedTuple):
    type: str
    station: str | None


class GameUse(NamedTuple):
    """Um item que se faz com outro. Quantidade e aprimoramento são do ingrediente."""

    output_id: int
    methods: list[GameMethod]
    # Nulos quando o jogo não informa ou quando mudam entre as receitas.
    count: int | None
    level: int | None


class GameUses(NamedTuple):
    total: int
    uses: list[GameUse]
    names: dict[int, GameName]


class GameSources(BaseModel):
    """Onde conseguir o item, na ordem do jogo."""

    gathering: list[str] = []
    nodes: list[str] = []
    vendors: list[str] = []


class Image(NamedTuple):
    hash: str
    # Nulo quando quem pediu já a tem.
    content: bytes | None


class Game:
    """Toda leitura falha com `GameDataUnavailable` sem banco ou sem importação."""

    def __init__(self, store: Store) -> None:
        self._store = store
        self._names: dict[int, GameName] = {}
        self._names_from: datetime | None = None

    async def names(self) -> dict[int, GameName]:
        """Nomes de todos os itens, sem os registros internos. O mesmo objeto, enquanto a importação for a mesma."""

        async def query(connection: asyncpg.Connection) -> asyncpg.Record:
            return await connection.fetchrow(
                "SELECT imported_at, CASE WHEN imported_at IS DISTINCT FROM $1 THEN names END AS names "
                "FROM game_import",
                self._names_from,
            )

        imported_at, packed = await self._read(query, NAMES_TIMEOUT_SECONDS)
        if imported_at != self._names_from:
            # Fora do laço, que travaria, e da leitura, para não gastar o prazo nem a conexão dela.
            with _failures():
                self._names = await build(_unpack_names, packed)
            self._names_from = imported_at
        return self._names

    async def patch(self) -> date:
        async def query(connection: asyncpg.Connection) -> date:
            return await connection.fetchval("SELECT patch FROM game_import")

        return await self._read(query)

    async def items(self, item_ids: list[int]) -> dict[int, GameItem]:
        async def query(connection: asyncpg.Connection) -> list[asyncpg.Record]:
            return await connection.fetch(
                "SELECT i.*, g.patch, EXISTS (SELECT FROM game_recipes WHERE byproduct_of = i.id) "
                "AS has_byproducts FROM game_items i, game_import g WHERE i.id = ANY($1::int[])",
                item_ids,
            )

        return {
            row["id"]: GameItem.model_validate({**row, **_name(row)._asdict()})
            for row in await self._read(query)
        }

    async def recipes(self, item_id: int) -> GameRecipes | None:
        """Receitas que produzem o item. None se o jogo não tem o item."""
        return await self._recipes(
            "SELECT * FROM game_recipes WHERE output_id = $1 ORDER BY id", item_id
        )

    async def byproducts(self, item_id: int) -> GameRecipes | None:
        """Receitas em que outro item sai como subproduto deste."""
        return await self._recipes(
            "SELECT * FROM game_recipes WHERE byproduct_of = $1 ORDER BY id", item_id
        )

    async def uses(self, item_id: int, offset: int, limit: int) -> GameUses | None:
        """O que se faz com o item. None se o jogo não tem o item."""

        async def query(connection: asyncpg.Connection) -> GameUses | None:
            if not await connection.fetchval("SELECT true FROM game_items WHERE id = $1", item_id):
                return None
            rows = await connection.fetch(_USES, item_id, offset, limit)
            # Depois da última página, só o total vem.
            page = [row for row in rows if row["output_id"] is not None]
            uses = [
                GameUse(
                    row["output_id"],
                    [GameMethod(*m) for m in _distinct(zip(row["types"], row["stations"], strict=True))],
                    row["count"],
                    row["level"],
                )
                for row in page
            ]
            names = {row["output_id"]: _name({**row, "id": row["output_id"]}) for row in page}
            return GameUses(rows[0]["total"], uses, names)

        return await self._read(query)

    async def sources(self, item_id: int) -> GameSources | None:
        async def query(connection: asyncpg.Connection) -> GameSources | None:
            row = await connection.fetchrow(
                "SELECT gathered_from, vendor_ids, node_ids FROM game_items WHERE id = $1", item_id
            )
            if not row:
                return None
            nodes = await connection.fetch(
                "SELECT place FROM unnest($1::int[]) WITH ORDINALITY AS cited(id, position) "
                "JOIN game_nodes USING (id) ORDER BY position",
                row["node_ids"],
            )
            vendors = await connection.fetch(
                "SELECT name, places FROM unnest($1::int[]) WITH ORDINALITY AS cited(id, position) "
                "JOIN game_npcs USING (id) WHERE name IS NOT NULL ORDER BY position",
                row["vendor_ids"],
            )
            return GameSources(
                gathering=_distinct(row["gathered_from"]),
                # Um lugar pode ter mais de um ponto de produção.
                nodes=_distinct(node["place"] for node in nodes),
                vendors=_distinct(_vendor(npc["name"], npc["places"]) for npc in vendors),
            )

        return await self._read(query)

    async def image(self, item_id: int, known: str | None) -> Image | None:
        """A imagem do item. Com `known`, a que quem pediu já tem, o conteúdo só vem se mudou."""

        async def query(connection: asyncpg.Connection) -> Image | None:
            row = await connection.fetchrow(
                "SELECT hash, CASE WHEN hash IS DISTINCT FROM $2 THEN content END AS content "
                "FROM game_items JOIN game_images ON hash = image WHERE id = $1",
                item_id,
                known,
            )
            return Image(*row) if row else None

        return await self._read(query)

    async def _recipes(self, sql: str, item_id: int) -> GameRecipes | None:
        async def query(connection: asyncpg.Connection) -> GameRecipes | None:
            if not await connection.fetchval("SELECT true FROM game_items WHERE id = $1", item_id):
                return None
            recipes = [GameRecipe.model_validate(dict(r)) for r in await connection.fetch(sql, item_id)]
            cited = {i.id for recipe in recipes for i in recipe.inputs}
            cited |= {recipe.output_id for recipe in recipes}
            cited |= {recipe.byproduct_of for recipe in recipes if recipe.byproduct_of}
            rows = await connection.fetch(
                "SELECT id, name, image, category, market_category FROM game_items "
                "WHERE id = ANY($1::int[])",
                list(cited),
            )
            return GameRecipes(recipes, {row["id"]: _name(row) for row in rows})

        return await self._read(query)

    async def _read[T](
        self,
        query: Callable[[asyncpg.Connection], Awaitable[T]],
        timeout: float = TIMEOUT_SECONDS,
    ) -> T:
        async def checked(pool: asyncpg.Pool) -> T:
            async with pool.acquire() as connection:
                if not await connection.fetchval("SELECT true FROM game_import"):
                    raise LookupError
                return await query(connection)

        with _failures():
            return await self._store.run(checked, timeout)


@contextmanager
def _failures() -> Iterator[None]:
    try:
        yield
    except (OSError, LookupError, ValueError, TypeError, EOFError, TimeoutError, zlib.error,
            asyncpg.PostgresError, asyncpg.InterfaceError) as exc:
        # O texto do erro pode trazer partes da URL: só o tipo segue para o log.
        raise GameDataUnavailable from RuntimeError(type(exc).__name__)


def image_version(image_hash: str) -> str:
    """O pedaço do hash que vai no endereço. Só precisa mudar quando a imagem do item muda."""
    return image_hash[:8]


def _name(row: Mapping[str, Any]) -> GameName:
    category = row["market_category"]
    image = row["image"]
    return GameName(
        name=row["name"],
        iconUrl=f"/items/{row['id']}/icon?v={image_version(image)}" if image else None,
        category=_CATEGORIES.get(category, category) or _EQUIPMENT.get(row["category"]),
    )


def _unpack_names(packed: bytes | None) -> dict[int, GameName]:
    """O registro que db/import_game.py prepara: uma lista por coluna, com a diferença entre os IDs."""
    if not packed:
        raise LookupError
    columns = json.loads(gzip.decompress(packed))
    columns["id"] = list(accumulate(columns["id"]))
    names = [dict(zip(columns, values, strict=True)) for values in zip(*columns.values(), strict=True)]
    return {row["id"]: _name(row) for row in names}


def _distinct[T](values: Iterable[T]) -> list[T]:
    return list(dict.fromkeys(values))


def _vendor(name: str, places: list[str]) -> str:
    """Quem fica em um lugar só vem com ele."""
    return f"{name} · {places[0]}" if len(places) == 1 else name
