"""Cache no PostgreSQL. Usa só o bdo_test local e é pulado, com aviso, sem TEST_DATABASE_URL."""

import asyncio
import json
import os
import subprocess
import sys
import time
import unittest
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

import asyncpg
from no_network import LOCAL
from offline import Sources, start_app

ROOT = Path(__file__).resolve().parents[1]
URL = os.environ.get("TEST_DATABASE_URL", "")
ALL = "arsha,velia,wiki"
HOUR = 3600
DAY = 24 * HOUR
START = datetime(2027, 1, 1, tzinfo=UTC).timestamp()


def test_url(url):
    """Os testes apagam tabelas: só aceita o banco descartável desta máquina."""
    parts = urlsplit(url)
    if parts.hostname not in LOCAL or parts.path != "/bdo_test":
        raise ValueError("TEST_DATABASE_URL precisa apontar para o bdo_test local.")
    return url


def sql(query, *args):
    async def run():
        connection = await asyncpg.connect(test_url(URL), timeout=5)
        try:
            return await connection.fetch(query, *args)
        finally:
            await connection.close()

    return asyncio.run(run())


def migrate(url=URL):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "db/migrate.py")],
        env={"PATH": os.environ["PATH"], "MIGRATION_DATABASE_URL": url},
        capture_output=True, text=True, timeout=20, check=False,
    )


class TestUrlTests(unittest.TestCase):
    def test_refuses_other_databases(self):
        for url in ("", "postgresql://u:s@db.example.com/bdo_test", "postgresql://u:s@127.0.0.1/bdo"):
            with self.subTest(url), self.assertRaises(ValueError) as caught:
                test_url(url)
            self.assertNotIn("u:s", str(caught.exception))


class CacheConfigTests(unittest.TestCase):
    def test_sources(self):
        from config import cache_sources
        for value, expected in (
            (None, set()), ("", set()), (" , ", set()), ("wiki", {"wiki"}),
            (" arsha, velia ,wiki,", {"arsha", "velia", "wiki"}),
        ):
            env = {} if value is None else {"CACHE_SOURCES": value}
            with self.subTest(value), patch.dict(os.environ, env):
                if value is None:
                    os.environ.pop("CACHE_SOURCES", None)
                self.assertEqual(cache_sources(), expected)

    def test_unknown_source_prevents_start(self):
        for value in ("codex", "wiki,Arsha", "wiki;velia"):
            with self.subTest(value), self.assertRaisesRegex(ValueError, "CACHE_SOURCES"):
                start_app(self, Sources(), cache=value)


@unittest.skipUnless(URL, "Sem TEST_DATABASE_URL: os testes do cache no banco não rodaram.")
class DatabaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        sql("DROP TABLE IF EXISTS source_cache, schema_migrations")
        result = migrate()
        if result.returncode:
            raise AssertionError(result.stderr)

    def setUp(self):
        sql("TRUNCATE source_cache")
        self.at = self.enterContext(patch("store.now", return_value=START))
        self.sources = Sources()
        self.sources.arsha = {1: ("Trigo", "Wheat")}
        self.sources.sales = {1: (25, 6, 10)}
        self.sources.velia = {9: {"locale_name": {"pt": "Faca", "us": "Knife"}}}
        self.sources.add_item(5, "Soup", made_by=["5-1"])
        self.sources.add_item(6, "Bread")
        self.sources.add_recipe("5-1", [("urn::item:1", 2)], names={"urn::item:1": "Wheat"})
        self.price(100)
        self.restart()

    def price(self, base):
        self.sources.prices[5] = {
            "name": "X", "id": 5, "sid": 0, "minEnhance": 0, "maxEnhance": 0, "basePrice": base,
            "currentStock": 0, "totalTrades": 0, "priceMin": 1, "priceMax": 200,
            "lastSoldPrice": 0, "lastSoldTime": 0,
        }

    def restart(self, after=0, cache=ALL, url=None):
        """Processo novo: memória vazia, com o mesmo banco. Usa o papel da API."""
        self.at.return_value += after
        self.sources.calls.clear()
        self.client = start_app(
            self, self.sources, cache=cache, database=url or f"{URL}?role=bdo_api"
        )

    def get(self, path, status=200):
        response = self.client.get(path)
        self.assertEqual(response.status_code, status, response.text[:300])
        return response.json()

    def calls(self, part):
        return [path for path in self.sources.calls if part in path]

    def rows(self):
        return {(row["source"], row["resource"]) for row in sql("SELECT * FROM source_cache")}


