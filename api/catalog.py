"""Todos os itens conhecidos, em memória: a busca por nome e o que liga o jogo ao mercado."""

import asyncio
import logging
from collections import defaultdict
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass, replace
from time import monotonic

import httpx

from arsha import ArshaListing
from building import build
from errors import ApiError, GameDataUnavailable, UpstreamTimeout
from game import Game, GameName
from listing import Listing
from names import SearchItem, market_icon_url, normalize

logger = logging.getLogger("bdo_api")

# Quanto a busca espera pela carga. Com a consulta, cabe nos 25 s do app.
SEARCH_WAIT_SECONDS = 15.0
# Quanto a ficha e as receitas esperam, contado do início da carga. O jogo já lhes dá os nomes;
# o catálogo só acrescenta o nome em inglês e a imagem do mercado.
SHEET_WAIT_SECONDS = 2.5

# De quanto em quanto tempo confere se o jogo foi reimportado ou se a lista do mercado mudou.
TTL_SECONDS = 300.0
# Prazo menor quando alguma fonte falhou, para completar o catálogo logo.
PARTIAL_TTL_SECONDS = 15.0
# Sem catálogo nenhum, o erro vale por este tempo. Evita que buscas simultâneas
# repitam, uma a uma, as mesmas chamadas que acabaram de falhar.
ERROR_TTL_SECONDS = 5.0

# Categorias do mercado, como a Arsha as numera.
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
    85: "Artefato / Pedra da Luz",
}

type _Market = dict[int, ArshaListing]


@dataclass(frozen=True)
class Entry:
    item: SearchItem
    # O nome em inglês não existe quando só o jogo conhece o item.
    name_en: str | None
    keys: tuple[str, str]
    # Todos os nomes que levam ao item, inclusive os que não são exibidos.
    terms: frozenset[str]
    category: str | None
    tradable: bool
    # IDs do grupo de mesmo nome, começando pelo principal. Inclui este item.
    group: tuple[int, ...]


class Catalog:
    def __init__(
        self,
        listing: Listing,
        game: Game,
        open_client: Callable[[], AbstractAsyncContextManager[httpx.AsyncClient]],
    ) -> None:
        self._listing = listing
        self._game = game
        # A carga continua depois da consulta que a iniciou, então tem o próprio cliente.
        self._open_client = open_client
        self._loading: asyncio.Task[None] | None = None
        self._loading_since = 0.0
        self._entries: dict[int, Entry] = {}
        self._built_from: tuple[object, ...] = ()
        # Falha que deixou o catálogo vazio ou incompleto.
        self._error: ApiError | None = None
        self._refresh_at = 0.0

    async def search(self, query: str) -> tuple[list[SearchItem], bool]:
        """Itens que combinam, e se podem faltar outros por falta de alguma fonte."""
        needle = normalize(query)
        if not needle:
            return [], False
        entries, error = await self._load()
        # São 66 mil itens: no laço, travaria as outras consultas.
        matches = await asyncio.to_thread(_matches, entries, needle)
        # Só com o mercado, a busca ainda responde: o aviso diz que podem faltar itens.
        if not matches and error and not (entries and isinstance(error, GameDataUnavailable)):
            raise error.with_traceback(None)
        return [entry.item for entry in matches], error is not None

    async def find(self, item_id: int) -> Entry | None:
        entries, error = await self._load()
        entry = entries.get(item_id)
        if not entry and error:
            # Com o catálogo incompleto, não dá para afirmar que o item não existe.
            raise error.with_traceback(None)
        return entry

    async def known(self) -> dict[int, Entry]:
        """O que já se sabe, sem esperar por uma fonte lenta. Pode vir vazio ou incompleto."""
        if load := self.start_loading():
            await _finished(load, self._loading_since + SHEET_WAIT_SECONDS - monotonic())
        return self._entries

    @property
    def complete(self) -> bool:
        """Se nenhuma fonte falta. Sem isso, uma resposta pode sair com menos do que deveria."""
        return bool(self._entries) and not self._error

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

    async def _load(self) -> tuple[dict[int, Entry], ApiError | None]:
        """O catálogo e, se ele estiver incompleto, o motivo."""
        load = self.start_loading()
        if load and not await _finished(load, SEARCH_WAIT_SECONDS) and not self._entries:
            return {}, UpstreamTimeout()
        # Enquanto se atualiza, o catálogo anterior continua valendo.
        return self._entries, self._error

    async def _refresh(self) -> None:
        async with self._open_client() as client:
            # return_exceptions espera todas as chamadas; sem isso, as que sobrassem
            # continuariam usando um cliente HTTP já fechado.
            results = await asyncio.gather(
                self._listing.items(client, "pt"),
                self._listing.items(client, "en"),
                self._game.names(),
                return_exceptions=True,
            )
        errors = []
        for result in results:
            if isinstance(result, ApiError):
                errors.append(result)
                logger.warning("Fonte do catálogo falhou: %s %r", result.type, result.__cause__)
            elif isinstance(result, BaseException):
                raise result

        # Um catálogo anterior completo vale mais que um novo com lacunas.
        if len(errors) < 3 and not (errors and self._entries and not self._error):
            sources = [None if isinstance(result, ApiError) else result for result in results]
            # As fontes devolvem o mesmo objeto enquanto nada muda.
            if [id(source) for source in sources] != [id(source) for source in self._built_from]:
                pt, en, game = sources
                # Fora do laço, que travaria. O catálogo anterior vale até o novo estar inteiro.
                self._entries = await build(_build_entries, pt or {}, en or {}, game or {})
                self._built_from = tuple(sources)
            self._error = errors[0] if errors else None
        elif not self._entries:
            self._error = errors[0]
        ttl = TTL_SECONDS
        if errors:
            ttl = PARTIAL_TTL_SECONDS if self._entries else ERROR_TTL_SECONDS
        self._refresh_at = monotonic() + ttl


