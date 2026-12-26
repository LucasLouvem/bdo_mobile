"""DEV-014. Imagens de itens fora do mercado, em lote, sem rede."""

from test_item_data import OfflineCase

FISH, WATER = 8201, 9059


class IconTests(OfflineCase):
    def setUp(self):
        super().setUp()
        for item_id in (FISH, WATER):
            self.sources.add_item(item_id, "Item")
            self.sources.items[str(item_id)]["image"] = f"/assets/{item_id}.webp"

    def icons(self, *ids):
        return self.get("/icons?ids=" + ",".join(map(str, ids)))

    def test_images_come_from_the_item_record(self):
        self.assertEqual(self.icons(FISH, WATER), {
            str(i): f"https://bdodb.wiki/assets/{i}.webp" for i in (FISH, WATER)
        })
        self.assertFalse([call for call in self.sources.calls if "catalogue" not in call])

    def test_sheet_and_icons_share_the_same_reading(self):
        self.icons(FISH, FISH)
        self.get(f"/items/{FISH}")
        self.assertEqual(self.sources.calls.count(f"/api/catalogue/items/{FISH}"), 1)

    def test_missing_item_image_or_failure_is_left_out(self):
        self.sources.add_item(1, "Sem imagem")
        self.sources.items["2"] = "não é json"
        self.assertEqual(list(self.icons(1, 2, 3, FISH)), [str(FISH)])

    def test_source_down_is_not_an_error_and_not_cached(self):
        for failure in (503, 429, "timeout"):
            self.sources.down = {"items": failure}
            self.assertEqual(self.icons(FISH), {})
        self.sources.down = {}
        self.assertEqual(len(self.icons(FISH)), 1)

    def test_concurrency_limit(self):
        self.sources.delay = 0.01
        self.icons(*range(1, 21))
        self.assertLessEqual(self.sources.peak, 5)

    def test_invalid_ids(self):
        for ids in ("", "x", "0", "1,,2", "1,2147483648", "-1", ",".join(map(str, range(1, 22)))):
            with self.subTest(ids=ids):
                self.assert_error(f"/icons?ids={ids}", 422, "INVALID_ITEM_ID")
        self.assert_error("/icons", 422, "INVALID_ITEM_ID")
        self.assertEqual(self.sources.calls, [])

    def test_too_many_ids_says_so(self):
        body = self.get("/icons?ids=" + ",".join(map(str, range(1, 22))), 422)
        self.assertEqual(body["type"], "INVALID_ITEM_ID")
        self.assertEqual(body["message"], "A consulta aceita até 20 itens por vez.")
        self.assertEqual(body["action"], "Divida a lista e consulte de novo.")
        self.assertIn("inteiro entre 1", self.get("/icons?ids=0", 422)["message"])
