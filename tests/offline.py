"""Fontes externas simuladas. Qualquer endereço não previsto falha o teste."""

import asyncio
import os
import runpy
import sys
from pathlib import Path
from unittest.mock import patch

import httpx
import no_network  # noqa: F401 - bloqueia a rede ao ser importado
from fastapi.testclient import TestClient

API = Path(__file__).resolve().parents[1] / "api"
if str(API) not in sys.path:
    sys.path.insert(0, str(API))


def velia(pt=None, us=None, category=None):
    entry = {"locale_name": {"pt": pt, "us": us}}
    return entry if category is None else {**entry, "category_primary": category}


def wiki_item(item_id, name, made_by=(), byproducts=(), **data):
    return {
        "id": str(item_id), "name": name, "slug": name.lower().replace(" ", "-"),
        "data": data,
        "relations": [{"id": recipe, "kind": "recipes", "role": "madeBy"} for recipe in made_by]
        + [{"id": recipe, "kind": "recipes", "role": "byproductRecipes"} for recipe in byproducts]
        + [{"id": "1-0", "kind": "recipes", "role": "usedIn"}],
    }


def wiki_recipe(recipe_id, inputs, kind="HEAT", names=None, **data):
    output = recipe_id.split("-")[0]
    return {
        "id": recipe_id,
        "data": {
            "type": kind, "output": f"urn::item:{output}",
            "inputs": [{"count": count, "item": ref} for ref, count in inputs], **data,
        },
        "relations": [
            {"key": key, "kind": "items", "role": role, "name": name}
            for key, name in (names or {}).items()
            for role in ("ingredient", "output", "byproductOf")
        ],
    }


class Sources:
    """Estado das fontes. `down` guarda as que falham e como: status HTTP ou "timeout"."""

    def __init__(self):
        self.arsha = {}
        # Categoria, subcategoria e total de vendas, por ID.
        self.sales = {}
        self.velia = {}
        self.items = {}
        self.recipes = {}
        self.nodes = {}
        self.prices = {}
        self.down = {}
        self.calls = []
        # Só a bdodb.wiki tem limite de pedidos simultâneos; Arsha e Velia não entram na conta.
        self.active = self.peak = 0
        self.delay = 0
        # Hosts que não respondem enquanto estiverem aqui.
        self.stuck = set()

    async def __call__(self, request):
        wiki = request.url.host == "bdodb.wiki"
        self.active += wiki
        self.peak = max(self.peak, self.active)
        try:
            await asyncio.sleep(self.delay)
            while request.url.host in self.stuck:
                await asyncio.sleep(0.005)
            return self.respond(request)
        finally:
            self.active -= wiki

    def respond(self, request):
        url = request.url
        self.calls.append(url.path)
        if request.method != "GET":
            raise AssertionError(f"Método inesperado: {request.method}")
        if url.host == "raw.githubusercontent.com":
            body = {str(i): {"id": i, **entry} for i, entry in self.velia.items()}
            return self.reply("velia", request, body)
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
        if url.host == "bdodb.wiki":
            kind, record_id = url.path.removeprefix("/api/catalogue/").split("/")
            return self.reply(kind, request, getattr(self, kind).get(record_id))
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

    def add_item(self, *args, **data):
        record = wiki_item(*args, **data)
        self.items[record["id"]] = record

    def add_sources(self, item_id, gathered_from=(), **roles):
        """Relações de obtenção: papel e nomes, ou (id, nome) nos nodes."""
        record = self.items[str(item_id)]
        record["data"]["gatheredFrom"] = list(gathered_from)
        for role, names in roles.items():
            for n, name in enumerate(names):
                key, name = name if isinstance(name, tuple) else (f"{role}-{n}", name)
                record["relations"].append({"id": key, "role": role, "name": name})

    def add_node(self, node_id, place):
        relations = [{"id": "1", "role": "links", "name": "Outro lugar"}]
        if place:
            relations.append({"id": "2", "role": "managerNode", "name": place})
        self.nodes[node_id] = {"id": node_id, "name": "Mining", "relations": relations}

    def add_recipe(self, *args, **data):
        record = wiki_recipe(*args, **data)
        self.recipes[record["id"]] = record


def start_app(test, sources, cache=None, database=None):
    """Aplicação real, com caches novos, ligada às fontes simuladas. Sem banco por padrão."""
    values = {"CACHE_SOURCES": cache, "DATABASE_URL": database}
    with patch.object(sys, "path", [str(API), *sys.path]), patch.dict(os.environ):
        for name, value in values.items():
            os.environ.pop(name, None)
            if value is not None:
                os.environ[name] = value
        module = runpy.run_path(str(API / "main.py"))

    async def offline_client():
        async with httpx.AsyncClient(transport=httpx.MockTransport(sources)) as client:
            yield client

    module["app"].dependency_overrides[module["get_http_client"]] = offline_client
    return test.enterContext(TestClient(module["app"]))
