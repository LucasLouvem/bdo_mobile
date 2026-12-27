"""Lista do Mercado Central: a tela de categorias e os nomes usados na busca."""

import asyncio
import logging
from collections import defaultdict
from time import monotonic

import httpx
from pydantic import BaseModel, TypeAdapter, ValidationError

from arsha import ArshaListing, fetch_listing
from building import build
from errors import ApiError, InvalidCategory
from names import SearchItem, market_icon_url, normalize
from store import Store

logger = logging.getLogger("bdo_api")

# A ordem por vendas muda devagar, e a lista tem 1,5 MB por idioma.
TTL_SECONDS = 6 * 3600.0
# Enquanto a fonte falha, a lista anterior continua valendo.
RETRY_SECONDS = 15.0
# Sem lista nenhuma, evita que consultas simultâneas repitam a chamada que acabou de falhar.
ERROR_TTL_SECONDS = 5.0
PAGE_SIZE = 30

ALL = "todos"
OTHERS = "outros"


class Filter(BaseModel):
    key: str
    name: str


class Category(Filter):
    subs: list[Filter]


class Page(BaseModel):
    total: int
    items: list[SearchItem]


# Códigos da Arsha: (mainCategory, subCategory). Sem subCategory, vale para a categoria toda.
type _Codes = list[tuple[int, int | None]]

_CATEGORIES: list[tuple[Filter, _Codes]] = [
    (Filter(key="alquimia", name="Alquimia"), [(35, 1), (35, 2), (35, 3), (45, None)]),
    (Filter(key="culinaria", name="Culinária"), [(35, 4), (35, 5)]),
    (Filter(key="pocoes", name="Poções"), [(35, 6)]),
    (Filter(key="materiais", name="Materiais"), [(25, None)]),
    (Filter(key="aprimoramento", name="Aprimoramento"), [(30, None)]),
    (Filter(key="cristais", name="Cristais"), [(50, None)]),
    (
        Filter(key="equipamentos", name="Equipamentos"),
        [(1, None), (5, None), (10, None), (15, None), (20, None)],
    ),
    (Filter(key="ferramentas", name="Ferramentas"), [(40, None)]),
]
_SUBS: dict[str, list[tuple[Filter, _Codes]]] = {
    "alquimia": [
        (Filter(key="elixires", name="Elixires"), [(35, 1), (35, 2), (35, 3)]),
        (Filter(key="pedras", name="Pedras de alquimia"), [(45, None)]),
    ],
    "materiais": [
        (Filter(key="minerios", name="Minérios e gemas"), [(25, 1)]),
        (Filter(key="madeiras", name="Madeiras e plantas"), [(25, 2)]),
        (Filter(key="sementes", name="Sementes"), [(25, 3)]),
        (Filter(key="frutas", name="Frutas e especiarias"), [(25, 4)]),
        (Filter(key="legumes", name="Legumes"), [(25, 5)]),
        (Filter(key="graos", name="Grãos e farinhas"), [(25, 6)]),
        (Filter(key="peixes", name="Peixes"), [(25, 7)]),
        (Filter(key="carnes", name="Carnes"), [(25, 8)]),
        (Filter(key="couros", name="Couros e penas"), [(25, 9)]),
        (Filter(key="sangue", name="Sangue"), [(25, 10)]),
        (Filter(key="diversos", name="Diversos"), [(25, 11)]),
    ],
    "equipamentos": [
        (Filter(key="principal", name="Arma principal"), [(1, None)]),
        (Filter(key="secundaria", name="Arma secundária"), [(5, None)]),
        (Filter(key="despertada", name="Arma despertada"), [(10, None)]),
        (Filter(key="armaduras", name="Armaduras e roupas"), [(15, None)]),
        (Filter(key="acessorios", name="Acessórios"), [(20, None)]),
    ],
}

CATEGORIES = [
    Category(key=category.key, name=category.name, subs=[f for f, _ in _SUBS.get(category.key, [])])
    for category in (
        Filter(key=ALL, name="Todos"),
        *(category for category, _ in _CATEGORIES),
        Filter(key=OTHERS, name="Outros"),
    )
]
_VALID = {(c.key, sub) for c in CATEGORIES for sub in (None, *(f.key for f in c.subs))}

type _Listing = dict[int, ArshaListing]
# Os itens de cada categoria e subcategoria.
type _Views = dict[tuple[str, str | None], list[SearchItem]]
_listing = TypeAdapter(dict[int, ArshaListing])


