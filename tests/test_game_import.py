"""Importação dos dados do jogo. Tudo aqui é inventado: nada vem de uma extração real."""

import asyncio
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import asyncpg
from database import ROOT, URL, recreate, sql

if str(ROOT / "db") not in sys.path:
    sys.path.insert(0, str(ROOT / "db"))
from import_game import ImportFailed, clean_text, local_url, read_rows

TABLES = ("game_items", "game_recipes", "game_npcs", "game_nodes", "game_images", "game_previous", "game_import")
READ_BY_API = ("game_items", "game_recipes", "game_npcs", "game_nodes", "game_images", "game_import")


def item(item_id, name, **fields):
    return {"urn": f"urn::item:{item_id}", "id": item_id, "name": name, "grade": 0, "weight": 0.1, **fields}


def recipe(output, *inputs, n=0, **fields):
    return {"urn": f"urn::recipe:{output}:{n}", "output": f"urn::item:{output}", "type": "COOK",
            "inputs": [{"item": f"urn::item:{i}", **rest} for i, rest in inputs], **fields}


def node(key, name, **fields):
    return {"urn": f"urn::world:node:{key}", "key": key, "name": name, **fields}


def sample():
    return {
        "items": [
            item(1, "Trigo Azul", gatheredFrom=["Moita"], vendors={"urns": ["urn::npc:71", "urn::npc:70"]},
                 gatherNodes={"urns": ["urn::world:node:12"]}),
            item(2, "Pão Azul", grade=2, description="Bom.\n<PAColor0xffe9bd23>Efeito<PAOldColor>", marketable=True,
                 effects={"durationMs": 1000, "stats": {"stats": [{"statId": "maxHp", "op": "+", "value": 5}]}}),
            item(3, "Adaga Azul", classes=["Ranger"], maxDurability=100, maxEnhance=20,
                 enhancement={"urn": "urn::enhancement:9"}),
            {key: value for key, value in item(4, "").items() if key != "name"},
        ],
        "recipes": [
            recipe(2, (1, {"count": 3}), (3, {"count": 1, "level": 5})),
            recipe(2, (1, {"count": 1}), (3, {}), n=1, countsUnknown=True, type="HOUSE", station="Oficina"),
            recipe(1, (2, {"count": 2}), byproductOf="urn::item:3"),
        ],
        "npcs": [
            {"urn": "urn::npc:70", "id": 70, "name": "Ana", "title": "<Padeira>",
             "spawns": [{"regionName": "Vila"}, {"regionName": "Vila"}, {"regionName": "Porto"}]},
            {"urn": "urn::npc:71", "id": 71, "name": "Beto"},
        ],
        "world": {"territories": [], "regions": [], "nodes": [
            node(10, "Fazenda Azul"),
            node(11, "Cultivo", managerNode="urn::world:node:10", products={"urns": ["urn::item:1"]}),
            node(12, "Mineração", managerNode="urn::world:node:10", products={"urns": ["urn::item:3"]}),
            node(13, "Banco", products={"urns": ["urn::item:1"]}),
        ]},
        "item_enhancements": [{"urn": "urn::enhancement:9", "levels": [
            {"level": 0, "apMin": 4, "apMax": 6, "ap": 5, "unknownTail": "x"}, {"level": 1, "ap": 9}]}],
        "asset_redirects": {},
    }


class TextTests(unittest.TestCase):
    def test_markup_is_removed(self):
        for text, expected in (
            ("<PAColor0xffe9bd23>Efeito<PAOldColor> +1", "Efeito +1"),
            ("Fim<PAOldColor", "Fim"), ("<PAColo0xffe9bd23>A<PAOldColorSe usar", "ASe usar"),
            ("Processamento ({KeyBind:Manufacture}) - Alquimia", "Processamento - Alquimia"),
            ("Realize {TextBind:USING_CLICK_RMB}.\n- {TextBind:X}\nFim", "Realize.\nFim"),
            ("- Como Obter: {TextBind:X}\nFim", "Fim"),
            ("- Como usar: {KeyBind:Attack2}.", "- Como usar: [tecla do jogo]."),
            ("A\r\n\n\n\nB  ", "A\n\nB"), ("<Vila> x < 3", "<Vila> x < 3"),
            ("", None), (None, None), ("{TextBind:X}", None),
        ):
            with self.subTest(text):
                self.assertEqual(clean_text(text), expected)


