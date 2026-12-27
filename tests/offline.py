"""Arsha e dados do jogo simulados. Qualquer endereço não previsto falha o teste."""

import asyncio
import os
import runpy
import sys
from datetime import date
from pathlib import Path
from unittest.mock import patch

import httpx
import no_network  # noqa: F401 - bloqueia a rede ao ser importado
from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"
if str(API) not in sys.path:
    sys.path.insert(0, str(API))

import game
from errors import GameDataUnavailable
from game import (
    GameInput,
    GameItem,
    GameName,
    GameRecipe,
    GameRecipes,
    GameSources,
    GameUses,
)

PATCH = date(2026, 12, 24)


class FakeGame:
    """Os dados do jogo, sem banco. A leitura real é testada em test_game_data.py."""

    def __init__(self):
        self.records = {}
        self.made = []
        self.places = {}
        self.down = False
        # Enquanto verdadeiro, a lista de nomes não chega.
        self.stuck = False
        self.name_reads = 0
        self._names = None

    def add(self, item_id, name=None, icon=False, **fields):
        self.records[item_id] = GameItem(
            id=item_id, name=name, iconUrl=f"/items/{item_id}/icon" if icon else None,
            patch=PATCH, **fields,
        )
        self._names = None

    def add_recipe(self, output, *inputs, kind="COOK", **fields):
        """Cada ingrediente é (id, quantidade) ou (id, quantidade, aprimoramento)."""
        self.made.append(GameRecipe(
            id=len(self.made), output_id=output, type=kind,
            inputs=[GameInput(**dict(zip(("id", "count", "level"), i, strict=False))) for i in inputs],
            **fields,
        ))

    async def names(self):
        self.name_reads += 1
        while self.stuck:
            await asyncio.sleep(0.005)
        self._check()
        if self._names is None:
            self._names = {i: name for i, name in self._all_names().items() if name.name}
        return self._names

    async def patch(self):
        self._check()
        return date(2026, 12, 24)

    async def items(self, item_ids):
        self._check()
        return {i: self.records[i] for i in item_ids if i in self.records}

    async def recipes(self, item_id):
        return self._citing(item_id, "output_id")

    async def byproducts(self, item_id):
        return self._citing(item_id, "byproduct_of")

    async def uses(self, item_id, offset, limit):
        """Sempre vazio: a consulta é testada no banco, em test_uses.py."""
        self._check()
        return GameUses(0, [], {}) if item_id in self.records else None

    async def sources(self, item_id):
        self._check()
        return GameSources(**self.places.get(item_id, {})) if item_id in self.records else None

    async def image(self, item_id, known):
        self._check()

    def _check(self):
        if self.down:
            raise GameDataUnavailable

    def _all_names(self):
        return {i: GameName(r.name, r.iconUrl, r.category) for i, r in self.records.items()}

    def _citing(self, item_id, field):
        self._check()
        if item_id not in self.records:
            return None
        found = [recipe for recipe in self.made if getattr(recipe, field) == item_id]
        return GameRecipes(found, self._all_names())


class Sources:
    """Estado das fontes. `down` guarda o que falha na Arsha e como: status HTTP ou "timeout"."""

    def __init__(self):
        # Nulo, os dados do jogo vêm do banco.
        self.game = FakeGame()
        # Nomes em português e em inglês, por ID.
        self.arsha = {}
        # Categoria, subcategoria e total de vendas, por ID.
        self.sales = {}
        self.prices = {}
        self.down = {}
        self.calls = []
        self.delay = 0
        # Enquanto verdadeiro, a Arsha não responde.
        self.stuck = False

    async def __call__(self, request):
        await asyncio.sleep(self.delay)
        while self.stuck:
            await asyncio.sleep(0.005)
        return self.respond(request)

    def respond(self, request):
        url = request.url
        self.calls.append(url.path)
        if request.method != "GET":
            raise AssertionError(f"Método inesperado: {request.method}")
        if url.host == "api.arsha.io" and url.path.endswith("/market"):
            index = ("pt", "en").index(url.params["lang"])
            keys = ("mainCategory", "subCategory", "totalTrades")
            body = [
                {"id": i, "name": names[index], **dict(zip(keys, self.sales.get(i, ()), strict=False))}
                for i, names in self.arsha.items()
            ]
            source = f"arsha-{url.params['lang']}"
            return self.reply(source if source in self.down else "arsha", request, body)
        if url.host == "api.arsha.io" and url.path.endswith("/item"):
            return self.reply("prices", request, self.prices.get(int(url.params["id"])))
        raise AssertionError(f"Requisição externa inesperada: {url}")

    def reply(self, source, request, body):
        failure = self.down.get(source)
        if failure == "timeout":
            raise httpx.ReadTimeout("Timeout simulado", request=request)
        if failure:
            return httpx.Response(failure)
        if body is None:
            return httpx.Response(404, text="<html>")
        return httpx.Response(200, text=body) if isinstance(body, str) else httpx.Response(200, json=body)


def price(item_id, base=1, **fields):
    """Uma faixa de preço no formato da Arsha."""
    zeros = dict.fromkeys(("sid", "minEnhance", "maxEnhance", "currentStock", "totalTrades",
                           "lastSoldPrice", "lastSoldTime"), 0)
    return {"name": "X", "id": item_id, **zeros, "basePrice": base, "priceMin": 1, "priceMax": 200, **fields}


def start_app(test, sources, cache=None, database=None, cdn=None, docs=None):
    """Aplicação real, com caches novos, ligada às fontes simuladas. Sem banco por padrão."""
    values = {"CACHE_SOURCES": cache, "DATABASE_URL": database, "CDN_CACHE": cdn, "API_DOCS": docs}
    real = game.Game
    with (
        patch.object(sys, "path", [str(API), *sys.path]), patch.dict(os.environ),
        patch("game.Game", lambda *args: sources.game or real(*args)),
    ):
        for name, value in values.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = str(value)
        module = runpy.run_path(str(API / "main.py"))

    async def offline_client():
        async with httpx.AsyncClient(transport=httpx.MockTransport(sources)) as client:
            yield client

    module["app"].dependency_overrides[module["get_http_client"]] = offline_client
    return test.enterContext(TestClient(module["app"]))
