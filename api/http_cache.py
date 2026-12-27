"""Por quanto tempo o navegador e a CDN podem repetir uma resposta.

O cabeçalho exclusivo da Vercel vale só para a CDN dela e não chega ao navegador. Sem política,
nada é guardado: é o caso dos erros e das respostas incompletas.
"""

from typing import NamedTuple

from starlette.datastructures import MutableHeaders
from starlette.responses import Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

HOUR = 3600
YEAR = 365 * 24 * HOUR
CDN_HEADER = "Vercel-CDN-Cache-Control"


class Policy(NamedTuple):
    browser: str
    cdn: str


# Uma importação nova aparece em até um dia: 11 h, mais 12 h em que a CDN ainda pode entregar a
# resposta antiga enquanto busca a nova, mais 5 min do navegador e 5 min da memória da API.
GAME = Policy("public, max-age=300", f"max-age={11 * HOUR}, stale-while-revalidate={12 * HOUR}")
LISTS = Policy("public, max-age=60", "max-age=300, stale-while-revalidate=300")
# Só para endereço com a versão: uma imagem nova tem outro endereço.
VERSIONED = Policy(f"public, max-age={YEAR}, immutable", f"max-age={YEAR}")


def price(seconds: float) -> Policy | None:
    """O tempo na CDN é o que resta do preço na API, para a soma não passar do prazo dele."""
    if seconds < 1:
        return None
    return Policy("public, max-age=0, must-revalidate", f"max-age={int(seconds)}")


class HttpCache:
    def __init__(self, cdn: bool) -> None:
        self._cdn = cdn

    def allow(self, response: Response, policy: Policy | None) -> None:
        if policy:
            response.headers["Cache-Control"] = policy.browser
            response.headers[CDN_HEADER] = policy.cdn if self._cdn else "no-store"


class CacheHeaders:
    """O que vale para toda resposta. Fica por fora de todos os outros."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers.setdefault("Cache-Control", "no-store")
                headers["X-Content-Type-Options"] = "nosniff"
                # A resposta ao site traz o CORS; a do app, não. A CDN não pode trocar uma pela outra.
                if "origin" not in headers.get("Vary", "").lower():
                    headers.add_vary_header("Origin")
            await send(message)

        await self._app(scope, receive, with_headers if scope["type"] == "http" else send)
