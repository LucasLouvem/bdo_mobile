"""O que o navegador e a CDN podem guardar, e por quanto tempo."""

import re
import unittest
from unittest.mock import patch

from offline import Sources, price, start_app

CDN = "vercel-cdn-cache-control"
DAY = 86400
GAME = ("/items/2", "/items/2/uses", "/items/2/recipes", "/items/2/byproducts", "/items/2/versions", "/items/2/sources",
        "/items/2/sources/nodes", "/categories")


def seconds(header, name):
    found = re.search(rf"(?:^|[ ,]){name}=(\d+)", header)
    return int(found[1]) if found else 0


class HttpCacheCase(unittest.TestCase):
    def setUp(self):
        self.sources = Sources()
        self.sources.game.add(2, "Pão Azul", weight=1)
        self.sources.game.places[2] = {"nodes": ["Vila"]}
        self.sources.arsha = {2: ("Pão Azul", "Blue Bread")}
        self.sources.sales = {2: (35, 4, 10)}
        self.sources.prices[2] = price(2)
        self.start()

    def start(self, **options):
        self.client = start_app(self, self.sources, **options)

    def headers(self, path, status=200, **headers):
        response = self.client.get(path, headers=headers)
        self.assertEqual(response.status_code, status, response.text[:200])
        return response.headers

    def not_kept(self, path, status=200):
        headers = self.headers(path, status)
        self.assertEqual(headers["cache-control"], "no-store", path)
        self.assertNotIn(CDN, headers, path)


class TimesTests(HttpCacheCase):
    def test_game_data_is_renewed_within_a_day(self):
        self.headers("/search?q=azul")
        for path in GAME:
            with self.subTest(path):
                headers = self.headers(path)
                cdn, browser = headers[CDN], headers["cache-control"]
                fresh, stale = seconds(cdn, "max-age"), seconds(cdn, "stale-while-revalidate")
                self.assertGreater(fresh, DAY / 3)
                # Com a memória da API e a do navegador, uma importação nova ainda aparece em um dia.
                self.assertLessEqual(fresh + stale + seconds(browser, "max-age") + 300, DAY)
                # O navegador também obedeceria ao stale-while-revalidate.
                self.assertNotIn("stale", browser)

    def test_lists_and_search_last_minutes(self):
        for path in ("/browse", "/search?q=azul"):
            with self.subTest(path):
                headers = self.headers(path)
                total = seconds(headers[CDN], "max-age") + seconds(headers[CDN], "stale-while-revalidate")
                self.assertTrue(60 <= total <= 900, headers[CDN])
                self.assertLessEqual(seconds(headers["cache-control"], "max-age"), 60)

    def test_price_never_passes_sixty_seconds(self):
        with patch("cache.monotonic", return_value=1000.0) as clock:
            self.assertEqual(self.headers("/market/2")[CDN], "max-age=60")
            # O que a API já guardou por 45 segundos só pode durar mais 15 na CDN.
            clock.return_value = 1045.5
            headers = self.headers("/market/2")
            self.assertEqual(headers[CDN], "max-age=14")
            self.assertEqual(headers["cache-control"], "public, max-age=0, must-revalidate")
            clock.return_value = 1059.5
            self.not_kept("/market/2")


class NotKeptTests(HttpCacheCase):
    def test_errors_and_health(self):
        self.not_kept("/health")
        for path, status in (("/items/99", 404), ("/items/x", 422), ("/market/99", 502), ("/nada", 404),
                             ("/browse?category=nada", 422), ("/search?q=", 422)):
            with self.subTest(path):
                self.not_kept(path, status)

    def test_unexpected_error(self):
        with patch.object(type(self.sources.game), "recipes", side_effect=RuntimeError), self.assertLogs("bdo_api", "ERROR"):
            self.not_kept("/items/2/recipes", 500)

    def test_incomplete_search_and_list(self):
        self.sources.down["arsha-en"] = 503
        self.start()
        with self.assertLogs("bdo_api", "WARNING"):
            self.not_kept("/search?q=azul")
        self.not_kept("/browse")
        self.assertEqual(len(self.client.get("/browse").json()["items"]), 1)

    def test_sheet_with_a_missing_part(self):
        """Sem o mercado falta o nome em inglês; sem o jogo, quase tudo. Nada disso pode durar um dia."""
        self.sources.down["arsha"] = 503
        self.start()
        with self.assertLogs("bdo_api", "WARNING"):
            self.not_kept("/items/2")
        for path in ("/items/2/recipes", "/items/2/uses", "/items/2/byproducts", "/items/2/versions"):
            with self.subTest(path):
                self.not_kept(path)
        self.sources.down.clear()
        self.start()
        self.headers("/search?q=azul")
        self.sources.game.down = True
        self.not_kept("/items/2")
        self.not_kept("/items/2/versions")

    def test_market_still_loading(self):
        self.sources.stuck = True
        self.start()
        with patch("catalog.SHEET_WAIT_SECONDS", 0.01):
            self.not_kept("/items/2")
        self.sources.stuck = False


class SwitchTests(HttpCacheCase):
    def test_cdn_can_be_turned_off(self):
        self.start(cdn="off")
        self.headers("/search?q=azul")
        for path in (*GAME, "/browse", "/search?q=azul", "/market/2"):
            with self.subTest(path):
                self.assertEqual(self.headers(path)[CDN], "no-store")

    def test_values(self):
        self.start(cdn="on")
        self.assertIn("max-age", self.headers("/categories")[CDN])
        for value in ("", "OFF", "false", "0"):
            with self.subTest(value), self.assertRaisesRegex(ValueError, "CDN_CACHE"):
                self.start(cdn=value)


class OriginTests(HttpCacheCase):
    def test_app_and_site_do_not_share_a_response(self):
        """A resposta ao app não traz o CORS. Guardada para os dois, o site não conseguiria ler."""
        with patch.dict("os.environ", BDO_ALLOWED_ORIGINS="https://site.example.org"):
            self.start()
        for headers in ({}, {"Origin": "https://site.example.org"}, {"Origin": "https://outro.example.org"}):
            for path, status in (("/categories", 200), ("/items/99", 404)):
                with self.subTest(headers=headers, path=path):
                    vary = self.headers(path, status, **headers)["vary"].lower().split(", ")
                    self.assertEqual(vary.count("origin"), 1)
