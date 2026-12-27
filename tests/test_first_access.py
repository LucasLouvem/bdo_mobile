"""Primeiro acesso: o trabalho pesado não trava a API.

Cada teste segura uma etapa pesada até outra consulta responder. Se a etapa rodasse no laço da
API, a outra consulta só responderia depois dela. Nada depende da velocidade da máquina.
"""

import asyncio
import gc
import threading
import unicodedata
import unittest
from concurrent.futures import ThreadPoolExecutor
from pkgutil import resolve_name
from unittest.mock import patch

from database import URL
from offline import price, start_app
from test_game_data import GameDataCase
from test_item_data import OfflineCase

# Só se esgota quando o laço está travado.
STUCK_SECONDS = 2


class Held:
    """No lugar de uma função: ela só começa quando o teste solta."""

    def __init__(self, name):
        self.real = resolve_name(name)
        self.started, self.release = threading.Event(), threading.Event()
        self.calls = 0
        self.gave_up = False
        self.patch = patch(name, self)

    def __call__(self, *args, **kwargs):
        self.calls += 1
        self.started.set()
        self.gave_up |= not self.release.wait(STUCK_SECONDS)
        return self.real(*args, **kwargs)


class HeldCase:
    def hold(self, name):
        held = Held(name)
        self.enterContext(held.patch)
        self.addCleanup(held.release.set)
        return held

    def answers_during(self, held, path, *others, copies=1):
        """O que `path` devolve, depois que as outras consultas responderam com ele no meio."""
        with ThreadPoolExecutor() as pool:
            waiting = [pool.submit(self.client.get, path) for _ in range(copies)]
            self.assertTrue(held.started.wait(5))
            during = [self.client.get(other) for other in others]
            held.release.set()
            responses = [future.result() for future in waiting]
        self.assertFalse(held.gave_up, "A etapa travou o laço da API")
        self.assertEqual({r.status_code for r in (*during, *responses)}, {200})
        return [r.json() for r in responses], [r.json() for r in during]


