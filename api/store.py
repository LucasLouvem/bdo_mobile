"""Banco PostgreSQL: a conexão e o cache da Arsha.

O cache só acelera: sem ele, ou com ele fora, a API consulta a Arsha.
"""

import asyncio
import gzip
import logging
import zlib
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import monotonic, time

import asyncpg

logger = logging.getLogger("bdo_api")

# Vale para a operação inteira, com a espera por uma conexão e por um banco que dormia. Duas delas
# e a Arsha cabem nos 12 s que o app espera pelo preço.
TIMEOUT_SECONDS = 1.5
# Depois de uma falha, as consultas seguintes ao cache não esperam pelo banco.
RETRY_SECONDS = 30.0
RETENTION = timedelta(days=30)
CLEANUP_BATCH = 100
MAX_CONNECTIONS = 5
# Menos que os 5 min em que o Neon dorme: depois de uma pausa, a conexão antiga já não responde.
IDLE_SECONDS = 60.0


def now() -> float:
    return time()


@dataclass(frozen=True)
class Stored:
    content: str
    age: float

    def remaining(self, ttl: float) -> float:
        """Quanto falta para vencer. Uma data futura não prova nada, então conta como vencida."""
        return max(ttl - self.age, 0) if self.age >= 0 else 0


class Store:
    def __init__(self, url: str | None = None, sources: frozenset[str] = frozenset()) -> None:
        self._url = url
        self._sources = sources if url else frozenset()
        self._pool: asyncpg.Pool | None = None
        self._retry_at = 0.0
        if sources and not url:
            logger.warning("CACHE_SOURCES sem DATABASE_URL: nada será guardado no banco.")

    async def read(self, source: str, resource: str, opened: bool = True) -> Stored | None:
        """O guardado, mesmo vencido. `opened` renova a retenção."""

        async def query(pool: asyncpg.Pool) -> asyncpg.Record | None:
            if opened:
                return await pool.fetchrow(
                    "UPDATE source_cache SET last_opened_at = $3 "
                    "WHERE source = $1 AND resource = $2 RETURNING content, fetched_at",
                    source,
                    resource,
                    _moment(),
                )
            return await pool.fetchrow(
                "SELECT content, fetched_at FROM source_cache WHERE source = $1 AND resource = $2",
                source,
                resource,
            )

        row = await self._run(source, query)
        if not row:
            return None
        try:
            content = gzip.decompress(row["content"]).decode()
        except (OSError, EOFError, ValueError, zlib.error):
            logger.warning("Registro ilegível no cache: %s/%s", source, resource)
            return None
        return Stored(content, now() - row["fetched_at"].timestamp())

    async def write(self, source: str, resource: str, content: str, opened: bool = True) -> None:
        """Guarda e aproveita para apagar um lote do que não é aberto há muito tempo."""
        moment = _moment()
        # O nível máximo levaria o triplo do tempo para guardar 3% a menos.
        packed = gzip.compress(content.encode(), compresslevel=6)

        async def query(pool: asyncpg.Pool) -> None:
            await pool.execute(
                "INSERT INTO source_cache (source, resource, content, fetched_at, last_opened_at) "
                "VALUES ($1, $2, $3, $4, $5) ON CONFLICT (source, resource) DO UPDATE SET "
                "content = EXCLUDED.content, fetched_at = EXCLUDED.fetched_at, "
                "last_opened_at = EXCLUDED.last_opened_at",
                source,
                resource,
                packed,
                moment,
                moment if opened else None,
            )
            # Quem foi reaberto por outra consulta neste instante fica de fora.
            await pool.execute(
                "DELETE FROM source_cache WHERE (source, resource) IN ("
                "SELECT source, resource FROM source_cache WHERE last_opened_at < $1 "
                "ORDER BY last_opened_at LIMIT $2 FOR UPDATE SKIP LOCKED)",
                moment - RETENTION,
                CLEANUP_BATCH,
            )

        await self._run(source, query)

    def close(self) -> None:
        if self._pool:
            self._pool.terminate()
            self._pool = None

    async def run[T](
        self, query: Callable[[asyncpg.Pool], Awaitable[T]], timeout: float | None = None
    ) -> T:
        """Consulta com limite de tempo total. As falhas ficam com quem chamou."""
        if not self._url:
            raise LookupError
        async with asyncio.timeout(timeout or TIMEOUT_SECONDS):
            if not self._pool:
                # Sem conexão mínima, criar o pool não acessa o banco.
                self._pool = asyncpg.create_pool(
                    self._url,
                    min_size=0,
                    max_size=MAX_CONNECTIONS,
                    max_inactive_connection_lifetime=IDLE_SECONDS,
                )
            return await query(await self._pool)

    async def _run[T](
        self, source: str, query: Callable[[asyncpg.Pool], Awaitable[T]]
    ) -> T | None:
        if source not in self._sources or monotonic() < self._retry_at:
            return None
        try:
            return await self.run(query)
        except Exception as exc:  # noqa: BLE001 - nenhuma falha do cache derruba a consulta
            if monotonic() >= self._retry_at:
                self._retry_at = monotonic() + RETRY_SECONDS
                # O texto do erro pode trazer partes da URL.
                logger.warning(
                    "Cache no banco indisponível (%s). Usando a Arsha.", type(exc).__name__
                )
            return None


def _moment() -> datetime:
    return datetime.fromtimestamp(now(), UTC)