class ReadOrderTests(DatabaseCase):
    def test_restart_makes_no_new_call(self):
        self.sources.add_sources(5, fishedAt=["Lake"], gatheredAt=["Tree (B)", "Tree (A)", "Ant"])
        paths = ("/items/5", "/items/5/recipes", "/items/5/sources", "/search?q=trigo", "/browse")
        before = [self.get(path) for path in paths]
        self.assertTrue(self.sources.calls)
        self.restart(after=HOUR)
        self.assertEqual([self.get(path) for path in paths], before)
        self.assertEqual(self.sources.calls, [])

    def test_validity_counts_from_the_source_and_not_from_the_restart(self):
        for path, part, hours in (
            ("/items/6", "/items/6", 24), ("/search?q=faca", "items_all", 24),
            ("/browse", "/market", 6),
        ):
            with self.subTest(path):
                sql("TRUNCATE source_cache")
                self.restart()
                self.get(path)
                self.restart(after=hours * HOUR - 60)
                self.get(path)
                self.assertEqual(self.calls(part), [])
                # A memória carregada do banco também vence no prazo original.
                with patch("store.now", return_value=self.at.return_value + 61):
                    ahead = lambda: time.monotonic() + 61
                    with (
                        patch("cache.monotonic", ahead), patch("listing.monotonic", ahead),
                        patch("catalog.monotonic", ahead),
                    ):
                        self.get(path)
                        # O catálogo se atualiza em segundo plano, servindo o anterior.
                        limit = time.monotonic() + 3
                        while not self.calls(part) and time.monotonic() < limit:
                            time.sleep(0.01)
                self.assertTrue(self.calls(part))

    def test_source_down_uses_the_stored_copy(self):
        paths = ("/items/5", "/items/5/recipes", "/search?q=faca", "/browse")
        before = [self.get(path) for path in paths]
        for failure in (503, "timeout"):
            with self.subTest(failure):
                self.sources.down = dict.fromkeys(("arsha", "velia", "items", "recipes"), failure)
                self.restart(after=3 * DAY)
                self.assertEqual([self.get(path) for path in paths], before)
                self.assertTrue(self.sources.calls)

    def test_invalid_answer_uses_the_stored_copy_and_does_not_replace_it(self):
        before = self.get("/items/6")
        self.sources.items["6"] = "{"
        self.restart(after=2 * DAY)
        self.assertEqual(self.get("/items/6"), before)
        self.restart()
        self.assertEqual(self.get("/items/6"), before)

    def test_unreadable_row_is_ignored(self):
        self.get("/items/6")
        sql("UPDATE source_cache SET content = '{\"old\": 1}'")
        self.restart()
        self.assertEqual(self.get("/items/6")["nameEn"], "Bread")
        self.assertEqual(self.calls("/items/6"), ["/api/catalogue/items/6"])

    def test_future_date_is_not_valid(self):
        self.get("/items/6")
        self.restart(after=-DAY)
        self.get("/items/6")
        self.assertTrue(self.calls("/items/6"))


class PriceTests(DatabaseCase):
    def base(self):
        return self.get("/market/5")["enhancements"][0]["basePrice"]

    def test_price_lasts_sixty_seconds(self):
        self.assertEqual(self.base(), 100)
        self.price(150)
        self.restart(after=59)
        self.assertEqual(self.base(), 100)
        self.assertEqual(self.sources.calls, [])
        self.restart(after=1)
        self.assertEqual(self.base(), 150)

    def test_expired_price_is_never_shown(self):
        self.base()
        for failure, status in ((503, 502), ("timeout", 504)):
            self.sources.down["prices"] = failure
            self.restart(after=60)
            self.get("/market/5", status)


