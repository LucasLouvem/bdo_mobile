"""Aplica as migrações de db/migrations que faltam, em ordem. Pode ser repetido."""

import asyncio
import os
import sys
from pathlib import Path

import asyncpg

MIGRATIONS = Path(__file__).parent / "migrations"
# Qualquer número serve, desde que seja sempre o mesmo.
LOCK = 1735171200


async def migrate(url: str) -> list[str]:
    connection = await asyncpg.connect(url, timeout=10)
    try:
        # Tudo ou nada. A trava impede duas execuções ao mesmo tempo.
        async with connection.transaction():
            await connection.execute("SELECT pg_advisory_xact_lock($1)", LOCK)
            await connection.execute(
                "CREATE TABLE IF NOT EXISTS schema_migrations ("
                "version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
            )
            applied = {
                row["version"]
                for row in await connection.fetch("SELECT version FROM schema_migrations")
            }
            pending = [file for file in sorted(MIGRATIONS.glob("*.sql")) if file.stem not in applied]
            for file in pending:
                await connection.execute(file.read_text(encoding="utf-8"))
                await connection.execute(
                    "INSERT INTO schema_migrations (version) VALUES ($1)", file.stem
                )
            return [file.stem for file in pending]
    finally:
        await connection.close()


def main() -> None:
    url = os.environ.get("MIGRATION_DATABASE_URL")
    if not url:
        sys.exit("Erro: falta MIGRATION_DATABASE_URL.")
    try:
        applied = asyncio.run(migrate(url))
    except asyncpg.InvalidAuthorizationSpecificationError:
        sys.exit("Erro: usuário ou senha recusados pelo banco.")
    except asyncpg.PostgresError as exc:
        sys.exit(f"Erro no banco: {exc}")
    except (OSError, TimeoutError, ValueError, asyncpg.InterfaceError) as exc:
        # O texto destes erros pode trazer partes da URL.
        sys.exit(f"Erro: não foi possível conectar ao banco ({type(exc).__name__}).")
    print(f"Migrações aplicadas: {', '.join(applied)}." if applied else "Nenhuma migração pendente.")


if __name__ == "__main__":
    main()
