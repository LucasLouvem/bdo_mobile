"""Preços da Arsha com cache curto."""

import httpx

from arsha import MarketItem, fetch_item
from cache import Cache
from store import Store

CACHE_SECONDS = 60.0
CACHE_MAX_ITEMS = 1000


class Prices:
    def __init__(self, store: Store) -> None:
        # Um preço vencido não pode aparecer como atual, nem com a Arsha fora.
        self._cache = Cache(store, "arsha", CACHE_SECONDS, CACHE_MAX_ITEMS)

    async def get(self, client: httpx.AsyncClient, item_id: int) -> MarketItem:
        return await self._cache.get(
            f"price/{item_id}", MarketItem, lambda: fetch_item(client, item_id)
        )

    def remaining(self, item_id: int) -> float:
        return self._cache.remaining(f"price/{item_id}")
