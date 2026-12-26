"""Banco dormindo, suspenso ou preso: a API responde no prazo do app, e o mercado segue sem ele."""

import os
import subprocess
import sys
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit, urlunsplit

from database import URL
from offline import price, start_app
from test_game_data import GameDataCase

# Prazos do app, em segundos: ficha e busca, e preço.
APP_SHEET, APP_PRICE = 25, 12


class SleepingCase(GameDataCase):
    def setUp(self):
        super().setUp()
        self.sources.prices[2] = price(2)
        self.sources.sales = {2: (35, 4, 10)}
        parts = urlsplit(URL)
        self.proxy = subprocess.Popen(
            [sys.executable, "-B", str(Path(__file__).with_name("slow_database.py")),
             parts.hostname, str(parts.port or 5432)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.stop)
        port = self.proxy.stdout.readline().strip()
        login = parts.netloc.rpartition("@")[0]
        self.url = urlunsplit(parts._replace(netloc=f"{login}@127.0.0.1:{port}", query="role=bdo_api"))
        self.assertEqual(self.run_import().returncode, 0)
        # O bloqueio da rede só libera o banco de teste: agora ele é o intermediário.
        self.enterContext(patch.dict(os.environ, {"TEST_DATABASE_URL": self.url}))
        self.client = start_app(self, self.sources, cache="arsha", database=self.url)

    def stop(self):
        self.proxy.stdin.close()
        self.proxy.wait(5)
        self.proxy.stdout.close()

    def mode(self, *words):
        print(*words, file=self.proxy.stdin, flush=True)
        self.assertEqual(self.proxy.stdout.readline(), "ok\n")

    def timed(self, path, limit, status=200):
        started = time.monotonic()
        response = self.get(path, status)
        self.assertLess(time.monotonic() - started, limit, path)
        return response


class SleepingTests(SleepingCase):
    def test_database_that_does_not_answer(self):
        for mode in ("hang", "refuse"):
            with self.subTest(mode):
                self.mode(mode)
                self.client = start_app(self, self.sources, cache="arsha", database=self.url)
                self.timed("/health", 0.5)
                self.assertEqual(self.timed("/market/2", APP_PRICE / 2).json()["id"], 2)
                self.assertEqual(self.timed("/browse", APP_SHEET / 2).json()["total"], 1)
                paths = ("/items/1", "/items/1/recipes", "/items/1/uses", "/items/1/sources", "/items/2/icon", "/game")
                with ThreadPoolExecutor() as pool:
                    answers = list(pool.map(lambda path: self.timed(path, APP_SHEET / 2, 503), paths))
                for path, body in zip(paths, answers, strict=True):
                    self.assertEqual(body.json()["type"], "GAME_DATA_UNAVAILABLE", path)
                    self.assertEqual(body.headers["cache-control"], "no-store")
                search = self.timed("/search?q=azul", APP_SHEET - 5)
                self.assertEqual([row["id"] for row in search.json()], [2])
                self.assertEqual(search.headers["x-search-incomplete"], "true")

    def test_recovers_without_a_restart(self):
        self.mode("refuse")
        self.get("/items/1", 503)
        self.mode("pass")
        self.assertEqual(self.get("/items/1").json()["name"], "Trigo Azul")

    def test_waking_up_is_not_an_error(self):
        # O Neon diz acordar em algumas centenas de milissegundos.
        self.mode("delay", "0.8")
        self.assertEqual(self.get("/items/1").json()["name"], "Trigo Azul")

    def test_cache_waits_for_the_database_to_wake_up(self):
        self.get("/browse")
        self.mode("delay", "1.2")
        self.client = start_app(self, self.sources, cache="arsha", database=self.url)
        self.sources.calls.clear()
        self.assertEqual(self.get("/browse").json()["total"], 1)
        self.assertEqual(self.sources.calls, [], "Voltou à Arsha com a lista guardada no banco")

    def test_connection_lost_while_the_server_was_paused(self):
        with patch("store.IDLE_SECONDS", 0.3):
            self.client = start_app(self, self.sources, cache="arsha", database=self.url)
            self.get("/items/1")
            self.mode("freeze")
            time.sleep(0.5)
            self.timed("/items/1", 2)

    def test_health_never_opens_a_connection(self):
        with patch("store.asyncpg.create_pool", side_effect=AssertionError):
            self.get("/health")


if __name__ == "__main__":
    unittest.main()