class ReaderTests(unittest.TestCase):
    def read(self, text, chunk=7):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder, "x.json")
            path.write_bytes(text if isinstance(text, bytes) else text.encode())
            return list(read_rows(path, chunk))

    def test_reads_across_chunks(self):
        rows = [{"a": "ção ] } \\ \" ,", "n": [1, {"b": None}]}, {"a": 12.5}, {}]
        for indent in (None, 2):
            for chunk in (1, 7, 4096):
                self.assertEqual(self.read(json.dumps(rows, ensure_ascii=False, indent=indent), chunk), rows)
        self.assertEqual(self.read(" [ ] "), [])

    def test_corrupted(self):
        for text in ("", "{}", "[", '[{"a":1}', '[{"a":1},', '[{"a":1},]', '[{"a":1}{"a":2}]', '[{"a":1}] x',
                     '[{"a":1}, 5]', '[,{"a":1}]', b'[{"a":"\xff"}]'):
            with self.subTest(text), self.assertRaises(ImportFailed):
                self.read(text)


class LocalOnlyTests(unittest.TestCase):
    def test_only_this_machine(self):
        for url in ("postgresql://u:s3nha@127.0.0.1:5433/bdo", "postgres://u:s@localhost/bdo?role=x", "postgresql://u@[::1]/bdo"):
            self.assertEqual(local_url(url), url)
        for url in (
            None, "", "bdo", "postgresql:///bdo", "postgresql://u:s3nha@ep-x.neon.tech/bdo",
            "postgresql://u:s3nha@127.0.0.1,db.example.com/bdo", "postgresql://u:s3nha@127.0.0.1/bdo?host=db.example.com",
            "postgresql://u:s3nha@127.0.0.1/bdo?HOST=db.example.com", "postgresql://u:s3nha@127.0.0.1/bdo?service=x",
            "postgresql://u:s3nha@127.0.0.1.example.com/bdo", "mysql://u:s3nha@127.0.0.1/bdo", "postgresql://[/bdo",
        ):
            with self.subTest(url), self.assertRaises(ImportFailed) as caught:
                local_url(url)
            self.assertNotIn("s3nha", str(caught.exception))


class CommandCase(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.recipes, self.game = Path(folder, "receitas-2026-12-24"), Path(folder, "jogo")
        self.recipes.mkdir()
        self.game.mkdir()
        self.data = sample()

    def run_import(self, url=URL, **env):
        for name, rows in self.data.items():
            folder = self.recipes if name in ("items", "recipes") else self.game
            content = rows if isinstance(rows, bytes) else json.dumps(rows).encode()
            (folder / f"{name}.json").write_bytes(content)
        env = {"PATH": os.environ["PATH"], "MIGRATION_DATABASE_URL": url,
               "GAME_RECIPES_DIR": str(self.recipes), "GAME_DATA_DIR": str(self.game), **env}
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "db/import_game.py")], capture_output=True, text=True,
            timeout=30, check=False, env={name: value for name, value in env.items() if value is not None},
        )

    def refused(self, message, **options):
        result = self.run_import(**options)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertRegex(result.stderr, message)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("s3nha", result.stderr)


