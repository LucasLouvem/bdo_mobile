"""Busca por nome: idiomas, ordem e o que ela responde enquanto uma fonte falta."""

import asyncio
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from unittest.mock import patch

import httpx
from offline import Sources
from test_item_data import OfflineCase

HEADER = "x-search-incomplete"
CHEESE, OLD = 9203, 9059


class SearchTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {4001: ("Minério de Ferro", "Iron Ore")}
        for item_id in range(101, 141):
            self.game.add(item_id, f"Arma Azulada {item_id}")
        self.game.add(136, "Elmo Azulado")

    def test_both_languages_ignoring_accents_and_case(self):
        for query in ("Minério de Ferro", "minerio de ferr", "MINÉRIO DE FERR", "Iron Ore", "IRON OR"):
            with self.subTest(query=query):
                self.assertEqual([item["id"] for item in self.search(query)], [4001])

    def test_no_matches(self):
        self.assertEqual(self.search("zzzinexistente"), [])

    def test_every_match_is_returned(self):
        rows = self.search("azul")
        self.assertEqual(len({row["id"] for row in rows}), 40)
        self.assertIn("Elmo Azulado", [row["name"] for row in rows])

    def test_exact_name_first_then_prefix(self):
        for item_id, name in ((1, "Grande Azul"), (2, "Azulejo"), (3, "Azul")):
            self.game.add(item_id, name)
        self.assertEqual([row["id"] for row in self.search("azul")][:2], [3, 2])


class LoadingTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {CHEESE: ("Queijo Gratinado", "Cheese Gratin")}
        self.game.add(CHEESE, "Queijo Gratinado")
        self.game.add(OLD, "Queijo Velho")
        for target, seconds in (("SEARCH_WAIT_SECONDS", 0.2), ("SHEET_WAIT_SECONDS", 0.05)):
            self.enterContext(patch(f"catalog.{target}", seconds))

    def ids(self, text):
        response = self.client.get("/search", params={"q": text})
        self.assertEqual(response.status_code, 200, response.text[:200])
        return [item["id"] for item in response.json()], HEADER in response.headers

    def test_slow_market_does_not_hold_the_sheet_nor_the_recipe(self):
        self.sources.stuck = True
        self.game.add_recipe(OLD, (CHEESE, 1))
        started = time.monotonic()
        self.assertEqual(self.get(f"/items/{OLD}")["name"], "Queijo Velho")
        [recipe] = self.get(f"/items/{OLD}/recipes")
        self.assertEqual(recipe["ingredients"][0]["name"], "Queijo Gratinado")
        self.assertLess(time.monotonic() - started, 1)
        self.sources.stuck = False

    def test_search_answers_as_soon_as_the_catalog_arrives(self):
        self.game.stuck = True
        with patch("catalog.SEARCH_WAIT_SECONDS", 5), ThreadPoolExecutor() as pool:
            search = pool.submit(self.ids, "queijo")
            time.sleep(0.1)
            self.assertFalse(search.done())
            self.game.stuck = False
            self.assertEqual(search.result(2), ([CHEESE, OLD], False))
        self.assertEqual(self.game.name_reads, 1)

    def test_too_slow_is_an_error_and_the_load_goes_on(self):
        self.sources.stuck = True
        self.assert_error("/search?q=queijo", 504, "UPSTREAM_TIMEOUT")
        self.assert_error("/items/77", 504, "UPSTREAM_TIMEOUT")
        self.sources.stuck = False
        self.assertEqual(self.ids("queijo"), ([CHEESE, OLD], False))
        self.assertEqual(self.sources.calls.count("/v2/sa/market"), 2)

    def test_market_down_is_incomplete_and_never_says_there_is_nothing(self):
        self.sources.down = {"arsha": 503}
        self.assertEqual(self.ids("queijo"), ([CHEESE, OLD], True))
        self.assert_error("/search?q=cheese", 502, "UPSTREAM_UNAVAILABLE")

    def test_everything_down(self):
        self.sources.down = {"arsha": 503}
        self.game.down = True
        self.assert_error("/search?q=queijo", 502, "UPSTREAM_UNAVAILABLE")

    def test_complete_catalog_covers_a_failed_refresh(self):
        self.assertEqual(self.ids("queijo")[1], False)
        self.game.down = True
        with patch("catalog.monotonic", lambda: time.monotonic() + 3600):
            self.assertEqual(self.ids("queijo"), ([CHEESE, OLD], False))

    def test_new_import_reaches_the_search_and_an_equal_one_costs_nothing(self):
        import catalog

        self.ids("queijo")
        with patch("catalog._build_entries", wraps=catalog._build_entries) as build:
            with patch("catalog.monotonic", lambda: time.monotonic() + 400):
                self.ids("queijo")
            self.assertEqual((self.game.name_reads, build.call_count), (2, 0))
            self.game.add(5, "Queijo Novo")
            with patch("catalog.monotonic", lambda: time.monotonic() + 800):
                self.assertEqual(self.ids("novo"), ([5], False))


class CancelledLoadTests(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled_request_does_not_cancel_the_load(self):
        from catalog import Catalog
        from listing import Listing
        from store import Store

        sources = Sources()
        sources.game.add(OLD, "Água Mineral")
        sources.arsha = {CHEESE: ("Queijo Gratinado", "Cheese Gratin")}
        sources.stuck = True

        @asynccontextmanager
        async def open_client():
            async with httpx.AsyncClient(transport=httpx.MockTransport(sources)) as client:
                yield client

        catalog = Catalog(Listing(Store()), sources.game, open_client)
        first, second = (asyncio.create_task(catalog.search("agua")) for _ in range(2))
        await asyncio.sleep(0.05)
        first.cancel()
        await asyncio.sleep(0.05)
        self.assertFalse(second.done())
        sources.stuck = False
        self.assertEqual([item.id for item in (await asyncio.wait_for(second, 2))[0]], [OLD])
        self.assertEqual(sources.game.name_reads, 1)
