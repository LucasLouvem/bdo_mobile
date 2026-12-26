"""Banco descartável dos testes. Sem TEST_DATABASE_URL, quem depende dele é pulado."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import asyncpg
from no_network import LOCAL

ROOT = Path(__file__).resolve().parents[1]
URL = os.environ.get("TEST_DATABASE_URL", "")


def test_url(url):
    """Os testes apagam tabelas: só aceita o banco descartável desta máquina."""
    parts = urlsplit(url)
    if parts.hostname not in LOCAL or parts.path != "/bdo_test":
        raise ValueError("TEST_DATABASE_URL precisa apontar para o bdo_test local.")
    return url


def sql(query, *args):
    async def run():
        connection = await asyncpg.connect(test_url(URL), timeout=5)
        try:
            return await connection.fetch(query, *args)
        finally:
            await connection.close()

    return asyncio.run(run())


def migrate(url=URL):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "db/migrate.py")],
        env={"PATH": os.environ["PATH"], "MIGRATION_DATABASE_URL": url},
        capture_output=True, text=True, timeout=20, check=False,
    )


def recreate():
    """Apaga tudo e aplica as migrações desde o começo."""
    tables = [row["tablename"] for row in sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")]
    if tables:
        sql(f"DROP TABLE {', '.join(tables)} CASCADE")
    result = migrate()
    if result.returncode:
        raise AssertionError(result.stderr)
