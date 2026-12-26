"""Consultas simultâneas ao mesmo recurso, com ou sem banco."""

import asyncio
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from test_item_data import OfflineCase


class SharedReadTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.add_item(6, "Bread")
        self.sources.delay = 0.1

    def together(self, path, status):
        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(lambda _: self.client.get(path), range(8)))
        self.assertEqual({response.status_code for response in responses}, {status})

    def test_one_call_for_simultaneous_reads(self):
        self.sources.prices[6] = {
            "name": "X", "id": 6, "sid": 0, "minEnhance": 0, "maxEnhance": 0, "basePrice": 1,
            "currentStock": 0, "totalTrades": 0, "priceMin": 1, "priceMax": 2,
            "lastSoldPrice": 0, "lastSoldTime": 0,
        }
        for path, part in (("/items/6", "/items/6"), ("/market/6", "/item")):
            with self.subTest(path):
                self.sources.calls.clear()
                self.together(path, 200)
                self.assertEqual(len([c for c in self.sources.calls if c.endswith(part)]), 1)

    def test_failure_is_shared_but_not_kept(self):
        self.sources.down["prices"] = 503
        self.together("/market/6", 502)
        self.assertEqual(len([c for c in self.sources.calls if c.endswith("/item")]), 1)
        self.client.get("/market/6")
        self.assertEqual(len([c for c in self.sources.calls if c.endswith("/item")]), 2)

    def test_expired_record_covers_a_failure_without_database(self):
        self.assertEqual(self.get("/items/6")["nameEn"], "Bread")
        self.sources.down["items"] = 503
        import time
        with patch("cache.monotonic", lambda: time.monotonic() + 25 * 3600):
            self.assertEqual(self.get("/items/6")["nameEn"], "Bread")
            self.assertEqual(self.get("/items/6")["nameEn"], "Bread")
        # A fonte com falha não é consultada a cada abertura.
        self.assertEqual(len([c for c in self.sources.calls if c.endswith("/items/6")]), 2)


class GivingUpTests(unittest.TestCase):
    def test_who_waits_takes_over_from_who_gave_up(self):
        from cache import Cache
        from store import Store
        from wiki import NodeRecord

        calls = []

        async def fetch():
            calls.append(1)
            await asyncio.sleep(0.05)
            return NodeRecord(id="1")

        async def run():
            cache = Cache(Store(), "wiki", 60, 10)
            first = asyncio.create_task(cache.get("nodes/1", NodeRecord, fetch))
            await asyncio.sleep(0.01)
            second = asyncio.create_task(cache.get("nodes/1", NodeRecord, fetch))
            await asyncio.sleep(0.01)
            first.cancel()
            return await second

        self.assertEqual(asyncio.run(run()).id, "1")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
