"""Busca por nome no catálogo de itens do jogo, mantido em memória."""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from time import monotonic

import httpx
from pydantic import BaseModel, TypeAdapter, ValidationError

from arsha import clean_name, fetch
from errors import ApiError, UpstreamInvalidResponse, UpstreamTimeout
from listing import Listing
from names import SearchItem, market_icon_url, normalize
from store import Store

logger = logging.getLogger("bdo_api")

ITEMS_URL = (
    "https://raw.githubusercontent.com/andreivreja/veliainn-market-resources"
    "/main/data/items_all.json"
)
# São 29 MB (4,6 MB comprimidos). Leva menos de 1 s em rede rápida, mas já passou de 20 s.
# Ninguém espera tudo isso: a carga continua sozinha.
ITEMS_TIMEOUT_SECONDS = 60.0
# Quanto a busca espera pelo catálogo completo. Com a Arsha, cabe nos 25 s do app.
SEARCH_WAIT_SECONDS = 10.0
# Quanto a ficha e as receitas esperam pela Velia, contado do início da carga.
VELIA_WAIT_SECONDS = 2.5

# Nomes mudam pouco; os preços não passam por este cache.
TTL_SECONDS = 24 * 3600.0
# Prazo menor quando alguma fonte falhou, para completar o catálogo logo.
PARTIAL_TTL_SECONDS = 15.0
# Sem catálogo nenhum, o erro vale por este tempo. Evita que buscas simultâneas
# repitam, uma a uma, as mesmas chamadas que acabaram de falhar.
ERROR_TTL_SECONDS = 5.0

Names = dict[int, str]

TUVALA_DAGGER_ID = 695127
TUVALA_DAGGER_ICON_URL = (
    "https://bdodb.wiki/assets/game/icons/new_icon/06_pc_equipitem"
    "/00_common/08_subweapon/00694127.webp"
)

# Categorias do mercado na fonte de nomes.
_CATEGORIES = {
    1: "Arma principal",
    5: "Arma secundária",
    10: "Arma despertada",
    15: "Armadura",
    20: "Acessório",
    25: "Material",
    30: "Aprimoramento",
    35: "Consumível",
    40: "Ferramenta",
    45: "Pedra de alquimia",
    50: "Cristal mágico",
    55: "Item de pérola",
    60: "Corante",
    65: "Montaria",
    70: "Navio",
    75: "Carroça",
    80: "Mobília",
}


class _LocaleName(BaseModel):
    pt: str | None = None
    us: str | None = None


class _SourceItem(BaseModel):
    id: int
    locale_name: _LocaleName
    category_primary: int | None = None


@dataclass(frozen=True)
class Entry:
    item: SearchItem
    keys: tuple[str, str]
    # Todos os nomes que levam ao item, inclusive os que não são exibidos.
    terms: frozenset[str]
    category: str | None
    tradable: bool
    # IDs do grupo de mesmo nome, começando pelo principal. Inclui este item.
    group: tuple[int, ...] = ()


class _StoredNames(BaseModel):
    names: dict[int, str]
    categories: dict[int, str]


_items = TypeAdapter(dict[str, _SourceItem])


