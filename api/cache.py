"""Leitura de um registro por vez: memória, banco e fonte, nesta ordem."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import monotonic

from pydantic import BaseModel, ValidationError

from store import Store

logger = logging.getLogger("bdo_api")

@dataclass
class _Entry[T]:
    record: T
    expires_at: float


class Cache:
    def __init__(self, store: Store, source: str, ttl: float, max_records: int) -> None:
        self._store = store
        self._source = source
        self._ttl = ttl
        self._max_records = max_records
        self._entries: dict[str, _Entry] = {}
        self._running: dict[str, asyncio.Future] = {}

    async def get[T: BaseModel](
        self, resource: str, model: type[T], fetch: Callable[[], Awaitable[T]]
    ) -> T:
        """Cada chamada é uma abertura. Consultas simultâneas dividem a mesma leitura."""
        while running := self._running.get(resource):
            await asyncio.wait({running})
            if not running.cancelled():
                return running.result()
            # Quem lia desistiu: esta consulta assume.
        entry = self._entries.get(resource)
        if entry and monotonic() < entry.expires_at:
            return entry.record

        future = self._running[resource] = asyncio.get_running_loop().create_future()
        try:
            record = await self._read(resource, model, fetch)
        except Exception as exc:
            future.set_exception(exc)
            # Sem mais ninguém esperando, o asyncio avisaria de um erro ignorado.
            future.exception()
            raise
        except BaseException:
            future.cancel()
            raise
        else:
            future.set_result(record)
            return record
        finally:
            del self._running[resource]

    async def _read[T: BaseModel](
        self, resource: str, model: type[T], fetch: Callable[[], Awaitable[T]]
    ) -> T:
        if stored := await self._store.read(self._source, resource):
            try:
                if remaining := stored.remaining(self._ttl):
                    record = model.model_validate_json(stored.content)
                    return self._keep(resource, record, remaining)
            except ValidationError:
                logger.warning("Registro ilegível no cache: %s/%s", self._source, resource)
        record = await fetch()
        content = record.model_dump_json()
        await self._store.write(self._source, resource, content)
        return self._keep(resource, record, self._ttl)

    def remaining(self, resource: str) -> float:
        """Por quantos segundos o registro em memória ainda vale."""
        entry = self._entries.get(resource)
        return max(entry.expires_at - monotonic(), 0) if entry else 0

    def _keep[T](self, resource: str, record: T, ttl: float) -> T:
        self._entries.pop(resource, None)
        if len(self._entries) >= self._max_records:
            del self._entries[next(iter(self._entries))]
        self._entries[resource] = _Entry(record, monotonic() + ttl)
        return record
