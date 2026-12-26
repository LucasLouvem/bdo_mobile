"""Guia BDO API. A Vercel carrega `app` deste arquivo."""

import logging
import re
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Annotated, Any, Literal

import httpx
from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from arsha import TIMEOUT_SECONDS, MarketItem
from catalog import Catalog
from config import allowed_origins, cache_sources, database_url
from errors import (
    HTTP_ERRORS,
    INVALID_PARAMETERS,
    MAX_ICONS,
    MAX_ITEM_ID,
    MAX_QUERY_LENGTH,
    ApiError,
    ErrorResponse,
    InternalError,
    InvalidItemId,
    InvalidRequest,
    TooManyItems,
)
from items import ItemDetails, ItemInfo, ItemVersions
from listing import ALL, CATEGORIES, Category, Listing, Page
from names import SearchItem
from prices import Prices
from recipes import ItemRef, Recipe, Recipes
from sources import Method, SourceGroup, SourcePlaces, Sources
from store import Store
from wiki import Wiki

logger = logging.getLogger("bdo_api")


async def get_http_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        yield client


def open_http_client() -> AbstractAsyncContextManager[httpx.AsyncClient]:
    """O mesmo cliente das rotas, para o que continua depois da resposta."""
    provider = app.dependency_overrides.get(get_http_client, get_http_client)
    return asynccontextmanager(provider)()


store = Store(database_url(), cache_sources())
listing = Listing(store)
catalog = Catalog(listing, open_http_client, store)
wiki = Wiki(store)
item_details = ItemDetails(catalog, wiki)
item_recipes = Recipes(catalog, wiki)
item_sources = Sources(catalog, wiki)
prices = Prices(store)

# Presente na busca quando podem faltar itens, porque uma fonte falhou ou demora.
INCOMPLETE_HEADER = "X-Search-Incomplete"


def parse_ids(
    ids: Annotated[str, Query(description=f"Até {MAX_ICONS} IDs, separados por vírgula.")],
) -> list[int]:
    parts = ids.split(",")
    if len(parts) > MAX_ICONS:
        raise TooManyItems
    valid = all(re.fullmatch(r"[1-9]\d{0,9}", part, re.ASCII) for part in parts)
    if not valid or max(map(int, parts)) > MAX_ITEM_ID:
        raise InvalidItemId
    return [int(part) for part in parts]


ItemId = Annotated[int, Path(ge=1, le=MAX_ITEM_ID)]


class Health(BaseModel):
    status: Literal["ok"] = "ok"