class Catalog:
    def __init__(
        self,
        listing: Listing,
        open_client: Callable[[], AbstractAsyncContextManager[httpx.AsyncClient]],
        store: Store,
    ) -> None:
        self._listing = listing
        self._store = store
        # A carga continua depois da consulta que a iniciou, então tem o próprio cliente.
        self._open_client = open_client
        self._loading: asyncio.Task[None] | None = None
        self._loading_since = 0.0
        self._entries: dict[int, Entry] = {}
        # Só os nomes do mercado, para antes da primeira carga completa.
        self._market: dict[int, Entry] = {}
        self._translations: tuple[dict[int, Entry], dict[str, str]] = ({}, {})
        # Falha que deixou o catálogo vazio ou incompleto.
        self._error: ApiError | None = None
        self._refresh_at = 0.0

    async def search(
        self, client: httpx.AsyncClient, query: str
    ) -> tuple[list[SearchItem], bool]:
        """Itens que combinam, e se podem faltar outros por falta de alguma fonte."""
        needle = normalize(query)
        if not needle:
            return [], False
        entries, error = await self._load(client)
        ranks: dict[int, int] = {}
        for entry in entries.values():
            rank = _rank(entry.terms, needle)
            if rank is not None:
                # O grupo aparece se qualquer registro dele combinar.
                principal = entry.group[0]
                ranks[principal] = min(rank, ranks.get(principal, rank))
        matches = sorted(
            (entries[item_id] for item_id in ranks),
            key=lambda entry: (ranks[entry.item.id], entry.keys, entry.item.id),
        )
        if not matches and error:
            # Com o catálogo incompleto, não dá para afirmar que o item não existe.
            raise error.with_traceback(None)
        return [entry.item for entry in matches], error is not None

    async def find(self, client: httpx.AsyncClient, item_id: int) -> Entry | None:
        entries, error = await self._load(client)
        entry = entries.get(item_id)
        if not entry and error:
            raise error.with_traceback(None)
        return entry

    async def known(self, client: httpx.AsyncClient) -> dict[int, Entry]:
        """Os nomes disponíveis sem depender da Velia. Pode vir vazio ou incompleto."""
        load = self.start_loading()
        if load:
            wait = self._loading_since + VELIA_WAIT_SECONDS - monotonic()
            if not await _finished(load, wait) and not self._entries:
                return await self._market_entries(client)
        return self._entries

    async def translations(self, client: httpx.AsyncClient) -> dict[str, str]:
        """Nome em inglês, sem maiúsculas, para o único nome em português usado com ele."""
        entries = await self.known(client)
        built_from, names = self._translations
        if built_from is not entries:
            names = _translations(entries)
            self._translations = (entries, names)
        return names

    def start_loading(self) -> asyncio.Task[None] | None:
        """Inicia a carga, se for hora, ou devolve a que está em andamento."""
        if monotonic() < self._refresh_at:
            return None
        load = self._loading
        # Uma carga presa a um loop encerrado nunca terminaria.
        if not load or load.done() or load.get_loop() is not asyncio.get_running_loop():
            load = self._loading = asyncio.create_task(self._refresh())
            self._loading_since = monotonic()
        return load

    async def _load(self, client: httpx.AsyncClient) -> tuple[dict[int, Entry], ApiError | None]:
        """O catálogo e, se ele estiver incompleto, o motivo."""
        load = self.start_loading()
        if load and not await _finished(load, SEARCH_WAIT_SECONDS) and not self._entries:
            return await self._market_entries(client), UpstreamTimeout()
        # Enquanto se atualiza, o catálogo anterior continua valendo.
        return self._entries, self._error

    async def _market_entries(self, client: httpx.AsyncClient) -> dict[int, Entry]:
        if self._market:
            return self._market
        results = await asyncio.gather(
            self._listing.names(client, "pt"),
            self._listing.names(client, "en"),
            return_exceptions=True,
        )
        for result in results:
            if isinstance(result, BaseException) and not isinstance(result, ApiError):
                raise result
        names_pt, names_en = ({} if isinstance(r, ApiError) else r for r in results)
        entries = _build_entries((names_pt, {}), (names_en, {}), {})
        if names_pt and names_en:
            self._market = entries
        return entries

    async def _refresh(self) -> None:
        async with self._open_client() as client:
            await self._refresh_with(client)

    async def _refresh_with(self, client: httpx.AsyncClient) -> None:
        # return_exceptions espera todas as chamadas; sem isso, as que sobrassem
        # continuariam usando um cliente HTTP já fechado.
        items, market_pt, market_en = await asyncio.gather(
            self._items(client),
            self._listing.names(client, "pt"),
            self._listing.names(client, "en"),
            return_exceptions=True,
        )
        errors = []
        for result in (items, market_pt, market_en):
            if isinstance(result, ApiError):
                errors.append(result)
                logger.warning("Fonte do catálogo falhou: %s %r", result.type, result.__cause__)
            elif isinstance(result, BaseException):
                raise result

        if len(errors) == 3:
            ttl = PARTIAL_TTL_SECONDS if self._entries else ERROR_TTL_SECONDS
        elif errors and self._entries and not self._error:
            # O catálogo anterior está completo; o novo ficaria com lacunas.
            ttl = PARTIAL_TTL_SECONDS
        else:
            (names_pt, names_en, categories), items_ttl = (
                (({}, {}, {}), TTL_SECONDS) if isinstance(items, ApiError) else items
            )
            market_pt = {} if isinstance(market_pt, ApiError) else market_pt
            market_en = {} if isinstance(market_en, ApiError) else market_en
            self._entries = _build_entries(
                (market_pt, names_pt), (market_en, names_en), categories
            )
            self._market = {}
            self._error = errors[0] if errors else None
            ttl = PARTIAL_TTL_SECONDS if errors else items_ttl
        if not self._entries:
            self._error = errors[0]
        self._refresh_at = monotonic() + ttl


    async def _items(self, client: httpx.AsyncClient) -> tuple[tuple[Names, Names, Names], float]:
        """Os nomes da Velia e por quanto tempo valem."""
        stored = None
        # Com o catálogo completo na memória, o banco não tem nada mais novo.
        if not self._entries or self._error:
            stored = await self._stored_items()
            if stored and stored[1]:
                return stored
        try:
            items = await _fetch_items(client)
        except ApiError as exc:
            if not stored:
                raise
            logger.warning("%s na Velia: usando o guardado.", exc.type)
            return stored[0], PARTIAL_TTL_SECONDS
        names_pt, names_en, categories = items
        for lang, names in (("pt", names_pt), ("en", names_en)):
            content = _StoredNames(
                names=names,
                categories={i: name for i, name in categories.items() if i in names},
            ).model_dump_json()
            await self._store.write("velia", f"names/{lang}", content, opened=False)
        return items, TTL_SECONDS

    async def _stored_items(self) -> tuple[tuple[Names, Names, Names], float] | None:
        """O que está no banco e quanto falta para vencer, ou 0."""
        rows = [
            await self._store.read("velia", f"names/{lang}", opened=False) for lang in ("pt", "en")
        ]
        if not all(rows):
            return None
        try:
            pt, en = (_StoredNames.model_validate_json(row.content) for row in rows)
        except ValidationError:
            logger.warning("Nomes ilegíveis no cache: velia")
            return None
        remaining = min(row.remaining(TTL_SECONDS) for row in rows)
        return (pt.names, en.names, pt.categories | en.categories), remaining


