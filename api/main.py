"""BDO Companion API. A Vercel carrega `app` deste arquivo."""

import logging
from collections.abc import AsyncIterator
from typing import Annotated, Any, Literal

import httpx
from fastapi import Depends, FastAPI, Path, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from arsha import TIMEOUT_SECONDS, MarketError, MarketItem, fetch_item
from catalog import Catalog, SearchItem
from config import allowed_origins

logger = logging.getLogger("bdo_api")

MAX_ITEM_ID = 2_147_483_647
MAX_QUERY_LENGTH = 100

catalog = Catalog()


class Health(BaseModel):
    status: Literal["ok"] = "ok"


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


app = FastAPI(title="BDO Companion API", version="0.1.0")
# Buscas curtas passam de 3 MB sem compressão, perto do limite da Vercel (4,5 MB).
app.add_middleware(GZipMiddleware, minimum_size=1000)
app.add_middleware(
    CORSMiddleware, allow_origins=allowed_origins(), allow_methods=["GET"]
)


async def get_http_client() -> AsyncIterator[httpx.AsyncClient]:
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS) as client:
        yield client


def error_models(*statuses: int) -> dict[int | str, dict[str, Any]]:
    return {status: {"model": ErrorResponse} for status in statuses}


def error_response(
    status: int, code: str, message: str, headers: dict[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message}}, status, headers=headers
    )


@app.exception_handler(MarketError)
async def handle_market_error(request: Request, exc: MarketError) -> JSONResponse:
    if exc.status >= 500:
        logger.warning("%s em %s: %r", exc.code, request.url.path, exc.__cause__)
    return error_response(exc.status, exc.code, exc.message)


@app.exception_handler(RequestValidationError)
async def handle_validation_error(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    if exc.errors()[0]["loc"][0] == "query":
        return error_response(
            422, "INVALID_QUERY", f"Informe um nome com até {MAX_QUERY_LENGTH} caracteres."
        )
    return error_response(
        422, "INVALID_ITEM_ID", f"O ID deve ser um inteiro entre 1 e {MAX_ITEM_ID}."
    )


@app.exception_handler(HTTPException)
async def handle_http_error(request: Request, exc: HTTPException) -> JSONResponse:
    code, message = {
        404: ("ROUTE_NOT_FOUND", "Rota não encontrada."),
        405: ("METHOD_NOT_ALLOWED", "Método não permitido."),
    }.get(exc.status_code, ("HTTP_ERROR", "Requisição inválida."))
    return error_response(exc.status_code, code, message, exc.headers)


@app.exception_handler(Exception)
async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    return error_response(500, "INTERNAL_ERROR", "Erro interno.")


@app.get("/health")
async def health() -> Health:
    """Indica que a API está no ar. Não consulta a Arsha."""
    return Health()


@app.get("/search", responses=error_models(422, 500, 502, 503, 504))
async def search(
    q: Annotated[str, Query(max_length=MAX_QUERY_LENGTH, pattern=r"\S")],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> list[SearchItem]:
    """Busca itens do jogo pelo nome em português ou inglês."""
    return await catalog.search(client, q)


@app.get("/market/{id}", responses=error_models(404, 422, 500, 502, 503, 504))
async def market(
    id: Annotated[int, Path(ge=1, le=MAX_ITEM_ID)],
    client: Annotated[httpx.AsyncClient, Depends(get_http_client)],
) -> MarketItem:
    """Consulta um item no mercado central da América do Sul."""
    return await fetch_item(client, id)
