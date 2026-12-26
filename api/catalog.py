"""Busca por nome no catálogo de itens do jogo, mantido em memória."""

import asyncio
import logging
import time
import unicodedata
from dataclasses import dataclass

import httpx
from pydantic import BaseModel, TypeAdapter, ValidationError

from arsha import MarketError, clean_name, fetch, fetch_names, invalid_response

logger = logging.getLogger("bdo_api")

ITEMS_URL = (
    "https://raw.githubusercontent.com/andreivreja/veliainn-market-resources"
    "/main/data/items_all.json"
)
# São 29 MB (4,6 MB comprimidos). Leva menos de 1 s em rede rápida, mas pode
# passar de 2,5 s ou travar. As duas tentativas cabem nos 25 s de espera do app.
ITEMS_TIMEOUT_SECONDS = 10.0
ITEMS_ATTEMPTS = 2

# Nomes mudam pouco; os preços não passam por este cache.
TTL_SECONDS = 24 * 3600.0
# Prazo menor quando alguma fonte falhou, para completar o catálogo logo.
PARTIAL_TTL_SECONDS = 15.0
# Sem catálogo nenhum, o erro vale por este tempo. Evita que buscas simultâneas
# repitam, uma a uma, as mesmas chamadas que acabaram de falhar.
ERROR_TTL_SECONDS = 5.0

Names = dict[int, str]


class SearchItem(BaseModel):
    id: int
    name: str
    nameEn: str


class _LocaleName(BaseModel):
    pt: str | None = None
    us: str | None = None


class _SourceItem(BaseModel):
    id: int
    locale_name: _LocaleName


@dataclass(frozen=True)
class _Entry:
    item: SearchItem
    keys: tuple[str, str]
    tradable: bool


_items = TypeAdapter(dict[str, _SourceItem])


def normalize(text: str) -> str:
    """Ignora acentos, caixa, espaços extras e o apóstrofo curvo dos celulares."""
    decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    return " ".join(plain.casefold().split())


class Catalog:
    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._entries: list[_Entry] = []
        # Falha que deixou o catálogo vazio ou incompleto.
        self._error: MarketError | None = None
        self._refresh_at = 0.0

    async def search(self, client: httpx.AsyncClient, query: str) -> list[SearchItem]:
        needle = normalize(query)
        if not needle:
            return []
        matches = [
            entry
            for entry in await self._load(client)
            if any(needle in key for key in entry.keys)
        ]
        # Entre itens de mesmo nome, os negociáveis vêm antes.
        matches.sort(
            key=lambda entry: (
                _rank(entry, needle), entry.keys, not entry.tradable, entry.item.id
            )
        )
        if not matches and self._error:
            # Com o catálogo incompleto, não dá para afirmar que o item não existe.
            raise self._error.with_traceback(None)
        return [entry.item for entry in matches]

    async def _load(self, client: httpx.AsyncClient) -> list[_Entry]:
        if time.monotonic() >= self._refresh_at:
            async with self._lock:
                # Outra busca pode ter atualizado enquanto esta esperava.
                if time.monotonic() >= self._refresh_at:
                    await self._refresh(client)
        return self._entries

    async def _refresh(self, client: httpx.AsyncClient) -> None:
        # return_exceptions espera todas as chamadas; sem isso, as que sobrassem
        # continuariam usando um cliente HTTP já fechado.
        items, market_pt, market_en = await asyncio.gather(
            _fetch_items(client),
            fetch_names(client, "pt"),
            fetch_names(client, "en"),
            return_exceptions=True,
        )
        errors = []
        for result in (items, market_pt, market_en):
            if isinstance(result, MarketError):
                errors.append(result)
                logger.warning("Fonte do catálogo falhou: %s %r", result.code, result.__cause__)
            elif isinstance(result, BaseException):
                raise result

        if len(errors) == 3:
            ttl = PARTIAL_TTL_SECONDS if self._entries else ERROR_TTL_SECONDS
        elif errors and self._entries and not self._error:
            # O catálogo anterior está completo; o novo ficaria com lacunas.
            ttl = PARTIAL_TTL_SECONDS
        else:
            names_pt, names_en = ({}, {}) if isinstance(items, MarketError) else items
            market_pt = {} if isinstance(market_pt, MarketError) else market_pt
            market_en = {} if isinstance(market_en, MarketError) else market_en
            # À direita, o que prevalece: a Arsha só preenche o que falta.
            self._entries = _build_entries(
                market_pt | names_pt,
                market_en | names_en,
                market_pt.keys() | market_en.keys(),
            )
            self._error = errors[0] if errors else None
            ttl = PARTIAL_TTL_SECONDS if errors else TTL_SECONDS
        if not self._entries:
            self._error = errors[0]
        self._refresh_at = time.monotonic() + ttl


async def _fetch_items(client: httpx.AsyncClient) -> tuple[Names, Names]:
    """Nomes em português e inglês de todos os itens do jogo."""
    for attempt in range(1, ITEMS_ATTEMPTS + 1):
        try:
            content = await fetch(client, ITEMS_URL, timeout=ITEMS_TIMEOUT_SECONDS)
            break
        except MarketError as exc:
            if exc.code != "UPSTREAM_TIMEOUT" or attempt == ITEMS_ATTEMPTS:
                raise
    try:
        items = _items.validate_json(content).values()
    except ValidationError as exc:
        raise invalid_response() from exc
    return (
        {item.id: name for item in items if (name := clean_name(item.locale_name.pt))},
        {item.id: name for item in items if (name := clean_name(item.locale_name.us))},
    )


def _build_entries(names_pt: Names, names_en: Names, tradable: set[int]) -> list[_Entry]:
    entries = []
    for item_id in names_pt.keys() | names_en.keys():
        # Sem o nome em um idioma, usa o do outro.
        name = names_pt.get(item_id) or names_en[item_id]
        name_en = names_en.get(item_id) or name
        entries.append(
            _Entry(
                SearchItem(id=item_id, name=name, nameEn=name_en),
                (normalize(name), normalize(name_en)),
                item_id in tradable,
            )
        )
    return entries


def _rank(entry: _Entry, needle: str) -> int:
    """Nome exato primeiro, depois os que começam com o texto, depois os demais."""
    if needle in entry.keys:
        return 0
    return 1 if any(key.startswith(needle) for key in entry.keys) else 2