async def _finished(load: asyncio.Task[None], seconds: float) -> bool:
    """Espera a carga por um tempo. Desistir, ou ser cancelado, não a interrompe."""
    await asyncio.wait({load}, timeout=max(seconds, 0))
    if load.done():
        # Uma falha inesperada na carga precisa aparecer.
        load.result()
    return load.done()


async def _fetch_items(client: httpx.AsyncClient) -> tuple[Names, Names, Names]:
    """Nomes em português, nomes em inglês e categorias de todos os itens do jogo."""
    content = await fetch(client, ITEMS_URL, timeout=ITEMS_TIMEOUT_SECONDS)
    try:
        items = _items.validate_json(content).values()
    except ValidationError as exc:
        raise UpstreamInvalidResponse from exc
    return (
        {item.id: name for item in items if (name := clean_name(item.locale_name.pt))},
        {item.id: name for item in items if (name := clean_name(item.locale_name.us))},
        {
            item.id: _CATEGORIES[item.category_primary]
            for item in items
            if item.category_primary in _CATEGORIES
        },
    )


def _build_entries(
    sources_pt: tuple[Names, Names], sources_en: tuple[Names, Names], categories: Names
) -> dict[int, Entry]:
    """Cada par traz os nomes do mercado e os da Velia Inn, que só preenchem o que falta."""
    tradable = sources_pt[0].keys() | sources_en[0].keys()
    names_pt = sources_pt[1] | sources_pt[0]
    names_en = sources_en[1] | sources_en[0]
    entries = {}
    groups: defaultdict[tuple[str, str], list[int]] = defaultdict(list)
    for item_id in names_pt.keys() | names_en.keys():
        # Sem o nome em um idioma, usa o do outro.
        name = names_pt.get(item_id) or names_en[item_id]
        name_en = names_en.get(item_id) or name
        entry = Entry(
            SearchItem(
                id=item_id,
                name=name,
                nameEn=name_en,
                iconUrl=_icon_url(item_id, item_id in tradable),
            ),
            (normalize(name), normalize(name_en)),
            frozenset(
                normalize(names[item_id])
                for names in (*sources_pt, *sources_en)
                if item_id in names
            ),
            categories.get(item_id),
            item_id in tradable,
        )
        entries[item_id] = entry
        groups[entry.keys].append(item_id)

    for ids in groups.values():
        group = tuple(sorted(ids, key=lambda item_id: _principal_order(entries[item_id], ids)))
        for item_id in group:
            entry = entries[item_id]
            entries[item_id] = replace(
                entry,
                item=entry.item.model_copy(update={"versions": len(group)}),
                group=group,
            )
    return entries


def _translations(entries: dict[int, Entry]) -> dict[str, str]:
    names: defaultdict[str, dict[str, str]] = defaultdict(dict)
    for entry in entries.values():
        name, name_en = entry.keys
        # Nomes iguais costumam ser só a falta de um dos idiomas.
        if name != name_en:
            names[entry.item.nameEn.casefold()].setdefault(name, entry.item.name)
    # Com duas traduções, não dá para saber qual é a certa.
    return {name_en: next(iter(pt.values())) for name_en, pt in names.items() if len(pt) == 1}


def _principal_order(entry: Entry, group: list[int]) -> tuple[bool, bool, bool, int]:
    """O principal é o negociável, depois o que tem categoria, depois o de menor ID.

    Exceção: os equipamentos Tuvala existem em pares 694xxx e 695xxx, e nos pares
    conferidos na fonte o 694xxx está vazio. Por isso ele cede o lugar ao 695xxx.
    """
    item_id = entry.item.id
    empty_twin = item_id // 1000 == 694 and item_id + 1000 in group
    return (not entry.tradable, entry.category is None, empty_twin, item_id)


def _icon_url(item_id: int, tradable: bool) -> str | None:
    if item_id == TUVALA_DAGGER_ID:
        return TUVALA_DAGGER_ICON_URL
    return market_icon_url(item_id) if tradable else None


def _rank(terms: frozenset[str], needle: str) -> int | None:
    """Nome exato primeiro, depois os que começam com o texto, depois os demais."""
    if needle in terms:
        return 0
    if any(term.startswith(needle) for term in terms):
        return 1
    return 2 if any(needle in term for term in terms) else None
