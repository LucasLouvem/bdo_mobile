"""Envio dos dados do jogo de um banco para outro. Os dois ficam no bdo_test, em esquemas separados."""

import os
import re
import subprocess
import sys
import unittest

from database import ROOT, URL, migrate, recreate, sql
from offline import Sources, start_app
from test_game_import import TABLES, CommandCase, item, recipe

IMAGE = b"RIFF\x04\x00\x00\x00WEBP"
DATA = TABLES[:-2]
SENT = "24/12/2026"
CLOSED = "postgresql://u:s3nha@127.0.0.1:1/x"
# Sem o banco de teste, as recusas precisam só de um endereço local.
SOURCE = f"{URL}?search_path=origem" if URL else CLOSED
REMOTE = "postgresql://u:s3nha@db.example.com/bdo"


class SendCase(CommandCase):
    def send(self, *options, typed="", **env):
        env = {"PATH": os.environ["PATH"], "MIGRATION_DATABASE_URL": SOURCE, "GAME_SEND_DATABASE_URL": URL, **env}
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "db/send_game.py"), *options], capture_output=True, text=True,
            timeout=30, check=False, input=typed, env={k: v for k, v in env.items() if v is not None},
        )

    def refuse(self, message, *options, **more):
        result = self.send(*options, **more)
        self.assertEqual(result.returncode, 1, result.stdout)
        self.assertRegex(result.stderr, message)
        self.assertNotIn("Traceback", result.stderr)
        self.assertNotIn("s3nha", result.stderr + result.stdout)


class DestinationTests(SendCase):
    """Recusado antes de abrir uma conexão."""

    def test_destination_only_comes_from_its_own_variable(self):
        self.refuse("GAME_SEND_DATABASE_URL", GAME_SEND_DATABASE_URL=None, DATABASE_URL=CLOSED)

    def test_source_is_always_local(self):
        self.refuse("banco local", MIGRATION_DATABASE_URL=REMOTE)

    def test_remote_destination_needs_tls(self):
        for options in ("", "?sslmode=disable", "?sslmode=prefer"):
            self.refuse("sslmode=require", GAME_SEND_DATABASE_URL=REMOTE + options)


@unittest.skipUnless(URL, "Sem TEST_DATABASE_URL: o envio dos dados do jogo não foi testado.")
class DatabaseCase(SendCase):
    @classmethod
    def setUpClass(cls):
        recreate()
        sql("DROP SCHEMA IF EXISTS origem CASCADE")
        sql("CREATE SCHEMA origem")
        cls.addClassCleanup(sql, "DROP SCHEMA origem CASCADE")
        result = migrate(SOURCE)
        assert result.returncode == 0, result.stderr

    def setUp(self):
        super().setUp()
        sql(f"TRUNCATE {', '.join(TABLES)}, source_cache")
        sql(f"TRUNCATE {', '.join('origem.' + table for table in TABLES)}")
        self.icon("pao.webp", b"pao")
        self.data["asset_redirects"] = {"urn::item:2": "icons/pao.webp"}
        self.load()

    def icon(self, name, content):
        folder = self.game / "icons"
        folder.mkdir(exist_ok=True)
        (folder / name).write_bytes(IMAGE + content)

    def load(self, **env):
        result = self.run_import(url=SOURCE, **env)
        self.assertEqual(result.returncode, 0, result.stderr)

    def content(self, schema="public"):
        rows = {t: [tuple(r.values()) for r in sql(f"SELECT * FROM {schema}.{t} ORDER BY 1")] for t in DATA}
        rows["game_import"] = [tuple(r.values()) for r in sql(f"SELECT region, patch, items, recipes, names FROM {schema}.game_import")]
        return rows

    def sent(self, *options, typed=SENT):
        result = self.send("--send", *options, typed=typed)
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def next_patch(self):
        """Um patch novo: item novo, alterado e removido, receita trocada e imagem nova."""
        self.icon("pao.webp", b"pao novo")
        self.data["items"][0]["name"] = "Trigo Roxo"
        self.data["items"][3] = item(5, "Bolo Azul")
        self.data["recipes"][0]["inputs"][0]["count"] = 4
        self.data["recipes"].insert(0, recipe(5, (1, {"count": 1})))
        self.load(GAME_PATCH="2027-01-07")


