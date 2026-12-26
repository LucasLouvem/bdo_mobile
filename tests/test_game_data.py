"""Leitura dos dados do jogo no banco e as imagens. Tudo inventado, pelo importador de verdade."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit

from database import URL, recreate, sql
from offline import Sources, start_app
from test_game_import import TABLES, CommandCase, item

IMAGE = b"RIFF\x04\x00\x00\x00WEBP" + bytes(2000)


@unittest.skipUnless(URL, "Sem TEST_DATABASE_URL: a leitura dos dados do jogo não foi testada.")
class GameDataCase(CommandCase):
    @classmethod
    def setUpClass(cls):
        recreate()

    def setUp(self):
        super().setUp()
        sql(f"TRUNCATE {', '.join(TABLES)}")
        self.sources = Sources()
        self.sources.game = None
        self.sources.arsha = {2: ("Pão Azul", "Blue Bread")}
        self.add_icon("comida/pao 1.webp")
        self.data["asset_redirects"] = {
            "urn::item:1": "icons/sumiu.webp", "urn::item:2": "icons/comida/pao 1.webp",
            "urn::npc:70": "icons/../npc.png",
        }

    def add_icon(self, path, content=IMAGE):
        file = self.game / "icons" / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(content)

    def start(self, url=None, imported=True, game_dir=True):
        if imported:
            result = self.run_import()
            self.assertEqual(result.returncode, 0, result.stderr)
        self.client = start_app(
            self, self.sources, database=url or f"{URL}?role=bdo_api", game_dir=self.game if game_dir else None,
        )

    def get(self, path, status=200, params=None, **headers):
        response = self.client.get(path, params=params, headers=headers)
        self.assertEqual(response.status_code, status, response.text[:300])
        return response


class ReadTests(GameDataCase):
    def test_every_part_of_the_sheet(self):
        self.start()
        dagger = self.get("/items/3").json()
        self.assertEqual((dagger["name"], dagger["classes"], dagger["hasByproducts"]), ("Adaga Azul", ["Caçadora"], True))
        self.assertEqual(dagger["stats"], {
            "PA": "4–6", "Peso": "0,1 LT", "Durabilidade": "100", "Aprimoramento": "até +20"})
        self.assertEqual(dagger["source"], "Dados do jogo na SA, patch de 24/12/2026")
        bread = self.get("/items/2").json()
        self.assertEqual((bread["nameEn"], bread["grade"], bread["description"]), ("Blue Bread", 2, "Bom.\nEfeito"))
        self.assertEqual(bread["effects"], ["HP Máximo +5", "Duração de 1 s"])
        self.assertEqual(self.get("/items/4").json()["name"], "Item sem nome")
        self.get("/items/99", 404)

    def test_recipes(self):
        self.start()
        first, unknown = self.get("/items/2/recipes").json()
        self.assertEqual(
            [(i["id"], i["name"], i["quantity"], i["level"]) for i in first["ingredients"]],
            [(1, "Trigo Azul", 3, None), (3, "Adaga Azul", 1, 5)],
        )
        self.assertEqual([i["quantity"] for i in unknown["ingredients"]], [None, None])
        self.assertEqual((unknown["type"], unknown["station"]), ("HOUSE", "Oficina"))
        self.assertEqual(self.get("/items/1/recipes").json()[0]["byproductOf"]["name"], "Adaga Azul")
        self.assertEqual([i["name"] for i in self.get("/items/3/byproducts").json()], ["Trigo Azul"])
        self.get("/items/99/recipes", 404)

    def test_sources_keep_the_order_and_name_the_place(self):
        self.data["world"]["nodes"][1]["products"]["urns"].append("urn::item:3")
        self.start()
        self.assertEqual(self.get("/items/1/sources").json(), [
            {"method": "gathering", "total": 1, "places": ["Moita"]},
            {"method": "nodes", "total": 1, "places": ["Fazenda Azul"]},
            {"method": "vendors", "total": 2, "places": ["Beto", "Ana"]},
        ])
        # Dois pontos no mesmo lugar são um lugar só.
        self.assertEqual(self.get("/items/3/sources").json()[0]["total"], 1)
        self.data["npcs"][1]["spawns"] = [{"regionName": "Porto"}]
        self.start()
        self.assertEqual(self.get("/items/1/sources/vendors").json()["places"], ["Beto · Porto", "Ana"])

    def test_search_and_market_category(self):
        self.data["items"].append(item(5, "Sela Azul", marketCategory="Animal"))
        self.data["items"].append(item(6, "Espada Azul", category="MainWeapon"))
        self.start()
        found = self.get("/search?q=azul").json()
        self.assertEqual({row["id"] for row in found}, {1, 2, 3, 5, 6})
        self.assertEqual(self.get("/items/5").json()["category"], "Montaria")
        self.assertEqual(self.get("/items/6").json()["category"], "Arma principal")

    def test_new_import_is_noticed(self):
        self.start()
        self.get("/search?q=azul")
        self.data["items"][0]["name"] = "Trigo Roxo"
        self.assertEqual(self.run_import().returncode, 0)
        self.assertEqual(self.get("/items/1/recipes").status_code, 200)
        with patch("catalog.TTL_SECONDS", 0), patch("catalog.monotonic", return_value=10**9):
            self.assertEqual([row["id"] for row in self.get("/search?q=roxo").json()], [1])


class SearchToIngredientTests(GameDataCase):
    """Da busca ao ingrediente do ingrediente: o caminho do app, sempre pelo ID."""

    PATHS = ("", "/recipes", "/sources", "/byproducts", "/versions")

    def setUp(self):
        super().setUp()
        # Um ingrediente com o mesmo nome do item negociável, que é o principal do grupo.
        self.data["items"].append(item(8, "Pão Azul"))
        self.data["recipes"][0]["inputs"][0]["item"] = "urn::item:8"
        self.start()

    def test_portuguese_and_english_lead_to_the_same_item(self):
        for query in ("Pão Azul", "pao az", "Blue Bread", "BLUE BR"):
            with self.subTest(query):
                [row] = self.get("/search", params={"q": query}).json()
                self.assertEqual((row["id"], row["name"], row["nameEn"]), (2, "Pão Azul", "Blue Bread"))
                self.assertEqual(self.get(f"/items/{row['id']}").json()["description"], "Bom.\nEfeito")

    def test_each_ingredient_opens_its_own_record(self):
        seen, queue = {}, [2]
        while queue:
            item_id = queue.pop()
            if item_id in seen:
                continue
            seen[item_id] = self.get(f"/items/{item_id}").json()["name"]
            for path in self.PATHS:
                self.get(f"/items/{item_id}{path}")
            for recipe in self.get(f"/items/{item_id}/recipes").json():
                for used in recipe["ingredients"]:
                    self.assertEqual(self.get(f"/items/{used['id']}").json()["id"], used["id"])
                    queue.append(used["id"])
        # O de mesmo nome não vira o principal do grupo, e o sem nome também abre.
        self.assertIn(8, seen)
        self.assertEqual(seen[8], "Pão Azul")


class InternalRecordTests(GameDataCase):
    """Registros que o jogo guarda, mas que não são itens."""

    def setUp(self):
        super().setUp()
        self.data["items"] += [
            item(5, "Pão Azul", icon="a/00000000_know_icon.dds", description="Provê conhecimento."),
            item(6, "Pão Azul", ghost=True),
            item(7, "Pão Azul"),
            item(8, "Vila Azul", icon="a/00000000_know_icon.dds"),
        ]
        self.start()

    def test_only_real_items_are_other_versions(self):
        self.assertEqual(self.get("/items/2").json()["versions"], 2)
        page = self.get("/items/2/versions").json()
        self.assertEqual((page["total"], [v["id"] for v in page["versions"]]), (1, [7]))

    def test_search_leaves_them_out(self):
        rows = {row["id"]: row["versions"] for row in self.get("/search?q=azul").json()}
        self.assertEqual(rows, {1: 1, 2: 2, 3: 1})

    def test_direct_link_still_opens(self):
        for item_id in (5, 6, 8):
            with self.subTest(item_id):
                self.assertEqual(self.get(f"/items/{item_id}").json()["versions"], 1)
                self.assertEqual(self.get(f"/items/{item_id}/versions").json(), {"total": 0, "versions": []})
        self.get("/items/99/versions", 404)

    def test_traded_item_is_never_hidden(self):
        self.sources.arsha[6] = ("Pão Raro", "Rare Bread")
        self.start(imported=False)
        self.assertEqual([row["id"] for row in self.get("/search?q=rare").json()], [6])


class UnavailableTests(GameDataCase):
    def check(self):
        with self.assertLogs("bdo_api", "WARNING") as logs:
            for path in ("/items/2/recipes", "/items/2/sources", "/items/99"):
                self.assertEqual(self.get(path, 503).json()["type"], "GAME_DATA_UNAVAILABLE")
            self.assertEqual(self.get("/items/2").json()["nameEn"], "Blue Bread")
            self.assertEqual([row["id"] for row in self.get("/search?q=bread").json()], [2])
        output = "\n".join(logs.output)
        self.assertNotIn("postgresql://", output)
        self.assertNotIn(urlsplit(URL).password, output)

    def test_nothing_imported(self):
        self.start(imported=False)
        self.check()
        # Importar basta: a próxima consulta já encontra os dados.
        self.assertEqual(self.run_import().returncode, 0)
        self.assertEqual(len(self.get("/items/2/recipes").json()), 2)

    def test_without_the_tables(self):
        sql("ALTER TABLE game_import RENAME TO outra")
        try:
            self.start(imported=False)
            self.check()
        finally:
            sql("ALTER TABLE outra RENAME TO game_import")

    def test_database_problems(self):
        parts = urlsplit(URL)
        for url in (f"postgresql://bdo_api:errada@{parts.hostname}:{parts.port}/bdo_test",
                    "postgresql://bdo_api:x@127.0.0.1:porta/bdo_test"):
            with self.subTest(url):
                self.start(url, imported=False)
                self.check()

    def test_no_database(self):
        self.client = start_app(self, self.sources)
        self.check()

    def test_cache_failure_does_not_stop_the_game_data(self):
        self.start()
        sql("ALTER TABLE source_cache RENAME TO source_cache_off")
        try:
            self.client = start_app(
                self, self.sources, cache="arsha", database=f"{URL}?role=bdo_api", game_dir=self.game,
            )
            self.assertEqual(len(self.get("/items/2/recipes").json()), 2)
            self.assertEqual(len(self.get("/items/2/recipes").json()), 2)
        finally:
            sql("ALTER TABLE source_cache_off RENAME TO source_cache")


class IconTests(GameDataCase):
    def test_image_and_http_cache(self):
        self.start()
        self.assertEqual(self.get("/items/2").json()["iconUrl"], "/items/2/icon")
        image = self.get("/items/2/icon")
        self.assertEqual((image.content, image.headers["content-type"]), (IMAGE, "image/webp"))
        self.assertEqual(image.headers["cache-control"], "public, max-age=86400")
        again = self.get("/items/2/icon", 304, **{"If-None-Match": image.headers["etag"]})
        self.assertEqual(again.content, b"")

    def test_item_without_image(self):
        self.start()
        for item_id in (1, 3, 99):
            with self.subTest(item_id):
                error = self.get(f"/items/{item_id}/icon", 404).json()
                self.assertEqual((error["type"], error["message"]), ("ITEM_NOT_FOUND", "Este item não tem imagem."))
        self.assertIsNone(self.get("/items/1").json()["iconUrl"], "o arquivo citado não existe")

    def test_without_the_folder(self):
        self.start(game_dir=False)
        self.get("/items/2/icon", 404)
        self.assertTrue(self.get("/items/2").json()["iconUrl"].startswith("https://"))

    def test_file_removed_after_the_import(self):
        self.start()
        (self.game / "icons/comida/pao 1.webp").unlink()
        self.get("/items/2/icon", 404)

    def test_nothing_outside_the_folder(self):
        self.start()
        secret = self.game / "segredo.webp"
        secret.write_bytes(b"segredo")
        link = self.game / "icons/atalho.webp"
        link.symlink_to(secret)
        for path in ("../segredo.webp", str(secret), "atalho.webp", "comida/../../segredo.webp"):
            with self.subTest(path):
                sql("UPDATE game_items SET icon = $1 WHERE id = 2", path)
                self.assertNotIn(b"segredo", self.get("/items/2/icon", 404).content)
        for value in ("..%2F..%2Fsegredo.webp", "comida%2Fpao%201.webp"):
            self.assertIn(self.client.get(f"/items/{value}/icon").status_code, (404, 422))

    def test_import_refuses_strange_paths(self):
        for path in ("icons/../segredo.webp", "/etc/passwd", "icons/a.png", "outra/a.webp", "icons//a.webp", 5):
            with self.subTest(path):
                self.data["asset_redirects"]["urn::item:3"] = path
                self.refused("asset_redirects.json.*item:3")


class FolderTests(unittest.TestCase):
    def test_only_an_existing_folder(self):
        from config import icons_folder

        with tempfile.TemporaryDirectory() as folder:
            for value, expected in ((None, None), ("", None), (folder, None)):
                with self.subTest(value), patch.dict("os.environ", {"GAME_DATA_DIR": value or ""}):
                    self.assertEqual(icons_folder(), expected)
            Path(folder, "icons").mkdir()
            with patch.dict("os.environ", {"GAME_DATA_DIR": folder}):
                self.assertEqual(icons_folder(), Path(folder, "icons"))
