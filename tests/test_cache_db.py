"""Cache no PostgreSQL. Usa só o bdo_test local e é pulado, com aviso, sem TEST_DATABASE_URL."""

import asyncio
import gzip
import os
import time
import unittest
from datetime import UTC, datetime
from unittest.mock import patch
from urllib.parse import urlsplit

import asyncpg
from database import ROOT, URL, migrate, recreate, sql, test_url
from offline import Sources, price, start_app

ALL = "arsha"
HOUR = 3600
DAY = 24 * HOUR
START = datetime(2027, 1, 1, tzinfo=UTC).timestamp()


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
            (None, set()), ("", set()), (" , ", set()), (" arsha ,", {"arsha"}),
        ):
            env = {} if value is None else {"CACHE_SOURCES": value}
            with self.subTest(value), patch.dict(os.environ, env):
                if value is None:
                    os.environ.pop("CACHE_SOURCES", None)
                self.assertEqual(cache_sources(), expected)

    def test_unknown_source_prevents_start(self):
        for value in ("codex", "arsha,outra", "Arsha", "arsha;outra"):
            with self.subTest(value), self.assertRaisesRegex(ValueError, "CACHE_SOURCES"):
                start_app(self, Sources(), cache=value)


@unittest.skipUnless(URL, "Sem TEST_DATABASE_URL: os testes do cache no banco não rodaram.")
class DatabaseCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        recreate()

    def setUp(self):
        sql("TRUNCATE source_cache")
        self.at = self.enterContext(patch("store.now", return_value=START))
        self.sources = Sources()
        self.sources.arsha = {1: ("Trigo", "Wheat")}
        self.sources.sales = {1: (25, 6, 10)}
        self.sources.arsha[9] = ("Faca", "Knife")
        self.price(100)
        self.restart()

    def price(self, base):
        for item_id in (5, 6):
            self.sources.prices[item_id] = price(item_id, base)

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
        paths = ("/market/5", "/search?q=trigo", "/browse")
        before = [self.get(path) for path in paths]
        self.assertTrue(self.sources.calls)
        self.restart(after=30)
        self.assertEqual([self.get(path) for path in paths], before)
        self.assertEqual(self.sources.calls, [])

    def test_validity_counts_from_the_source_and_not_from_the_restart(self):
        self.get("/browse")
        self.restart(after=6 * HOUR - 60)
        self.get("/browse")
        self.assertEqual(self.sources.calls, [])
        # A memória carregada do banco também vence no prazo original.
        with (
            patch("store.now", return_value=self.at.return_value + 61),
            patch("listing.monotonic", lambda: time.monotonic() + 61),
        ):
            self.get("/browse")
        self.assertTrue(self.calls("/market"))

    def test_source_down_uses_the_stored_lists(self):
        paths = ("/search?q=faca", "/browse")
        before = [self.get(path) for path in paths]
        for failure in (503, "timeout"):
            with self.subTest(failure):
                self.sources.down["arsha"] = failure
                self.restart(after=3 * DAY)
                self.assertEqual([self.get(path) for path in paths], before)
                self.assertTrue(self.sources.calls)

    def test_unreadable_row_is_ignored(self):
        for content in (gzip.compress(b'{"old": 1}'), b"x", gzip.compress(b"[]")[:12], b""):
            with self.subTest(content):
                self.restart()
                self.get("/market/6")
                self.get("/browse")
                sql("UPDATE source_cache SET content = $1", content)
                self.restart()
                self.get("/market/6")
                self.assertEqual(self.get("/browse")["total"], 1)
                self.assertTrue(self.calls("/item") and self.calls("/market"))
                # Um registro ruim não é o banco fora do ar: o novo já foi guardado.
                self.restart()
                self.get("/market/6")
                self.assertEqual(self.sources.calls, [])

    def test_lists_are_compressed(self):
        self.sources.arsha |= {i: (f"Trigo {i}", f"Wheat {i}") for i in range(100, 400)}
        self.get("/browse")
        [row] = sql("SELECT content FROM source_cache WHERE resource = 'market/pt'")
        content = gzip.decompress(row["content"])
        self.assertIn(b"Trigo 399", content)
        self.assertLess(len(row["content"]), len(content) / 4)

    def test_future_date_is_not_valid(self):
        self.get("/market/6")
        self.restart(after=-DAY)
        self.get("/market/6")
        self.assertTrue(self.calls("/item"))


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
        self.get("/market/5")
        self.restart(after=29 * DAY)
        self.get("/market/6")
        self.assertIn(("arsha", "price/5"), self.rows())
        self.restart(after=2 * DAY)
        self.get("/market/6")
        self.assertEqual(self.rows(), {("arsha", "price/6")})

    def test_lists_have_one_row_per_language_and_no_retention(self):
        for _ in range(5):
            self.get("/search?q=trigo")
            self.restart(after=10 * DAY)
        self.get("/market/5")
        self.assertEqual(self.rows(), {("arsha", "market/pt"), ("arsha", "market/en"), ("arsha", "price/5")})

    def test_cleanup_is_limited_per_write(self):
        import store
        old = datetime.fromtimestamp(START - 40 * DAY, UTC)
        sql(
            "INSERT INTO source_cache (source, resource, fetched_at, last_opened_at, content) SELECT 'arsha', 'price/' || n, $1, $1, '' "
            "FROM generate_series(1000, 1000 + $2::int) n", old, store.CLEANUP_BATCH + 4,
        )
        self.get("/market/5")
        self.assertEqual(len(self.rows()), 5 + 1)
        self.restart(after=60)
        self.get("/market/5")
        self.assertEqual(self.rows(), {("arsha", "price/5")})