class CompareTests(DatabaseCase):
    def test_only_compares_without_the_option(self):
        self.sent()
        before = self.content()
        self.next_patch()
        result = self.send(typed="07/01/2027")
        self.assertEqual(result.returncode, 0, result.stderr)
        report = result.stdout
        self.assertRegex(report, "Origem: patch de 07/01/2027")
        self.assertRegex(report, "Destino: patch de 24/12/2026")
        # O pão muda porque a imagem dele mudou.
        self.assertRegex(report, "Itens: 1 novo, 2 alterados, 1 removido")
        self.assertRegex(report, r"Novos: Bolo Azul \(5\)")
        self.assertRegex(report, r"Alterados: Trigo Roxo \(1\), Pão Azul \(2\)")
        self.assertRegex(report, r"Removidos: sem nome \(4\)")
        # A posição das receitas muda a cada extração: só o conteúdo conta.
        self.assertRegex(report, "Receitas: 2 novas, 1 removida")
        self.assertRegex(report, r"De: Pão Azul \(2\), Bolo Azul \(5\)")
        self.assertRegex(report, r"Imagens a enviar: 1 \(")
        self.assertRegex(report, r"Banco de destino: \d+")
        self.assertEqual(self.content(), before)

    def test_first_time(self):
        self.assertRegex(self.send().stdout, "Destino: vazio")

    def test_import_compares_with_the_one_in_the_database(self):
        before = self.content("origem")
        self.data["items"][0]["name"] = "Trigo Roxo"
        result = self.run_compare()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, "Itens: 0 novos, 1 alterado, 0 removidos")
        self.assertRegex(result.stdout, r"Trigo Roxo \(1\)")
        self.assertEqual(self.content("origem"), before)

    def run_compare(self):
        self.run_import(url="postgresql://u:x@127.0.0.1:1/x")
        return subprocess.run(
            [sys.executable, "-B", str(ROOT / "db/import_game.py"), "--compare"], capture_output=True, text=True,
            timeout=30, check=False, env={"PATH": os.environ["PATH"], "MIGRATION_DATABASE_URL": SOURCE,
                                          "GAME_RECIPES_DIR": str(self.recipes), "GAME_DATA_DIR": str(self.game)},
        )


