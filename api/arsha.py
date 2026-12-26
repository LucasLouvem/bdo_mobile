"""Cliente da Arsha API (mercado central, região SA)."""

import asyncio
from datetime import datetime, timezone
from typing import Annotated

import httpx
from pydantic import BaseModel, Field, TypeAdapter, ValidationError

ARSHA_URL = "https://api.arsha.io/v2/sa"
# Limite da chamada inteira. O timeout do httpx vale por fase (conexão, cada
# leitura), então sozinho não limita uma resposta que chega aos poucos.
TIMEOUT_SECONDS = 8.0

NonNegativeInt = Annotated[int, Field(ge=0)]


class MarketError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message


class ArshaEntry(BaseModel):
    """Uma faixa de aprimoramento, no formato devolvido pela Arsha."""

    name: str
    id: int
    sid: NonNegativeInt
    minEnhance: NonNegativeInt
    maxEnhance: NonNegativeInt
    basePrice: NonNegativeInt
    currentStock: NonNegativeInt
    totalTrades: NonNegativeInt
    priceMin: NonNegativeInt
    priceMax: NonNegativeInt
    lastSoldPrice: NonNegativeInt
    lastSoldTime: NonNegativeInt


class ArshaName(BaseModel):
    id: Annotated[int, Field(ge=1)]
    name: str


class Enhancement(BaseModel):
    sid: int
    minEnhance: int
    maxEnhance: int
    basePrice: int
    currentStock: int
    totalTrades: int
    priceMin: int
    priceMax: int
    lastSoldPrice: int | None
    lastSoldAt: datetime | None


class MarketItem(BaseModel):
    id: int
    region: str
    name: str | None
    enhancements: list[Enhancement]


# Itens sem aprimoramento chegam como objeto; os demais, como lista.
_payload = TypeAdapter(ArshaEntry | Annotated[list[ArshaEntry], Field(min_length=1)])
_names = TypeAdapter(Annotated[list[ArshaName], Field(min_length=1)])


async def fetch_item(client: httpx.AsyncClient, item_id: int) -> MarketItem:
    content = await fetch(client, f"{ARSHA_URL}/item", {"id": item_id, "lang": "pt"})
    try:
        payload = _payload.validate_json(content)
        entries = payload if isinstance(payload, list) else [payload]
        if any(entry.id != item_id for entry in entries):
            raise ValueError("ID divergente na resposta da Arsha")
        return _to_item(item_id, entries)
    except (ValidationError, ValueError, OverflowError, OSError) as exc:
        raise invalid_response() from exc


async def fetch_names(client: httpx.AsyncClient, lang: str) -> dict[int, str]:
    """Nomes de todos os itens do mercado em um idioma, sem os que faltam na Arsha."""
    content = await fetch(client, f"{ARSHA_URL}/market", {"lang": lang})
    try:
        entries = _names.validate_json(content)
    except ValidationError as exc:
        raise invalid_response() from exc
    names = {entry.id: clean_name(entry.name) for entry in entries}
    return {item_id: name for item_id, name in names.items() if name}


async def fetch(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, str | int] | None = None,
    timeout: float | None = None,
) -> bytes:
    """GET com limite de tempo total e falhas convertidas em MarketError."""
    limit = timeout or TIMEOUT_SECONDS
    try:
        async with asyncio.timeout(limit):
            response = await client.get(url, params=params, timeout=limit)
    except (TimeoutError, httpx.TimeoutException) as exc:
        raise MarketError(
            504, "UPSTREAM_TIMEOUT", "O mercado demorou demais para responder."
        ) from exc
    except httpx.HTTPError as exc:
        raise MarketError(
            502, "UPSTREAM_UNAVAILABLE", "Não foi possível acessar o mercado."
        ) from exc

    if response.status_code == 429:
        raise MarketError(
            503, "UPSTREAM_RATE_LIMITED", "Muitas consultas ao mercado. Aguarde um pouco."
        )
    if response.status_code != 200:
        raise MarketError(
            502, "UPSTREAM_UNAVAILABLE", "O mercado está indisponível no momento."
        )
    return response.content


def invalid_response() -> MarketError:
    return MarketError(
        502, "UPSTREAM_INVALID_RESPONSE", "O mercado enviou uma resposta inválida."
    )


def clean_name(name: str | None) -> str | None:
    """A Arsha usa "NONAME" quando não tem o nome no idioma pedido."""
    name = (name or "").strip()
    return None if name in ("", "NONAME") else name


def _to_item(item_id: int, entries: list[ArshaEntry]) -> MarketItem:
    # A Arsha responde 200 também para IDs inexistentes (nome "NONAME") e itens
    # não negociáveis; nos dois casos a faixa de preço vem zerada.
    if all(entry.priceMax == 0 for entry in entries):
        raise MarketError(404, "ITEM_NOT_FOUND", "Item não encontrado no mercado.")

    return MarketItem(
        id=item_id,
        region="SA",
        name=clean_name(entries[0].name),
        enhancements=[
            Enhancement(
                **entry.model_dump(exclude={"id", "name", "lastSoldPrice", "lastSoldTime"}),
                lastSoldPrice=entry.lastSoldPrice or None,
                lastSoldAt=(
                    datetime.fromtimestamp(entry.lastSoldTime, timezone.utc)
                    if entry.lastSoldTime
                    else None
                ),
            )
            for entry in sorted(entries, key=lambda entry: entry.sid)
        ],
    )
