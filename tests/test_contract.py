"""QA-001. Contrato HTTP com a Arsha simulada. A fonte real fica no npm run test:live."""

import unittest

from contract import MarketContract
from offline import Sources, start_app


def entry(item_id, sid=0, **over):
    """Formato observado na Arsha em 26/12/2026."""
    return {
        "name": "Pedra Negra", "id": item_id, "sid": sid, "minEnhance": sid, "maxEnhance": sid,
        "basePrice": 129000, "currentStock": 167772, "totalTrades": 1124439382,
        "priceMin": 120000, "priceMax": 300000, "lastSoldPrice": 120000,
        "lastSoldTime": 1798299556, **over,
    }


class ContractTests(MarketContract, unittest.TestCase):
    def setUp(self):
        sources = Sources()
        sources.prices = {
            self.ITEM: [entry(self.ITEM, 1, lastSoldPrice=0, lastSoldTime=0), entry(self.ITEM)],
            # A Arsha responde 200 e zeros para um ID que não existe.
            999999999: entry(999999999, name="NONAME", basePrice=0, priceMin=0, priceMax=0,
                             currentStock=0, totalTrades=0, lastSoldPrice=0, lastSoldTime=0),
        }
        self.client = start_app(self, sources)

    def get(self, path, status):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status)
        self.assertEqual(response.headers["content-type"], "application/json")
        return response.json()
