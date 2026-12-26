"""Como conseguir: coleta, nodes e NPCs, na ordem do jogo."""

from test_item_data import OfflineCase

ITEM = 4001


class SourceTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.game.add(ITEM, "Minério")

    def set(self, **places):
        self.game.places[ITEM] = places

    def test_groups(self):
        self.set(gathering=["Ferro", "Arenito", "Basalto", "Mármore"], vendors=["Ana · Vila"])
        self.assertEqual(self.get(f"/items/{ITEM}/sources"), [
            {"method": "gathering", "total": 4, "places": ["Ferro", "Arenito", "Basalto"]},
            {"method": "vendors", "total": 1, "places": ["Ana · Vila"]},
        ])

    def test_item_without_sources_and_unknown_item(self):
        self.assertEqual(self.get(f"/items/{ITEM}/sources"), [])
        self.assert_error("/items/999/sources", 404, "ITEM_NOT_FOUND")
        self.assert_error("/items/999/sources/nodes", 404, "ITEM_NOT_FOUND")

    def test_pages(self):
        self.set(nodes=[f"Lugar {n}" for n in range(120)])
        pages = [self.get(f"/items/{ITEM}/sources/nodes?offset={n}") for n in (0, 50, 100)]
        self.assertEqual([page["nextOffset"] for page in pages], [50, 100, None])
        self.assertEqual({page["total"] for page in pages}, {120})
        self.assertEqual([place for page in pages for place in page["places"]], self.game.places[ITEM]["nodes"])
        self.assertEqual(self.get(f"/items/{ITEM}/sources/vendors"), {"total": 0, "places": [], "nextOffset": None})

    def test_only_what_the_game_has(self):
        for method in ("fishing", "hunting", "nada"):
            with self.subTest(method=method):
                self.assert_error(f"/items/{ITEM}/sources/{method}", 422, "INVALID_SOURCE")
