"""DEV-015. A busca responde com o que houver quando a Velia demora."""

import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from offline import velia
from test_item_data import OfflineCase
from test_slow_catalog import VELIA

HEADER = "x-search-incomplete"
MARKET, OTHER = 9203, 9059


class IncompleteSearchTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.arsha = {MARKET: ("Queijo Gratinado", "Cheese Gratin")}
        self.sources.velia = {
            MARKET: velia("Queijo Gratinado", "Cheese Gratin"), OTHER: velia("Queijo Velho", "Old Cheese"),
        }
        self.sources.stuck = {VELIA}
        for target, seconds in (("SEARCH_WAIT_SECONDS", 0.2), ("VELIA_WAIT_SECONDS", 0.05)):
            self.enterContext(patch(f"catalog.{target}", seconds, create=True))

    def query(self, text):
        response = self.client.get("/search", params={"q": text}, headers={"Origin": "http://x"})
        return response, HEADER in response.headers

    def ids(self, text):
        response, incomplete = self.query(text)
        self.assertEqual(response.status_code, 200, response.text[:200])
        return [item["id"] for item in response.json()], incomplete

    def wait_until_complete(self):
        limit = time.monotonic() + 3
        while self.ids("queijo")[1] and time.monotonic() < limit:
            time.sleep(0.02)

    def test_market_items_first_and_then_everything(self):
        started = time.monotonic()
        self.assertEqual(self.ids("queijo"), ([MARKET], True))
        self.assertLess(time.monotonic() - started, 1)
        # Repetir espera de novo, na mesma carga.
        self.sources.stuck.clear()
        self.assertEqual(self.ids("queijo"), ([MARKET, OTHER], False))
        self.assertEqual(sum("items_all" in call for call in self.sources.calls), 1)

    def test_answers_as_soon_as_the_catalog_arrives(self):
        with patch("catalog.SEARCH_WAIT_SECONDS", 5), ThreadPoolExecutor() as pool:
            search = pool.submit(self.ids, "queijo")
            time.sleep(0.1)
            self.sources.stuck.clear()
            self.assertEqual(search.result(2), ([MARKET, OTHER], False))

    def test_no_match_is_an_error_only_while_incomplete(self):
        response, incomplete = self.query("velho")
        self.assertEqual((response.status_code, response.json()["type"]), (504, "UPSTREAM_TIMEOUT"))
        self.assertFalse(incomplete)
        self.sources.stuck.clear()
        self.wait_until_complete()
        self.assertEqual(self.ids("nada"), ([], False))

    def test_every_source_failing(self):
        self.sources.down = {"arsha": 503}
        self.assertEqual(self.query("queijo")[0].status_code, 504)

    def test_velia_error_is_incomplete_too(self):
        self.sources.stuck.clear()
        self.sources.down = {"velia": 503}
        self.assertEqual(self.ids("queijo"), ([MARKET], True))

    def test_old_complete_catalog_covers_a_slow_refresh(self):
        self.sources.stuck.clear()
        self.assertEqual(self.ids("queijo")[1], False)
        self.sources.stuck = {VELIA}
        with patch("catalog.monotonic", lambda: time.monotonic() + 25 * 3600):
            self.assertEqual(self.ids("queijo"), ([MARKET, OTHER], False))

    def test_sheet_known_only_to_velia_does_not_wait_forever(self):
        self.assert_error("/items/77", 504, "UPSTREAM_TIMEOUT")

    def test_one_long_attempt(self):
        import catalog

        self.assertEqual(catalog.ITEMS_TIMEOUT_SECONDS, 60)
        self.sources.stuck.clear()
        self.sources.down = {"velia": "timeout"}
        self.ids("queijo")
        self.assertEqual(sum("items_all" in call for call in self.sources.calls), 1)
