"""Contrato contra a Arsha real, com duas consultas. Só a pedido: npm run test:live."""

import json
import os
import unittest
from urllib.error import HTTPError
from urllib.request import urlopen

from contract import MarketContract

BASE = os.environ["BDO_API_URL"].rstrip("/")


class LiveContract(MarketContract, unittest.TestCase):
    ITEM = int(os.getenv("BDO_ITEM_ID", "16001"))

    def get(self, path, status):
        try:
            response = urlopen(BASE + path, timeout=15)
        except HTTPError as error:
            response = error
        with response:
            self.assertEqual(response.status, status)
            self.assertEqual(response.headers.get_content_type(), "application/json")
            body = json.load(response)
            print(path, response.status, body)
            return body