class WhatIsStoredTests(DatabaseCase):
    def test_failures_are_not_stored(self):
        self.get("/market/77", 502)
        self.sources.down["prices"] = 503
        self.get("/market/6", 502)
        self.assertEqual(self.rows(), set())

    def test_without_the_source_nothing_is_stored_or_read(self):
        self.get("/market/6")
        for cache in ("", None):
            with self.subTest(cache):
                self.restart(cache=cache)
                for path in ("/market/5", "/market/6", "/search?q=trigo"):
                    self.get(path)
                self.assertTrue(self.calls("/item"))
                self.assertEqual(self.rows(), {("arsha", "price/6")})


class DatabaseDownTests(DatabaseCase):
    def check(self, **options):
        self.restart(**options)
        with self.assertLogs("bdo_api", "WARNING") as logs:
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
            self.get("/market/6")
        sql("ALTER TABLE source_cache_off RENAME TO source_cache")
        self.get("/market/5")
        self.assertEqual(self.rows(), set())
        with (
            patch("store.monotonic", lambda: time.monotonic() + 61),
            patch("cache.monotonic", lambda: time.monotonic() + 61),
        ):
            self.get("/market/5")
        self.assertIn(("arsha", "price/5"), self.rows())


class MigrationTests(DatabaseCase):
    def test_repeated(self):
        self.get("/market/6")
        rows = self.rows()
        result = migrate()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.rows(), rows)
        self.assertEqual(len(sql("SELECT * FROM schema_migrations")), len(list((ROOT / "db/migrations").glob("*.sql"))))

    def test_only_removed_sources_leave_the_cache(self):
        [migration] = (ROOT / "db/migrations").glob("0003_*.sql")
        cleanup = migration.read_text(encoding="utf-8").split(";")[0]
        sources = [f"{first}{rest}" for first, rest in (("wi", "ki"), ("ve", "lia"), ("ar", "sha"))]
        for source in sources:
            sql("INSERT INTO source_cache (source, resource, content, fetched_at) VALUES ($1, 'x', '', now())", source)
        sql(cleanup)
        self.assertEqual({source for source, _ in self.rows()}, {"arsha"})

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
