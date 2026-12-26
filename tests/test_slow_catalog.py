"""DEV-013, parte 1. A Velia travada só pode atrasar a busca."""

import asyncio
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx
from offline import Sources, velia
from test_item_data import OfflineCase

VELIA = "raw.githubusercontent.com"
MEAL, CHEESE, WATER, EXTRA = 9601, 9203, 9059, 9602


class SlowVeliaTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {CHEESE: ("Queijo Gratinado", "Cheese Gratin")}
        self.sources.velia = {
            CHEESE: velia("Queijo Gratinado", "Cheese Gratin"),
            WATER: velia("Água Mineral", "Mineral Water"),
            MEAL: velia("Refeição de Balenos", "Balenos Meal"),
        }
        self.sources.add_item(MEAL, "Balenos Meal", ["9601-0"], ["9602-0"])
        names = {f"urn::item:{WATER}": "Mineral Water", f"urn::item:{EXTRA}": "Extra Meal"}
        inputs = [(f"urn::item:{CHEESE}", 1), (f"urn::item:{WATER}", 2)]
        self.sources.add_recipe("9601-0", inputs, names=names)
        self.sources.add_recipe("9602-0", inputs, names=names, byproductOf=f"urn::item:{MEAL}")
        self.sources.stuck = {VELIA}
        for target, seconds in (("recipes.DEADLINE_SECONDS", 1.5), ("catalog.VELIA_WAIT_SECONDS", 0.1)):
            self.enterContext(patch(target, seconds, create=True))

    def ingredients(self):
        [recipe] = self.get(f"/items/{MEAL}/recipes")
        return [i["name"] for i in recipe["ingredients"]]

    def wait_for(self, name, read):
        self.sources.stuck.clear()
        limit = time.monotonic() + 3
        while (found := read()) != name and time.monotonic() < limit:
            time.sleep(0.02)
        self.assertEqual(found, name)

    def test_recipe_uses_market_names_and_then_the_complete_ones(self):
        self.assertEqual(self.ingredients(), ["Queijo Gratinado", "Mineral Water"])
        self.wait_for(["Queijo Gratinado", "Água Mineral"], self.ingredients)
        self.assertEqual(self.sources.calls.count(
            "/andreivreja/veliainn-market-resources/main/data/items_all.json"), 1)

    def test_byproducts(self):
        self.assertEqual([i["name"] for i in self.get(f"/items/{MEAL}/byproducts")], ["Extra Meal"])

    def test_sheet(self):
        self.assertEqual(self.get(f"/items/{MEAL}")["name"], "Balenos Meal")
        self.wait_for("Refeição de Balenos", lambda: self.get(f"/items/{MEAL}")["name"])

    def test_curated_sheet(self):
        self.assertEqual(self.get("/items/695127")["name"], "Adaga Tuvala")

    def test_later_requests_do_not_wait_again(self):
        self.ingredients()
        started = time.monotonic()
        with patch("catalog.VELIA_WAIT_SECONDS", 0.1):
            for _ in range(5):
                self.ingredients()
        self.assertLess(time.monotonic() - started, 0.4)

    def test_arsha_down_too(self):
        self.sources.down = {"arsha": 503}
        self.assertEqual(self.ingredients()[1], "Mineral Water")

    def test_sheet_without_any_other_source_waits_for_the_catalog(self):
        # Só a Velia conhece o item: sem ela, não dá para dizer que ele não existe.
        self.sources.velia[77] = velia("Só Velia", "Velia Only")
        with ThreadPoolExecutor() as pool:
            sheet = pool.submit(self.get, "/items/77")
            time.sleep(0.4)
            self.assertFalse(sheet.done())
            self.sources.stuck.clear()
            self.assertEqual(sheet.result(3)["name"], "Só Velia")

    def test_search_still_waits_for_the_complete_catalog(self):
        with ThreadPoolExecutor() as pool:
            search = pool.submit(self.search, "agua")
            self.ingredients()
            self.assertFalse(search.done())
            self.sources.stuck.clear()
            self.assertEqual([item["id"] for item in search.result(3)], [WATER])


class CancelledLoadTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_request_does_not_cancel_the_load(self):
        from catalog import Catalog
        from listing import Listing
        from store import Store

        sources = Sources()
        sources.velia = {WATER: velia("Água Mineral", "Mineral Water")}
        sources.arsha = {CHEESE: ("Queijo Gratinado", "Cheese Gratin")}
        sources.stuck = {VELIA}

        @asynccontextmanager
        async def open_client():
            async with httpx.AsyncClient(transport=httpx.MockTransport(sources)) as client:
                yield client

        catalog = Catalog(Listing(Store()), open_client, Store())
        client = await self.enterAsyncContext(open_client())
        first, second = (asyncio.create_task(catalog.search(client, "agua")) for _ in range(2))
        await asyncio.sleep(0.05)
        first.cancel()
        await asyncio.sleep(0.05)
        self.assertFalse(second.done())
        sources.stuck.clear()
        self.assertEqual([item.id for item in (await asyncio.wait_for(second, 2))[0]], [WATER])
        self.assertEqual(sum(call.endswith("items_all.json") for call in sources.calls), 1)
