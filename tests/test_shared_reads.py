"""Consultas simultâneas ao mesmo recurso, com ou sem banco."""

import asyncio
import unittest
from concurrent.futures import ThreadPoolExecutor

from offline import price
from pydantic import BaseModel
from test_item_data import OfflineCase


class SharedReadTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.prices[6] = price(6)
        self.sources.delay = 0.1

    def together(self, status):
        with ThreadPoolExecutor(8) as pool:
            responses = list(pool.map(lambda _: self.client.get("/market/6"), range(8)))
        self.assertEqual({response.status_code for response in responses}, {status})

    def test_one_call_for_simultaneous_reads(self):
        self.together(200)
        self.assertEqual(self.sources.calls, ["/v2/sa/item"])

    def test_failure_is_shared_but_not_kept(self):
        self.sources.down["prices"] = 503
        self.together(502)
        self.assertEqual(len(self.sources.calls), 1)
        self.client.get("/market/6")
        self.assertEqual(len(self.sources.calls), 2)


class GivingUpTests(unittest.TestCase):
    def test_who_waits_takes_over_from_who_gave_up(self):
        from cache import Cache
        from store import Store

        class Record(BaseModel):
            id: str

        calls = []

        async def fetch():
            calls.append(1)
            await asyncio.sleep(0.05)
            return Record(id="1")

        async def run():
            cache = Cache(Store(), "arsha", 60, 10)
            first = asyncio.create_task(cache.get("price/1", Record, fetch))
            await asyncio.sleep(0.01)
            second = asyncio.create_task(cache.get("price/1", Record, fetch))
            await asyncio.sleep(0.01)
            first.cancel()
            return await second

        self.assertEqual(asyncio.run(run()).id, "1")
        self.assertEqual(len(calls), 2)


if __name__ == "__main__":
    unittest.main()