class RetentionTests(DatabaseCase):
    def test_29_and_31_days(self):
        self.get("/items/5/recipes")
        opened = {("wiki", "items/5"), ("wiki", "recipes/5-1")}
        self.restart(after=29 * DAY)
        self.get("/items/6")
        self.assertLessEqual(opened, self.rows())
        self.restart(after=2 * DAY)
        # Só ler não limpa nem renova os outros. Gravar limpa.
        self.get("/market/5")
        self.assertFalse(opened & self.rows())
        self.assertIn(("wiki", "items/6"), self.rows())

    def test_opening_renews_even_from_the_database_or_with_the_source_down(self):
        self.get("/items/6")
        self.restart(after=20 * HOUR)
        self.get("/items/6")
        self.assertEqual(self.sources.calls and self.calls("/items/6"), [])
        self.sources.down["items"] = 503
        self.restart(after=29 * DAY)
        self.get("/items/6")
        self.restart(after=29 * DAY)
        self.get("/market/5")
        self.assertIn(("wiki", "items/6"), self.rows())

    def test_opening_from_memory_renews(self):
        self.get("/items/6")
        self.at.return_value += 2 * HOUR
        with patch("cache.monotonic", lambda: time.monotonic() + 2 * HOUR):
            self.get("/items/6")
        [row] = sql("SELECT * FROM source_cache WHERE resource = 'items/6'")
        self.assertEqual(row["last_opened_at"].timestamp(), START + 2 * HOUR)
        self.assertEqual(row["fetched_at"].timestamp(), START)

    def test_list_refresh_does_not_renew_and_keeps_one_row_per_language(self):
        lists = {("arsha", "market/pt"), ("arsha", "market/en"), ("velia", "names/pt"), ("velia", "names/en")}
        self.get("/items/6")
        self.get("/search?q=trigo")
        for _ in range(4):
            self.restart(after=10 * DAY)
            self.get("/search?q=trigo")
        self.assertEqual(self.rows(), lists)

    def test_cleanup_is_limited_per_write(self):
        import store
        old = datetime.fromtimestamp(START - 40 * DAY, UTC)
        sql(
            "INSERT INTO source_cache SELECT 'wiki', 'items/' || n, '{}', $1, $1 "
            "FROM generate_series(1000, 1000 + $2::int) n", old, store.CLEANUP_BATCH + 4,
        )
        self.get("/market/5")
        self.assertEqual(len(self.rows()), 5 + 1)
        self.price(1)
        self.restart(after=60)
        self.get("/market/5")
        self.assertEqual(self.rows(), {("arsha", "price/5")})


class WhatIsStoredTests(DatabaseCase):
    def test_searching_and_browsing_store_no_sheet(self):
        for path in ("/categories", "/browse", "/browse?category=outros", "/search?q=trigo"):
            self.get(path)
        self.assertEqual({source for source, _ in self.rows()}, {"arsha", "velia"})
        self.assertEqual(len(self.rows()), 4)

    def test_failures_are_not_stored(self):
        self.get("/items/77", 404)
        self.get("/market/77", 502)
        self.sources.items["78"] = "<html>"
        self.get("/items/78", 502)
        self.sources.down["items"] = 503
        self.get("/items/6", 502)
        self.assertFalse({row for row in self.rows() if row[0] == "wiki" or "price" in row[1]})

    def test_only_used_fields_are_stored(self):
        self.sources.items["6"] |= {
            "description": "Texto da fonte", "enhancement": {"levels": [{"level": 0, "ap": 3}, {"level": 1, "ap": 4}]},
        }
        self.get("/items/6")
        [row] = sql("SELECT content FROM source_cache WHERE resource = 'items/6'")
        content = json.loads(row["content"])
        self.assertNotIn("Texto da fonte", row["content"])
        self.assertNotIn("usedIn", row["content"])
        self.assertEqual(content["enhancement"], {"levels": [{"level": 0, "ap": 3.0}]})

    def test_empty_and_partial_sources(self):
        for cache, expected in (("", set()), (None, set()), ("wiki", {"wiki"}), ("arsha,velia", {"arsha", "velia"})):
            with self.subTest(cache):
                sql("TRUNCATE source_cache")
                self.restart(cache=cache)
                for path in ("/items/5/recipes", "/market/5", "/search?q=trigo"):
                    self.get(path)
                self.assertEqual({source for source, _ in self.rows()}, expected)

    def test_disabled_source_is_not_read_either(self):
        self.get("/items/6")
        self.restart(cache="arsha")
        self.get("/items/6")
        self.assertTrue(self.calls("/items/6"))