class RefusalTests(CommandCase):
    """Tudo isto é recusado antes de abrir uma conexão: a porta 1 não tem banco."""

    CLOSED = "postgresql://u:s3nha@127.0.0.1:1/bdo"
    REMOTE = "postgresql://u:s3nha@db.example.com/bdo"

    def test_configuration(self):
        for env, message in (
            ({"GAME_RECIPES_DIR": None}, "GAME_RECIPES_DIR"), ({"GAME_DATA_DIR": "/nao/existe"}, "GAME_DATA_DIR"),
            ({"MIGRATION_DATABASE_URL": None}, "MIGRATION_DATABASE_URL"), ({"GAME_PATCH": "ontem"}, "GAME_PATCH"),
            ({"MIGRATION_DATABASE_URL": self.REMOTE}, "banco local"),
        ):
            with self.subTest(env):
                self.refused(message, **{"url": self.CLOSED, **env})

    def test_patch_must_be_known(self):
        self.recipes = self.recipes.rename(self.recipes.with_name("receitas"))
        self.refused("GAME_PATCH", url=self.CLOSED)

    def test_database_down(self):
        self.refused("conectar", url=self.CLOSED)

    def test_invalid_data(self):
        def change(name, edit):
            def apply(data):
                edit(data[name])
            return apply

        cases = {
            "items.json.*vazio": lambda d: d.update(items=[]),
            "items.json": lambda d: d.update(items=b'[{"urn": "urn::item:1", "id"'),
            "world.json": lambda d: d.update(world=b"{"),
            "asset_redirects.json": lambda d: d.update(asset_redirects=b"{"),
            "repetido": change("items", lambda rows: rows.append(item(1, "Outro"))),
            "urn": change("items", lambda rows: rows[0].update(urn="urn::item:5")),
            "grade": change("items", lambda rows: rows[0].pop("grade")),
            "maxDurability": change("items", lambda rows: rows[0].update(maxDurability=2**40)),
            "receita.*item 99": change("recipes", lambda rows: rows.append(recipe(1, (99, {"count": 1})))),
            "npc 70": change("npcs", lambda rows: rows.pop(0)),
            "node 10": lambda d: d["world"]["nodes"].pop(0),
            "aprimoramento": change("item_enhancements", lambda rows: rows[0].update(urn="urn::enhancement:8")),
            "quantidade": change("recipes", lambda rows: rows[0]["inputs"][0].pop("count")),
            "countsUnknown": change("recipes", lambda rows: rows.pop(1)),
        }
        for message, edit in cases.items():
            with self.subTest(message):
                self.data = sample()
                edit(self.data)
                self.refused(message, url=self.CLOSED)

    def test_missing_file(self):
        self.run_import(url=self.CLOSED)
        self.data.pop("npcs")
        (self.game / "npcs.json").unlink()
        self.refused("npcs.json", url=self.CLOSED)