async def _finished(load: asyncio.Task[None], seconds: float) -> bool:
    """Espera a carga por um tempo. Desistir, ou ser cancelado, não a interrompe."""
    await asyncio.wait({load}, timeout=max(seconds, 0))
    if load.done():
        # Uma falha inesperada na carga precisa aparecer.
        load.result()
    return load.done()


def _build_entries(
    market_pt: _Market, market_en: _Market, game: dict[int, GameName]
) -> dict[int, Entry]:
    entries: dict[int, Entry] = {}
    # Os nomes em inglês conhecidos de cada nome em português.
    english: defaultdict[str, set[str]] = defaultdict(set)
    for item_id in market_pt.keys() | market_en.keys() | game.keys():
        pt, en, played = market_pt.get(item_id), market_en.get(item_id), game.get(item_id)
        traded = pt or en
        name_en = en.name if en else None
        names = [source.name for source in (pt, played, en) if source and source.name]
        # As fontes quase sempre repetem o nome.
        plain = {text: normalize(text) for text in names}
        name = plain[names[0]]
        if name_en:
            english[name].add(plain[name_en])
        entries[item_id] = Entry(
            SearchItem(
                id=item_id,
                name=names[0],
                nameEn=name_en or names[0],
                iconUrl=market_icon_url(item_id) if traded else played and played.iconUrl,
            ),
            name_en,
            (name, plain[name_en] if name_en else ""),
            frozenset(plain.values()),
            (_CATEGORIES.get(traded.mainCategory) if traded else None)
            or (played and played.category),
            bool(traded),
            (item_id,),
        )

    groups: defaultdict[tuple[str, str], list[int]] = defaultdict(list)
    for item_id, entry in entries.items():
        name, name_en = entry.keys
        known = english[name]
        # Sem o nome em inglês, só dá para juntar quando não há dúvida sobre qual seria.
        groups[name, name_en or (next(iter(known)) if len(known) == 1 else "")].append(item_id)
    for ids in groups.values():
        if len(ids) == 1:
            continue
        group = tuple(sorted(ids, key=lambda item_id: _principal_order(entries[item_id])))
        for item_id in group:
            entry = entries[item_id]
            entries[item_id] = replace(
                entry,
                item=entry.item.model_copy(update={"versions": len(group)}),
                group=group,
            )
    return entries


def _principal_order(entry: Entry) -> tuple[bool, bool, int]:
    """O principal é o negociável, depois o que tem categoria, depois o de menor ID."""
    return (not entry.tradable, entry.category is None, entry.item.id)


def _matches(entries: dict[int, Entry], needle: str) -> list[Entry]:
    """O principal de cada grupo que combina, na ordem de exibição."""
    ranks: dict[int, int] = {}
    for entry in entries.values():
        rank = _rank(entry.terms, needle)
        if rank is not None:
            # O grupo aparece se qualquer registro dele combinar.
            principal = entry.group[0]
            ranks[principal] = min(rank, ranks.get(principal, rank))
    return sorted(
        (entries[item_id] for item_id in ranks),
        key=lambda entry: (ranks[entry.item.id], entry.keys, entry.item.id),
    )


def _rank(terms: frozenset[str], needle: str) -> int | None:
    """Nome exato primeiro, depois os que começam com o texto, depois os demais."""
    if needle in terms:
        return 0
    if any(term.startswith(needle) for term in terms):
        return 1
    return 2 if any(needle in term for term in terms) else None
