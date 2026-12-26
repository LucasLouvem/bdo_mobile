"""Leitura de um registro por vez: memória, banco e fonte, nesta ordem."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from time import monotonic

from pydantic import BaseModel, ValidationError

from errors import ApiError
from store import Store

logger = logging.getLogger("bdo_api")

# Enquanto a fonte falha, o registro vencido vale por mais este tempo.
RETRY_SECONDS = 15.0
# Aberturas atendidas pela memória renovam a retenção no banco, no máximo a cada hora.
TOUCH_SECONDS = 3600.0


@dataclass
class _Entry[T]:
    # None quando a fonte respondeu que o registro não existe.
    record: T | None
    expires_at: float
    touched_at: float


class Cache:
    def __init__(
        self, store: Store, source: str, ttl: float, max_records: int, *, use_expired: bool = True
    ) -> None:
        self._store = store
        self._source = source
        self._ttl = ttl
        self._max_records = max_records
        # Se um registro vencido pode cobrir uma falha da fonte.
        self._use_expired = use_expired
        self._entries: dict[str, _Entry] = {}
        self._running: dict[str, asyncio.Future] = {}

    async def get[T: BaseModel](
        self, resource: str, model: type[T], fetch: Callable[[], Awaitable[T | None]]
    ) -> T | None:
        """Cada chamada é uma abertura. Consultas simultâneas dividem a mesma leitura."""
        while running := self._running.get(resource):
            await asyncio.wait({running})
            if not running.cancelled():
                return running.result()
            # Quem lia desistiu: esta consulta assume.
        entry = self._entries.get(resource)
        if entry and monotonic() < entry.expires_at:
            if entry.record and monotonic() >= entry.touched_at + TOUCH_SECONDS:
                entry.touched_at = monotonic()
                await self._store.touch(self._source, resource)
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
        self, resource: str, model: type[T], fetch: Callable[[], Awaitable[T | None]]
    ) -> T | None:
        entry = self._entries.get(resource)
        expired = entry.record if entry else None
        if not expired and (stored := await self._store.read(self._source, resource)):
            try:
                expired = model.model_validate_json(stored.content)
            except ValidationError:
                logger.warning("Registro ilegível no cache: %s/%s", self._source, resource)
            if expired and (remaining := stored.remaining(self._ttl)):
                return self._keep(resource, expired, remaining)
        try:
            record = await fetch()
        except ApiError as exc:
            if not expired or not self._use_expired:
                raise
            logger.warning("%s em %s/%s: usando o guardado.", exc.type, self._source, resource)
            return self._keep(resource, expired, RETRY_SECONDS)
        if record:
            content = record.model_dump_json(by_alias=True, exclude_defaults=True)
            await self._store.write(self._source, resource, content)
        return self._keep(resource, record, self._ttl)

    def _keep[T](self, resource: str, record: T | None, ttl: float) -> T | None:
        self._entries.pop(resource, None)
        if len(self._entries) >= self._max_records:
            del self._entries[next(iter(self._entries))]
        self._entries[resource] = _Entry(record, monotonic() + ttl, monotonic())
        return record