def error_models(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {status: {"model": ErrorResponse} for status in statuses}


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    store.close()


app = FastAPI(
    title="Guia BDO API",
    version="0.1.0",
    responses=error_models(500),
    lifespan=lifespan,
)


# O primeiro da pilha fica mais perto das rotas. Tratado aqui, o erro inesperado ainda
# passa pelo CORS; fora dele, o navegador não consegue ler a resposta.
@app.middleware("http")
async def catch_unexpected_errors(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    try:
        return await call_next(request)
    except Exception as exc:  # noqa: BLE001
        return await handle_error(request, exc)


# Buscas curtas passam de 3 MB sem compressão, perto do limite da Vercel (4,5 MB).
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_methods=["GET"],
    expose_headers=[INCOMPLETE_HEADER],
)


@app.exception_handler(ApiError)
@app.exception_handler(RequestValidationError)
@app.exception_handler(HTTPException)
async def handle_error(request: Request, exc: Exception) -> JSONResponse:
    """Único ponto que transforma uma falha em resposta."""
    error = to_api_error(exc)
    if isinstance(error, InternalError):
        logger.error("%s em %s", error.type, request.url.path, exc_info=exc)
    elif error.status_code >= 500:
        logger.warning("%s em %s: %r", error.type, request.url.path, exc.__cause__)
    return JSONResponse(
        error.to_response().model_dump(), error.status_code, headers=error.headers
    )


def to_api_error(exc: Exception) -> ApiError:
    if isinstance(exc, ApiError):
        return exc
    if isinstance(exc, RequestValidationError):
        parameter = str(exc.errors()[0]["loc"][-1])
        error = INVALID_PARAMETERS.get(parameter, InvalidRequest)()
        error.status_code = 422
        return error
    if isinstance(exc, HTTPException):
        error = HTTP_ERRORS.get(exc.status_code, InvalidRequest)()
        error.status_code = exc.status_code
        error.headers = dict(exc.headers) if exc.headers else None
        return error
    return InternalError()


@app.get("/health")
async def health() -> Health:
    """Indica que a API está no ar. Não consulta a Arsha."""
    return Health()


@app.get("/search", responses=error_models(422, 502, 503, 504))
async def search(
    q: Annotated[str, Query(max_length=MAX_QUERY_LENGTH, pattern=r"\S")],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
    response: Response,
) -> list[SearchItem]:
    """Busca itens do jogo pelo nome em português ou inglês."""
    items, incomplete = await catalog.search(client, q)
    if incomplete:
        response.headers[INCOMPLETE_HEADER] = "true"
    return items


@app.get("/categories")
async def categories() -> list[Category]:
    """Categorias da tela inicial, na ordem de exibição."""
    return CATEGORIES


@app.get("/browse", responses=error_models(422, 502, 503, 504))
async def browse(
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
    category: str = ALL,
    sub: str | None = None,
    offset: Annotated[int, Query(ge=0, le=MAX_ITEM_ID)] = 0,
) -> Page:
    """Itens do mercado em uma categoria, dos mais vendidos aos menos vendidos."""
    return await listing.browse(client, category, sub, offset)


@app.get("/icons", responses=error_models(422))
async def icons(
    ids: Annotated[list[int], Depends(parse_ids)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> dict[int, str]:
    """Imagens de itens fora do mercado. Traz só as encontradas; nunca falha pela fonte."""
    return await item_details.icons(client, ids)


@app.get("/items/{id}", responses=error_models(404, 422, 502, 503, 504))
async def item(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> ItemInfo:
    """Ficha do item, negociável ou não. Não traz preços."""
    return await item_details.get(client, id)


@app.get("/items/{id}/recipes", responses=error_models(404, 422, 502, 503, 504))
async def recipes(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> list[Recipe]:
    """Formas de fabricar o item. Lista vazia só quando a fonte confirma que não há."""
    return await item_recipes.get(client, id)


@app.get("/items/{id}/byproducts", responses=error_models(404, 422, 502, 503, 504))
async def byproducts(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> list[ItemRef]:
    """Itens que podem sair como subproduto ao fabricar este."""
    return await item_recipes.byproducts(client, id)


@app.get("/items/{id}/versions", responses=error_models(404, 422, 502, 503, 504))
async def versions(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
    offset: Annotated[int, Query(ge=0, le=MAX_ITEM_ID)] = 0,
) -> ItemVersions:
    """Outros registros do jogo com os mesmos nomes, em páginas."""
    return await item_details.versions(client, id, offset)


@app.get("/items/{id}/sources", responses=error_models(404, 422, 502, 503, 504))
async def sources(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> list[SourceGroup]:
    """Onde conseguir o item sem fabricar, com os primeiros lugares de cada forma."""
    return await item_sources.get(client, id)


@app.get("/items/{id}/sources/{method}", responses=error_models(404, 422, 502, 503, 504))
async def source_places(
    id: ItemId,
    method: Method,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
    origin: str | None = None,
    offset: Annotated[int, Query(ge=0, le=MAX_ITEM_ID)] = 0,
) -> SourcePlaces:
    """Lugares de uma forma de conseguir o item, em páginas. A coleta exige a origem."""
    return await item_sources.places(client, id, method, origin, offset)


@app.get("/market/{id}", responses=error_models(404, 422, 502, 503, 504))
async def market(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> MarketItem:
    """Consulta um item no mercado central da América do Sul."""
    return await prices.get(client, id)