class DatabaseDownTests(DatabaseCase):
    def check(self, **options):
        self.restart(**options)
        with self.assertLogs("bdo_api", "WARNING") as logs:
            self.assertEqual(self.get("/items/6")["nameEn"], "Bread")
            self.get("/items/5/recipes")
            self.assertEqual(len(self.get("/browse")["items"]), 1)
            self.get("/market/5")
        output = "\n".join(logs.output)
        self.assertNotIn("postgresql://", output)
        self.assertNotIn(urlsplit(URL).password, output)
        # O aviso não se repete a cada consulta.
        self.assertEqual(sum("banco" in line for line in logs.output), 1, output)

    def test_wrong_password(self):
        parts = urlsplit(URL)
        self.check(url=f"postgresql://bdo_api:errada@{parts.hostname}:{parts.port}/bdo_test")

    def test_malformed_url(self):
        self.check(url="postgresql://bdo_api:x@127.0.0.1:porta/bdo_test")

    def test_table_missing(self):
        sql("ALTER TABLE source_cache RENAME TO source_cache_off")
        self.addCleanup(sql, "ALTER TABLE source_cache_off RENAME TO source_cache")
        self.check()

    def test_slow_database(self):
        async def hold():
            connection = await asyncpg.connect(URL)
            try:
                async with connection.transaction():
                    await connection.execute("LOCK TABLE source_cache")
                    started = time.monotonic()
                    await asyncio.to_thread(self.check)
                    return time.monotonic() - started
            finally:
                await connection.close()

        with patch("store.TIMEOUT_SECONDS", 0.2):
            self.assertLess(asyncio.run(hold()), 2)

    def test_comes_back(self):
        sql("ALTER TABLE source_cache RENAME TO source_cache_off")
        with self.assertLogs("bdo_api", "WARNING"):
            self.get("/items/6")
        sql("ALTER TABLE source_cache_off RENAME TO source_cache")
        self.get("/market/5")
        self.assertEqual(self.rows(), set())
        with patch("store.monotonic", lambda: time.monotonic() + 60):
            self.get("/items/5")
        self.assertIn(("wiki", "items/5"), self.rows())


class MigrationTests(DatabaseCase):
    def test_repeated(self):
        self.get("/items/6")
        rows = self.rows()
        result = migrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.rows(), rows)
        self.assertEqual(len(sql("SELECT * FROM schema_migrations")), len(list((ROOT / "db/migrations").glob("*.sql"))))

    def test_errors_do_not_expose_the_url(self):
        parts = urlsplit(URL)
        for url in ("", f"postgresql://bdo:segredo@{parts.hostname}:{parts.port}/bdo_test"):
            result = migrate(url)
            self.assertNotEqual(result.returncode, 0)
            self.assertNotIn("segredo", result.stdout + result.stderr)
            self.assertNotIn("Traceback", result.stderr)

    def test_api_role_only_writes_to_the_cache(self):
        privileges = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")
        granted = lambda table: [
            p for p in privileges
            if sql("SELECT has_table_privilege('bdo_api', $1, $2)", table, p)[0][0]
        ]
        self.assertEqual(granted("source_cache"), ["SELECT", "INSERT", "UPDATE", "DELETE"])
        self.assertEqual(granted("schema_migrations"), ["SELECT"])
        self.assertFalse(sql("SELECT has_schema_privilege('bdo_api', 'public', 'CREATE')")[0][0])

    def test_opened_at_has_index(self):
        indexes = [row["indexdef"] for row in sql("SELECT indexdef FROM pg_indexes WHERE tablename = 'source_cache'")]
        self.assertTrue(any("(last_opened_at)" in index for index in indexes), indexes)


if __name__ == "__main__":
    unittest.main()
