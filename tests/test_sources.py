"""DEV-013, parte 2. Onde conseguir o item, sem rede."""

from offline import velia
from test_item_data import OfflineCase

ITEM = 7003


class SourceTests(OfflineCase):
    def setUp(self):
        super().setUp()
        self.sources.velia = {
            ITEM: velia("Batata", "Potato"),
            50: velia("Ilha de Iliya", "Iliya Island"),
            51: velia("Prata", "Silver"),
            52: velia("Moeda de Prata", "Silver"),
            53: velia("Adinho", "Adin"),
            54: velia(None, "Finto Farm"),
        }
        self.sources.add_item(ITEM, "Potato")

    def groups(self, *args, **roles):
        if args or roles:
            self.sources.add_sources(ITEM, *args, **roles)
        return [
            (g["method"], g["origin"] and g["origin"]["name"], g["total"], g["places"])
            for g in self.get(f"/items/{ITEM}/sources")
        ]

    def places(self, method, status=200, **params):
        query = "&".join(f"{key}={value}" for key, value in params.items())
        return self.get(f"/items/{ITEM}/sources/{method}?{query}", status)

    def test_nothing(self):
        self.assertEqual(self.groups(related=["Quest"]), [])

    def test_each_method_in_order(self):
        self.assertEqual(
            self.groups(
                ["Fish Net"], vendors=["Adin", "Berhie", "Adin"], gatheredAt=["Potato (Finto Farm)"],
                producedAt=[("131", "Potato Farming")], gatherNodes=[("132", "Mining")],
                fishedAt=["Velia", "Iliya Island / Ross Sea"], foundIn=["Lv. 75 Event Horizon"],
            ),
            [
                ("fishing", None, 2, ["Velia", "Ilha de Iliya / Ross Sea"]),
                ("gathering", "Batata", 1, ["Finto Farm"]),
                ("gathering", "Fish Net", 0, []),
                ("hunting", None, 1, ["Event Horizon · Nível 75"]),
                # Os lugares exigem uma leitura por node, então só vêm a pedido.
                ("nodes", None, 1, []),
                # Nome de NPC é próprio: não se traduz, nem com item de mesmo nome.
                ("vendors", None, 2, ["Adin", "Berhie"]),
            ],
        )
        self.assertFalse([call for call in self.sources.calls if "/nodes/" in call])

    def test_origins_come_from_points_even_without_the_summary(self):
        self.assertEqual(self.groups(gatheredAt=["Potato (Velia)"]), [("gathering", "Batata", 1, ["Velia"])])

    def test_repeats_and_unusual_names(self):
        self.assertEqual(
            self.groups(gatheredAt=[
                "Iron (A)", "Iron (B)", "Iron (A)", "Rock (Desert (North))", "Sem lugar", "", None,
                "Marble (C) extra",
            ]),
            [
                ("gathering", "Iron", 2, ["A", "B"]),
                ("gathering", "Rock", 1, ["Desert (North)"]),
                ("gathering", "Sem lugar", 0, []),
                ("gathering", "Marble (C) extra", 0, []),
            ],
        )

    def test_animals_without_places(self):
        self.assertEqual(
            self.groups(["Wolf", "Boss Wolf"]),
            [("gathering", "Wolf", 0, []), ("gathering", "Boss Wolf", 0, [])],
        )

    def test_ambiguous_name_stays_in_english(self):
        [group] = self.get_after(gatheredAt=["Silver (Velia)"])
        self.assertEqual(group["origin"], {"name": "Silver", "nameEn": "Silver"})

    def get_after(self, **roles):
        self.sources.add_sources(ITEM, **roles)
        return self.get(f"/items/{ITEM}/sources")

    def test_hundreds_of_points_are_paged(self):
        points = [f"{origin} (Place {n:03})" for origin in ("Iron", "Marble") for n in range(255)]
        self.assertEqual(
            [(origin, total, len(places)) for _, origin, total, places in self.groups(gatheredAt=points)],
            [("Iron", 255, 3), ("Marble", 255, 3)],
        )
        seen, offset = [], 0
        while offset is not None:
            page = self.places("gathering", origin="Marble", offset=offset)
            self.assertLessEqual(len(page["places"]), 50)
            seen += page["places"]
            offset = page["nextOffset"]
        self.assertEqual(seen, [f"Place {n:03}" for n in range(255)])
        self.assertEqual(self.places("gathering", origin="Iron", offset=999)["places"], [])

    def test_hunting_zones(self):
        self.sources.velia |= {
            60: velia("Ruínas Cadry", "Cadry Ruins"), 61: velia("Lanterna de Dehkia", "Dehkia's Lantern"),
        }
        zones = [
            "Lv. 64 Cadry Ruins [Dehkia's Lantern]", "Lv. 55 Cadry Ruins", "Lv. 55 Cadry Ruins",
            "Golden Pig Cave", "Lv. 65 Olun's Valley [Dehkia's Lantern II]", "Lv. X Strange",
        ]
        self.assertEqual(self.groups(foundIn=zones), [("hunting", None, 5, [
            "Ruínas Cadry [Lanterna de Dehkia] · Nível 64", "Ruínas Cadry · Nível 55", "Golden Pig Cave",
        ])])
        self.assertEqual(
            self.places("hunting")["places"][3:],
            ["Olun's Valley [Dehkia's Lantern II] · Nível 65", "Lv. X Strange"],
        )
        # Nenhuma zona é lida.
        self.assertFalse([call for call in self.sources.calls if "zones" in call])

    def test_many_zones_are_paged(self):
        self.groups(foundIn=[f"Lv. 60 Zone {n}" for n in range(110)])
        pages = [self.places("hunting", offset=offset) for offset in (0, 50, 100)]
        self.assertEqual([len(p["places"]) for p in pages], [50, 50, 10])
        self.assertEqual([p["nextOffset"] for p in pages], [50, 100, None])

    def test_node_places_on_demand(self):
        nodes = [(str(n), "Mining") for n in range(100, 112)]
        for n, (node, _) in enumerate(nodes):
            self.sources.add_node(node, "Iliya Island" if n < 2 else f"Place {n}")
        self.sources.delay = 0.01
        self.assertEqual(self.groups(producedAt=nodes), [("nodes", None, 12, [])])
        first = self.places("nodes")
        self.assertEqual(first["places"], ["Ilha de Iliya", *[f"Place {n}" for n in range(2, 10)]])
        self.assertEqual((first["total"], first["nextOffset"], first["unnamed"]), (12, 10, 0))
        self.assertLessEqual(self.sources.peak, 5)
        last = self.places("nodes", offset=10)
        self.assertEqual((last["places"], last["nextOffset"]), (["Place 10", "Place 11"], None))

    def test_missing_node_is_counted(self):
        self.sources.add_node("1", "Velia")
        self.sources.add_node("2", None)
        self.groups(producedAt=[("1", "Mining"), ("2", "Mining"), ("3", "Mining")])
        page = self.places("nodes")
        self.assertEqual((page["places"], page["unnamed"]), (["Velia"], 2))

    def test_node_failure_is_isolated_and_not_cached(self):
        self.sources.add_node("1", "Velia")
        self.groups(producedAt=[("1", "Mining")])
        self.sources.down = {"nodes": "timeout"}
        self.assertEqual(self.places("nodes", 504)["type"], "UPSTREAM_TIMEOUT")
        self.assertEqual(self.groups(), [("nodes", None, 1, [])])
        self.sources.down = {}
        self.assertEqual(self.places("nodes")["places"], ["Velia"])

    def test_invalid_requests(self):
        self.groups(gatheredAt=["Iron (A)"])
        self.assertEqual(self.places("magia", 422)["type"], "INVALID_SOURCE")
        self.assertEqual(self.places("gathering", 422, origin="Nada")["type"], "INVALID_SOURCE")
        self.assertEqual(self.places("gathering", 422)["type"], "INVALID_SOURCE")
        self.assertEqual(self.places("fishing", 422, offset=-1)["type"], "INVALID_OFFSET")
        self.assertEqual(self.places("fishing")["places"], [])
        self.assert_error("/items/999/sources", 404, "ITEM_NOT_FOUND")
        self.assert_error("/items/999/sources/nodes", 404, "ITEM_NOT_FOUND")
        self.assert_error("/items/0/sources", 422, "INVALID_ITEM_ID")

    def test_source_failure(self):
        self.sources.down = {"items": 503}
        self.assert_error(f"/items/{ITEM}/sources", 502, "UPSTREAM_UNAVAILABLE")

    def test_description_no_longer_repeats_the_section(self):
        self.sources.items[str(ITEM)]["data"]["vendors"] = {"urns": ["urn::npc:1"]}
        self.groups(["Potato"], vendors=["Adin"])
        self.assertIsNone(self.get(f"/items/{ITEM}")["description"])

    def test_cache_keeps_only_what_is_needed(self):
        import wiki

        relations = [{"role": "gatheredAt", "id": str(n), "key": "x" * 50, "name": f"Iron (P{n % 9})"}
                     for n in range(5000)]
        record = wiki.ItemRecord.model_validate(
            {"id": "1", "name": "x", "slug": "x", "data": {}, "relations": relations}
        )
        self.assertEqual(record.relations, [])
        self.assertEqual(sum(map(len, record.sources.gathering.values())), 9)