class SendTests(DatabaseCase):
    def test_everything_arrives_and_the_api_reads_it(self):
        sql("INSERT INTO source_cache (source, resource, content, fetched_at) VALUES ('arsha', 'x', '', now())")
        output = self.sent()
        self.assertRegex(output, r"Transação aberta por \d+,\d s")
        self.assertRegex(output, r"Banco de destino: \d+(,\d)? MB antes, \d+(,\d)? MB depois")
        self.assertEqual(self.content(), self.content("origem"))
        self.assertEqual(sql("SELECT count(*) FROM source_cache")[0][0], 1, "o cache não é tocado")
        sources = Sources()
        sources.game = None
        client = start_app(self, sources, database=f"{URL}?role=bdo_api")
        self.assertEqual(client.get("/items/2/icon").content, IMAGE + b"pao")
        self.assertEqual(len(client.get("/items/2/recipes").json()), 2)

    def test_new_patch_leaves_the_destination_like_the_source(self):
        self.sent()
        self.next_patch()
        self.sent(typed="07/01/2027")
        source, target = self.content("origem"), self.content()
        images = source.pop("game_images"), target.pop("game_images")
        self.assertEqual(target, source)
        # A imagem anterior fica, para poder voltar.
        self.assertEqual([len(rows) for rows in images], [1, 2])

    def test_repeating_sends_nothing(self):
        self.sent()
        before = sql("SELECT imported_at FROM game_import")
        self.assertRegex(self.sent(typed=""), "já está igual")
        self.assertEqual(sql("SELECT imported_at FROM game_import"), before)

    def test_without_the_right_date_nothing_is_sent(self):
        for typed in ("", "\n", "sim\n", "2026-12-23\n", "23/12/2026\n"):
            with self.subTest(typed):
                self.refuse("Nada foi alterado", "--send", typed=typed)
        self.assertEqual(sql("SELECT count(*) FROM game_items")[0][0], 0)

    def test_older_patch_needs_its_own_option(self):
        self.sent()
        self.load(GAME_PATCH="2026-12-10")
        self.refuse("mais antigo.*--allow-older", "--send", typed="10/12/2026")
        self.sent("--allow-older", typed="10/12/2026")
        self.assertEqual(str(sql("SELECT patch FROM game_import")[0][0]), "2026-12-10")

    def test_large_drop_needs_its_own_option(self):
        for name in ("items", "recipes"):
            with self.subTest(name):
                self.data["items"] += [item(i, f"Grão {i}") for i in range(100, 140)]
                self.data["recipes"] += [recipe(2, (i, {"count": 1})) for i in range(100, 140)]
                self.load()
                self.sent("--allow-drop")
                del self.data["recipes"][-40:]
                if name == "items":
                    del self.data["items"][-40:]
                self.load()
                self.refuse("queda.*--allow-drop", "--send", typed=SENT)
                self.sent("--allow-drop")
                if name == "recipes":
                    del self.data["items"][-40:]

    def test_failure_in_the_middle_keeps_the_previous_version(self):
        self.sent()
        before = self.content()
        self.next_patch()
        sql("ALTER TABLE game_images ADD CONSTRAINT quebra CHECK (length(content) < 16) NOT VALID")
        try:
            self.refuse("Erro no banco", "--send", typed="07/01/2027")
        finally:
            sql("ALTER TABLE game_images DROP CONSTRAINT quebra")
        self.assertEqual(self.content(), before)
        self.sent(typed="07/01/2027")

    def test_destination_without_the_migrations(self):
        sql("DELETE FROM schema_migrations WHERE version LIKE '0005%'")
        try:
            self.refuse("migrações", "--send", typed=SENT)
        finally:
            sql("INSERT INTO schema_migrations (version) VALUES ('0005_publishing')")

    def test_the_same_database_is_refused(self):
        self.refuse("mesmo banco", "--send", GAME_SEND_DATABASE_URL=SOURCE)


class RestoreTests(DatabaseCase):
    def test_goes_back_to_the_previous_version(self):
        self.sent()
        before = self.content()
        self.next_patch()
        self.sent(typed="07/01/2027")
        self.refuse("Nada foi alterado", "--restore", typed="07/01/2027")
        result = self.send("--restore", typed=SENT)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertRegex(result.stdout, "Restaurado.*24/12/2026")
        after = self.content()
        kept = after.pop("game_images")
        self.assertLessEqual(set(before.pop("game_images")), set(kept))
        self.assertEqual(after, before)
        # Só há uma versão para trás; depois dela, o envio funciona de novo.
        self.refuse("não há versão anterior", "--restore", typed=SENT)
        self.sent(typed="07/01/2027")

    def test_nothing_to_restore(self):
        self.refuse("não há versão anterior", "--restore")
        self.sent()
        self.refuse("não há versão anterior", "--restore", typed=SENT)

    def test_restore_does_not_need_the_source(self):
        self.sent()
        self.next_patch()
        self.sent(typed="07/01/2027")
        result = self.send("--restore", typed=SENT, MIGRATION_DATABASE_URL=None)
        self.assertEqual(result.returncode, 0, result.stderr)


class ScriptTests(unittest.TestCase):
    def test_env_file_does_not_choose_the_destination(self):
        """O .env é do dia a dia: um endereço esquecido nele não pode receber um envio."""
        script = (ROOT / "scripts/dev.sh").read_text(encoding="utf-8")
        body = re.search(r"db_send_game\(\) \{(.*?)\n\}", script, re.DOTALL)[1]
        self.assertLess(body.index("target=${GAME_SEND_DATABASE_URL:-}"), body.index("load_env"))
        self.assertLess(body.index("load_env"), body.index("GAME_SEND_DATABASE_URL=$target"))