@unittest.skipUnless(URL, "Sem TEST_DATABASE_URL: os testes da importação no banco não rodaram.")
class ImportTests(CommandCase):
    @classmethod
    def setUpClass(cls):
        recreate()

    def setUp(self):
        super().setUp()
        sql(f"TRUNCATE {', '.join(TABLES)}")

    def content(self):
        return {table: [tuple(row.values()) for row in sql(f"SELECT * FROM {table} ORDER BY 1")] for table in TABLES[:-2]}

    def imported(self, **options):
        result = self.run_import(**options)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def test_valid(self):
        self.assertRegex(self.imported(), "4 itens.*3 receitas.*2026-12-24")
        items = {row["id"]: row for row in sql("SELECT * FROM game_items")}
        self.assertEqual([items[n]["name"] for n in (1, 2, 3, 4)], ["Trigo Azul", "Pão Azul", "Adaga Azul", None])
        self.assertEqual((items[2]["description"], items[2]["grade"], items[2]["marketable"]), ("Bom.\nEfeito", 2, True))
        self.assertEqual((items[1]["gathered_from"], items[1]["vendor_ids"]), (["Moita"], [71, 70]))
        # Só nodes que produzem o item: gatherNodes cita outros, e o banco não é um lugar de produção.
        self.assertEqual((items[1]["node_ids"], items[3]["node_ids"]), ([11], [12]))
        self.assertEqual(json.loads(items[3]["base_stats"]), {"apMin": 4, "apMax": 6, "ap": 5})
        self.assertEqual(json.loads(items[2]["effects"])["stats"]["stats"][0]["statId"], "maxHp")
        self.assertEqual((items[3]["classes"], items[3]["max_durability"]), (["Ranger"], 100))
        npcs = {row["id"]: row for row in sql("SELECT * FROM game_npcs")}
        self.assertEqual((npcs[70]["name"], npcs[70]["title"], npcs[70]["places"]), ("Ana", "Padeira", ["Vila", "Porto"]))
        self.assertEqual({row["id"]: row["place"] for row in sql("SELECT * FROM game_nodes")}, {11: "Fazenda Azul", 12: "Fazenda Azul"})
        row = sql("SELECT * FROM game_import")[0]
        self.assertEqual((row["region"], str(row["patch"]), row["items"], row["recipes"]), ("SA", "2026-12-24", 4, 3))
        self.assertIsNotNone(row["imported_at"])

    def test_internal_records_are_marked(self):
        know = "New_Icon/03_ETC/00000000_Know_Icon.dds"
        self.data["items"] += [
            item(5, "Pão Azul", icon=know, weight=0.0001, category="SpecialGoods"),
            item(6, "Pão Azul", ghost=True, weight=0),
            # Sem peso nem categoria, mas o jogo não o marca: é item.
            item(7, "Pão Azul", weight=0, icon="New_Icon/pao.dds"),
            # Marcado, mas uma receita ainda o usa.
            item(8, "Pão Velho", ghost=True, weight=0),
            item(9, "Pão Salgado", ghost=True, weight=0),
            item(10, "Farelo", ghost=True, weight=0),
        ]
        self.data["recipes"] += [recipe(8, (9, {"count": 1})), recipe(1, (2, {"count": 1}), byproductOf="urn::item:10")]
        self.assertIn("2 registros internos", self.imported())
        self.assertEqual([row["id"] for row in sql("SELECT id FROM game_items WHERE internal ORDER BY id")], [5, 6])

    def test_unknown_quantity_is_not_stored_as_a_number(self):
        self.imported()
        rows = sql("SELECT * FROM game_recipes ORDER BY id")
        self.assertEqual(json.loads(rows[0]["inputs"]), [{"id": 1, "count": 3}, {"id": 3, "count": 1, "level": 5}])
        self.assertEqual(json.loads(rows[1]["inputs"]), [{"id": 1, "count": None}, {"id": 3, "count": None}])
        self.assertEqual((rows[1]["output_id"], rows[1]["type"], rows[1]["station"]), (2, "HOUSE", "Oficina"))
        self.assertEqual((rows[2]["output_id"], rows[2]["byproduct_of"]), (1, 3))

    def test_repeating_gives_the_same_result(self):
        self.imported()
        before = self.content()
        self.imported()
        self.assertEqual(self.content(), before)
        self.assertEqual(len(sql("SELECT * FROM game_import")), 1)

    def test_new_import_replaces_everything(self):
        self.imported()
        self.data["items"][1]["name"] = "Pão Novo"
        self.data["recipes"].pop(0)
        self.imported(GAME_PATCH="2027-01-07")
        self.assertEqual(sql("SELECT name FROM game_items WHERE id = 2")[0]["name"], "Pão Novo")
        self.assertEqual(sql("SELECT count(*) FROM game_recipes")[0]["count"], 2)
        self.assertEqual(str(sql("SELECT patch FROM game_import")[0]["patch"]), "2027-01-07")

    def test_failure_keeps_the_previous_data(self):
        self.imported()
        before = self.content(), sql("SELECT * FROM game_import")
        self.data["recipes"] = self.data["recipes"][:2] + [recipe(1, (99, {"count": 1}))]
        self.refused("item 99")
        self.assertEqual((self.content(), sql("SELECT * FROM game_import")), before)
        # Falha já dentro do banco, com itens e receitas novos gravados.
        self.data = sample()
        self.data["items"][0]["name"] = "Outro"
        sql("ALTER TABLE game_nodes ADD CONSTRAINT quebra CHECK (id < 11) NOT VALID")
        try:
            self.refused("Erro no banco")
        finally:
            sql("ALTER TABLE game_nodes DROP CONSTRAINT quebra")
        self.assertEqual((self.content(), sql("SELECT * FROM game_import")), before)

    def test_without_the_migration(self):
        sql("ALTER TABLE game_items RENAME TO outra")
        try:
            self.refused("db:migrate")
        finally:
            sql("ALTER TABLE outra RENAME TO game_items")

    def test_api_role_only_reads(self):
        self.imported()
        sql("INSERT INTO game_images VALUES ('x', '')")

        async def run(query):
            connection = await asyncpg.connect(f"{URL}?role=bdo_api", timeout=5)
            try:
                return await connection.fetch(query)
            finally:
                await connection.close()

        for table in READ_BY_API:
            with self.subTest(table):
                self.assertTrue(asyncio.run(run(f"SELECT * FROM {table}")))
                for query in (f"DELETE FROM {table}", f"TRUNCATE {table}", f"INSERT INTO {table} DEFAULT VALUES"):
                    with self.assertRaises(asyncpg.InsufficientPrivilegeError):
                        asyncio.run(run(query))
