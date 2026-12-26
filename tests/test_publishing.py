"""O que só importa com a API publicada: documentação fechada, data dos dados e usuário restrito."""

import asyncio
import re
import unittest
from pathlib import Path

import asyncpg
from database import URL, recreate, sql
from offline import Sources, start_app
from test_game_data import GameDataCase

ROOT = Path(__file__).resolve().parents[1]


class DocsTests(unittest.TestCase):
    PATHS = ("/docs", "/redoc", "/openapi.json")

    def test_closed_by_default(self):
        client = start_app(self, Sources())
        for path in self.PATHS:
            self.assertEqual(client.get(path).status_code, 404, path)

    def test_open_on_request(self):
        client = start_app(self, Sources(), docs="on")
        for path in self.PATHS:
            self.assertEqual(client.get(path).status_code, 200, path)

    def test_unknown_value_prevents_start(self):
        with self.assertRaisesRegex(ValueError, "API_DOCS"):
            start_app(self, Sources(), docs="sim")

    def test_browser_does_not_guess_the_content(self):
        for path in ("/health", "/nada"):
            self.assertEqual(start_app(self, Sources()).get(path).headers["x-content-type-options"], "nosniff")


class PatchTests(GameDataCase):
    def test_date_of_the_data(self):
        self.start()
        response = self.get("/game")
        self.assertEqual(response.json(), {"patch": "2026-12-24"})
        self.assertIn("max-age", response.headers["vercel-cdn-cache-control"])

    def test_nothing_imported(self):
        self.start(imported=False)
        self.get("/game", 503)

    def test_sheet_uses_the_same_words(self):
        self.start()
        self.assertEqual(self.get("/items/3").json()["source"], "Dados do jogo de 24/12/2026")


@unittest.skipUnless(URL, "Sem TEST_DATABASE_URL: as permissões não foram testadas.")
class ApiUserTests(unittest.TestCase):
    """O SQL de api/README.md e as permissões das migrações, em um usuário novo."""

    ROLE = "bdo_teste_api"

    def as_api(self, query):
        async def run():
            connection = await asyncpg.connect(URL, timeout=5, server_settings={"role": self.ROLE})
            try:
                await connection.execute(query)
            finally:
                await connection.close()

        asyncio.run(run())

    def test_reads_the_game_and_writes_only_the_cache(self):
        recreate()
        found = re.search(r"```sql\n(.*?)```", (ROOT / "api/README.md").read_text(), re.DOTALL)
        self.assertTrue(found, "SQL do usuário ausente em api/README.md")
        self.addCleanup(lambda: (sql(f"DROP OWNED BY {self.ROLE}"), sql(f"DROP ROLE {self.ROLE}")))
        grants = [
            grant for file in sorted((ROOT / "db/migrations").glob("*.sql"))
            for grant in re.findall(r"^GRANT [^;]+;", file.read_text(), re.MULTILINE)
        ]
        script = found[1].replace("<nome do banco>", "bdo_test").replace("<senha>", "x")
        for command in (script + "".join(grants)).replace("bdo_api", self.ROLE).split(";"):
            if command.strip():
                sql(command)
        allowed = {
            tuple(row) for row in sql(
                "SELECT c.relname, p.name FROM pg_class c, unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE',"
                "'TRUNCATE','REFERENCES','TRIGGER']) AS p(name) WHERE c.relnamespace = 'public'::regnamespace "
                "AND c.relkind = 'r' AND has_table_privilege($1, c.oid, p.name)", self.ROLE)
        }
        games = {"game_import", "game_items", "game_recipes", "game_npcs", "game_nodes", "game_images"}
        self.assertEqual(allowed, {(table, "SELECT") for table in games} | {
            ("source_cache", name) for name in ("SELECT", "INSERT", "UPDATE", "DELETE")})
        with self.assertRaises(asyncpg.InsufficientPrivilegeError):
            self.as_api("CREATE TABLE invasor (id int)")
        with self.assertRaises(asyncpg.InsufficientPrivilegeError):
            self.as_api("DELETE FROM game_items")


if __name__ == "__main__":
    unittest.main()