class _Source:
    """Lista em um idioma. Uma atualização por vez, e a última lista boa cobre as falhas."""

    def __init__(self, store: Store, lang: str) -> None:
        self._store = store
        self._lang = lang
        self._lock = asyncio.Lock()
        self._items: _Listing = {}
        self._error: ApiError | None = None
        self._refresh_at = 0.0

    async def get(self, client: httpx.AsyncClient) -> _Listing:
        if monotonic() >= self._refresh_at:
            async with self._lock:
                # Outra consulta pode ter atualizado enquanto esta esperava.
                if monotonic() >= self._refresh_at:
                    await self._refresh(client)
        if not self._items and self._error:
            raise self._error.with_traceback(None)
        return self._items

    async def _refresh(self, client: httpx.AsyncClient) -> None:
        resource = f"market/{self._lang}"
        # Com a memória vazia, como ao iniciar, vale o que está no banco.
        if not self._items and (
            stored := await self._store.read("arsha", resource, opened=False)
        ):
            try:
                self._items = _listing.validate_json(stored.content)
            except ValidationError:
                logger.warning("Lista ilegível no cache: %s", resource)
            if self._items and (remaining := stored.remaining(TTL_SECONDS)):
                self._refresh_at = monotonic() + remaining
                return
        try:
            self._items = await fetch_listing(client, self._lang)
            ttl = TTL_SECONDS
            content = _listing.dump_json(self._items, exclude_defaults=True).decode()
            await self._store.write("arsha", resource, content, opened=False)
        except ApiError as exc:
            self._error = exc
            ttl = RETRY_SECONDS if self._items else ERROR_TTL_SECONDS
        self._refresh_at = monotonic() + ttl


class Listing:
    def __init__(self, store: Store) -> None:
        self._pt = _Source(store, "pt")
        self._en = _Source(store, "en")
        self._views: _Views = {}
        self._built_from: tuple[_Listing, _Listing] | None = None
        self._building = asyncio.Lock()

    async def items(self, client: httpx.AsyncClient, lang: str) -> _Listing:
        """A lista em um idioma. O mesmo objeto, enquanto ela não se atualiza."""
        return await (self._pt if lang == "pt" else self._en).get(client)

    async def browse(
        self, client: httpx.AsyncClient, category: str, sub: str | None, offset: int
    ) -> tuple[Page, bool]:
        """A página, e se ela saiu dos dois idiomas."""
        if (category, sub) not in _VALID:
            raise InvalidCategory
        pt, en = await asyncio.gather(
            self._pt.get(client), self._en.get(client), return_exceptions=True
        )
        for result in (pt, en):
            if isinstance(result, BaseException) and not isinstance(result, ApiError):
                raise result
        if isinstance(pt, ApiError) and isinstance(en, ApiError):
            raise pt
        complete = not isinstance(pt, ApiError) and not isinstance(en, ApiError)
        # Um idioma basta para mostrar a lista.
        pt = {} if isinstance(pt, ApiError) else pt
        en = {} if isinstance(en, ApiError) else en
        items = (await self._views_from(pt, en)).get((category, sub), [])
        return Page(total=len(items), items=items[offset : offset + PAGE_SIZE]), complete

    async def _views_from(self, pt: _Listing, en: _Listing) -> _Views:
        # Consultas simultâneas dividem a mesma montagem.
        async with self._building:
            built = self._built_from
            if not built or built[0] is not pt or built[1] is not en:
                self._views = await build(_build_views, pt, en)
                self._built_from = (pt, en)
            return self._views


def _build_views(pt: _Listing, en: _Listing) -> _Views:
    """Cada filtro com os seus itens, dos mais vendidos aos menos vendidos."""
    groups: defaultdict[tuple[str, str] | int, list[int]] = defaultdict(list)
    names: dict[int, tuple[str, str]] = {}
    keys: dict[int, tuple[str, str] | int] = {}
    listing = en | pt
    for item_id, item in listing.items():
        name_en = en[item_id].name if item_id in en else item.name
        names[item_id] = (item.name, name_en)
        # Sem os dois idiomas, não dá para afirmar que são o mesmo nome.
        complete = item_id in pt and item_id in en
        keys[item_id] = (normalize(item.name), normalize(name_en)) if complete else item_id
        groups[keys[item_id]].append(item_id)

    views: defaultdict[tuple[str, str | None], list[SearchItem]] = defaultdict(list)
    seen: set[tuple[tuple[str, str | None], tuple[str, str] | int]] = set()
    for item_id, item in sorted(listing.items(), key=lambda pair: (-pair[1].totalTrades, pair[0])):
        name, name_en = names[item_id]
        row = SearchItem(
            id=item_id,
            name=name,
            nameEn=name_en,
            iconUrl=market_icon_url(item_id),
            versions=len(groups[keys[item_id]]),
        )
        for view in _views_of(item):
            # Uma linha por nome em cada filtro: a do registro mais vendido.
            if (view, keys[item_id]) not in seen:
                seen.add((view, keys[item_id]))
                views[view].append(row)
    return views


def _views_of(item: ArshaListing) -> list[tuple[str, str | None]]:
    code = (item.mainCategory, item.subCategory)
    category = next((c.key for c, codes in _CATEGORIES if _matches(code, codes)), OTHERS)
    if category == OTHERS:
        return [(OTHERS, None)]
    subs = [(category, f.key) for f, codes in _SUBS.get(category, []) if _matches(code, codes)]
    return [(ALL, None), (category, None), *subs]


def _matches(code: tuple[int, int], codes: _Codes) -> bool:
    return (code[0], None) in codes or code in codes
