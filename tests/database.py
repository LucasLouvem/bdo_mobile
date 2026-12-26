"""Banco descartável dos testes. Sem TEST_DATABASE_URL, quem depende dele é pulado."""

import asyncio
import fcntl
import os
import subprocess
import sys
import tempfile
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


def wait_for_turn():
    """Duas suítes ao mesmo tempo apagariam as tabelas uma da outra: a segunda espera."""
    if not _turn:
        # Aberto até o fim do processo, que solta a trava mesmo se for interrompido.
        lock = os.open(Path(tempfile.gettempdir()) / "bdo_test.lock", os.O_CREAT | os.O_RDWR, 0o600)
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("Outra suíte está usando o bdo_test. Aguardando.", file=sys.stderr)
            fcntl.flock(lock, fcntl.LOCK_EX)
        _turn.append(lock)


_turn = []


def recreate():
    """Apaga tudo e aplica as migrações desde o começo."""
    wait_for_turn()
    tables = [row["tablename"] for row in sql("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")]
    if tables:
        sql(f"DROP TABLE {', '.join(tables)} CASCADE")
    result = migrate()
    if result.returncode:
        raise AssertionError(result.stderr)
