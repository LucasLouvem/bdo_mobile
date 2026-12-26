"""Guia BDO API. A Vercel carrega `app` deste arquivo."""

import logging
from collections.abc import AsyncIterator
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from typing import Annotated, Any, Literal

import httpx
from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint

from arsha import TIMEOUT_SECONDS, MarketItem
from catalog import Catalog
from config import allowed_origins, cache_sources, database_url, icons_folder
from errors import (
    HTTP_ERRORS,
    INVALID_PARAMETERS,
    MAX_ITEM_ID,
    MAX_QUERY_LENGTH,
    ApiError,
    ErrorResponse,
    IconNotFound,
    InternalError,
    InvalidRequest,
)
from game import Game
from items import ItemDetails, ItemInfo, ItemVersions
from listing import ALL, CATEGORIES, Category, Listing, Page
from names import SearchItem
from prices import Prices
from recipes import ItemRef, Recipe, Recipes
from sources import Method, SourceGroup, SourcePlaces, Sources
from store import Store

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
game = Game(store, icons_folder())
catalog = Catalog(listing, game, open_http_client)
item_details = ItemDetails(catalog, game)
item_recipes = Recipes(catalog, game)
item_sources = Sources(game)
prices = Prices(store)

# Presente na busca quando podem faltar itens, porque uma fonte falhou ou demora.
INCOMPLETE_HEADER = "X-Search-Incomplete"
# As imagens só mudam com uma nova extração do jogo.
ICON_CACHE = "public, max-age=86400"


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
    response: Response,
) -> list[SearchItem]:
    """Busca itens do jogo pelo nome em português ou inglês."""
    items, incomplete = await catalog.search(q)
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


@app.get("/items/{id}", responses=error_models(404, 422, 502, 503, 504))
async def item(id: ItemId) -> ItemInfo:
    """Ficha do item, negociável ou não. Não traz preços."""
    return await item_details.get(id)


@app.get(
    "/items/{id}/icon",
    response_class=Response,
    responses={200: {"content": {"image/webp": {}}}, **error_models(404, 422, 503)},
)
async def icon(id: ItemId, request: Request) -> Response:
    """Imagem do item, tirada dos arquivos do jogo."""
    path = await game.icon(id) if game.icons else None
    if not path:
        raise IconNotFound
    try:
        # Recusa o que sair da pasta e responde 304 a quem já tem a imagem.
        response = await StaticFiles(directory=game.icons).get_response(path, request.scope)
    except HTTPException as exc:
        raise IconNotFound from exc
    response.headers["Cache-Control"] = ICON_CACHE
    return response


@app.get("/items/{id}/recipes", responses=error_models(404, 422, 503))
async def recipes(id: ItemId) -> list[Recipe]:
    """Formas de fabricar o item. Lista vazia só quando o jogo não tem nenhuma."""
    return await item_recipes.get(id)


@app.get("/items/{id}/byproducts", responses=error_models(404, 422, 503))
async def byproducts(id: ItemId) -> list[ItemRef]:
    """Itens que podem sair como subproduto ao fabricar este."""
    return await item_recipes.byproducts(id)


@app.get("/items/{id}/versions", responses=error_models(404, 422, 502, 503, 504))
async def versions(
    id: ItemId,
    offset: Annotated[int, Query(ge=0, le=MAX_ITEM_ID)] = 0,
) -> ItemVersions:
    """Outros registros do jogo com os mesmos nomes, em páginas."""
    return await item_details.versions(id, offset)


@app.get("/items/{id}/sources", responses=error_models(404, 422, 503))
async def sources(id: ItemId) -> list[SourceGroup]:
    """Onde conseguir o item sem fabricar, com o começo de cada forma."""
    return await item_sources.get(id)


@app.get("/items/{id}/sources/{method}", responses=error_models(404, 422, 503))
async def source_places(
    id: ItemId,
    method: Method,
    offset: Annotated[int, Query(ge=0, le=MAX_ITEM_ID)] = 0,
) -> SourcePlaces:
    """Tudo de uma forma de conseguir o item, em páginas."""
    return await item_sources.places(id, method, offset)


@app.get("/market/{id}", responses=error_models(404, 422, 502, 503, 504))
async def market(
    id: ItemId,
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> MarketItem:
    """Consulta um item no mercado central da América do Sul."""
    return await prices.get(client, id)