class OfflineFirstAccessTests(HeldCase, OfflineCase):
    def setUp(self):
        super().setUp()
        self.game.add(1, "Trigo Azul")
        self.enterContext(patch("catalog.SHEET_WAIT_SECONDS", 0.05))

    def test_building_the_catalog(self):
        held = self.hold("catalog._build_entries")
        found, (_, sheet) = self.answers_during(held, "/search?q=azul", "/health", "/items/1", copies=4)
        self.assertEqual([[row["id"] for row in rows] for rows in found], [[1]] * 4)
        self.assertEqual(sheet["name"], "Trigo Azul")
        self.assertEqual(held.calls, 1)

    def test_the_previous_catalog_serves_until_the_new_one_is_whole(self):
        self.assertEqual(len(self.search("azul")), 1)
        self.game.add(2, "Milho Azul")
        held = self.hold("catalog._build_entries")
        with (
            patch("catalog.SEARCH_WAIT_SECONDS", 0.05), patch("catalog.monotonic", return_value=10**9),
        ):
            before = self.search("azul")
            self.assertTrue(held.started.is_set())
            self.assertFalse(held.gave_up, "A etapa travou o laço da API")
            self.assertEqual([row["id"] for row in before], [1])
            held.release.set()
        with patch("catalog.monotonic", return_value=2 * 10**9):
            self.assertEqual({row["id"] for row in self.search("azul")}, {1, 2})

    def test_building_the_categories(self):
        held = self.hold("listing._build_views")
        pages, _ = self.answers_during(held, "/browse", "/health", copies=4)
        self.assertEqual(len(pages), 4)
        self.assertEqual(held.calls, 1)

    def test_the_garbage_collector_waits_for_what_is_being_built(self):
        # Ele para tudo enquanto percorre os objetos, e o catálogo tem centenas de milhares.
        for name, path in (("catalog._build_entries", "/search?q=azul"), ("listing._build_views", "/browse")):
            with self.subTest(name):
                seen = []
                real = resolve_name(name)
                with patch(name, side_effect=lambda *args, real=real, seen=seen: (seen.append(gc.isenabled()), real(*args))[1]):
                    self.assertEqual(self.client.get(path).status_code, 200)
                self.assertEqual(seen, [False])
                self.assertTrue(gc.isenabled())

    def test_one_heavy_step_at_a_time(self):
        # Juntas, gastariam a cota de CPU de uma vez, e o servidor congelaria a API inteira.
        from building import build

        async def run():
            release, second = threading.Event(), threading.Event()
            tasks = [asyncio.create_task(build(call)) for call in (lambda: release.wait(5), second.set)]
            await asyncio.sleep(0.1)
            early = second.is_set()
            release.set()
            await asyncio.gather(*tasks)
            return early, second.is_set()

        self.assertEqual(asyncio.run(run()), (False, True))

    def test_the_garbage_collector_returns_after_a_failure(self):
        from building import build

        with self.assertRaises(ZeroDivisionError):
            asyncio.run(build(divmod, 1, 0))
        self.assertTrue(gc.isenabled())

    def test_the_garbage_collector_waits_for_the_last_of_two(self):
        from building import build

        async def run():
            first, last = threading.Event(), threading.Event()
            tasks = [asyncio.create_task(build(event.wait, 5)) for event in (first, last)]
            await asyncio.sleep(0)
            first.set()
            await tasks[0]
            during = gc.isenabled()
            last.set()
            await tasks[1]
            return during, gc.isenabled()

        self.assertEqual(asyncio.run(run()), (False, True))

    def test_reading_the_lists_of_the_market(self):
        held = self.hold("arsha._read_listing")
        self.answers_during(held, "/browse", "/health")

    def test_sorting_the_search(self):
        self.search("azul")
        held = self.hold("catalog._matches")
        self.answers_during(held, "/search?q=azul", "/health")

    def test_names_are_simplified_as_before(self):
        from names import normalize

        def slowly(text):
            decomposed = unicodedata.normalize("NFKD", text.replace("\u2019", "'"))
            plain = "".join(char for char in decomposed if not unicodedata.combining(char))
            return " ".join(plain.casefold().split())

        # \u034f está entre os acentos e não é um; \u0591 é um e está longe deles.
        for text in ("Pão de  Ló", "PEDRA\u00a0ß", "D\u2019Água", "a\u034fb", "a\u0591b", "é\u0301", "한국어", "ﬁm", ""):
            with self.subTest(text):
                self.assertEqual(normalize(text), slowly(text))


class DatabaseFirstAccessTests(HeldCase, GameDataCase):
    def test_opening_the_names_does_not_spend_the_time_of_the_database(self):
        self.enterContext(patch("catalog.SHEET_WAIT_SECONDS", 0.05))
        # Uma conexão só: aberta durante a leitura, ela faltaria às outras consultas.
        self.enterContext(patch("store.MAX_CONNECTIONS", 1))
        self.start()
        held = self.hold("game._unpack_names")
        [found], (sheet, _, _) = self.answers_during(
            held, "/search?q=trigo", "/items/1", "/items/1/sources", "/items/2/recipes"
        )
        self.assertEqual([row["id"] for row in found], [1])
        self.assertEqual(sheet["name"], "Trigo Azul")

    def test_damaged_names_are_still_a_game_failure(self):
        self.start()
        with patch("game._unpack_names", side_effect=EOFError):
            response = self.get("/search?q=azul")
        self.assertEqual(response.headers["x-search-incomplete"], "true")

    def test_a_price_is_not_a_heavy_step(self):
        # A cada preço, o lixo do momento sairia da conta do coletor e nunca seria recolhido.
        self.assertEqual(self.run_import().returncode, 0)
        self.sources.prices[2] = price(2)
        self.client = start_app(self, self.sources, cache="arsha", database=f"{URL}?role=bdo_api")
        with patch("building.gc.freeze", side_effect=AssertionError):
            self.get("/market/2")


if __name__ == "__main__":
    unittest.main()
