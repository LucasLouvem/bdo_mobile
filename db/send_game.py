"""Envia os dados do jogo do banco local para o de destino, informado em GAME_SEND_DATABASE_URL.

Sem opções, só compara. --send grava, depois que a data do patch é digitada. --restore desfaz o
último envio. O destino muda em uma transação: quem consulta não espera e vê a versão anterior
até o fim, e uma falha no meio a mantém.
"""

import argparse
import asyncio
import os
import sys
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import date
from time import monotonic
from urllib.parse import parse_qs, urlsplit

import asyncpg
from game_diff import (
    COLUMNS,
    RECORDS,
    Version,
    compare,
    describe,
    megabytes,
    read_version,
    report,
    same,
)
from import_game import LOCAL_HOSTS, LOCK, ImportFailed, local_url

# Além disto, uma extração incompleta é mais provável que uma mudança do jogo.
MAX_DROP = 0.05
TARGET = "GAME_SEND_DATABASE_URL"

type Rows = dict[str, list[asyncpg.Record]]


def target_url() -> str:
    url = os.environ.get(TARGET)
    if not url:
        raise ImportFailed(f"informe o destino em {TARGET}.")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        mode = parse_qs(parts.query).get("sslmode", [""])[0]
    except ValueError:
        raise ImportFailed(f"{TARGET} é inválida.") from None
    if host not in LOCAL_HOSTS and mode not in ("require", "verify-ca", "verify-full"):
        raise ImportFailed(f"{TARGET} precisa terminar com sslmode=require.")
    return url


@asynccontextmanager
async def connect(url: str) -> AsyncIterator[asyncpg.Connection]:
    # Sem comandos preparados guardados, funciona também pelo endereço com pool do Neon.
    connection = await asyncpg.connect(url, timeout=20, statement_cache_size=0)
    try:
        yield connection
    finally:
        # Depois de uma falha, a conexão pode já não responder.
        await connection.close(timeout=10)


# Conferência


async def current_patch(connection: asyncpg.Connection) -> date | None:
    return await connection.fetchval("SELECT patch FROM game_import")


async def check_pair(source: asyncpg.Connection, target: asyncpg.Connection) -> None:
    where = "SELECT current_database(), current_schema(), inet_server_port(), pg_postmaster_start_time()"
    if tuple(await source.fetchrow(where)) == tuple(await target.fetchrow(where)):
        raise ImportFailed("origem e destino são o mesmo banco.")
    applied = [
        {row["version"] for row in await connection.fetch("SELECT version FROM schema_migrations")}
        for connection in (source, target)
    ]
    if applied[0] != applied[1]:
        raise ImportFailed("origem e destino não têm as mesmas migrações.")


def check_version(new: Version, old: Version, allow_older: bool, allow_drop: bool) -> None:
    if new.patch and old.patch and new.patch < old.patch and not allow_older:
        raise ImportFailed(
            "o patch de origem é mais antigo que o de destino. Se for isso mesmo, use --allow-older."
        )
    for table, label in (("game_items", "itens"), ("game_recipes", "receitas")):
        before, after = len(old.rows[table]), len(new.rows[table])
        if after < before * (1 - MAX_DROP) and not allow_drop:
            raise ImportFailed(
                f"queda grande de {label}, de {before} para {after}. "
                "Se for isso mesmo, use --allow-drop."
            )


def confirm(patch: date, action: str) -> None:
    expected = f"{patch:%d/%m/%Y}"
    print(f"Digite a data do patch ({expected}) para {action}: ", end="", flush=True)
    typed = sys.stdin.readline().strip()
    print()
    if typed != expected:
        raise ImportFailed("a data não confere.")


async def fingerprint(connection: asyncpg.Connection, table: str) -> str | None:
    """Um resumo da tabela inteira."""
    return await connection.fetchval(
        f"SELECT md5(string_agg(md5(ROW({', '.join(COLUMNS[table])})::text), '' ORDER BY id)) FROM {table}"  # nosec B608
    )


# Envio


async def send(send_it: bool, allow_older: bool, allow_drop: bool) -> None:
    # Os dois endereços são conferidos antes de abrir qualquer conexão.
    source_url, destination_url = local_url(os.environ.get("MIGRATION_DATABASE_URL")), target_url()
    async with (
        connect(source_url) as source,
        connect(destination_url) as target,
        # O mesmo retrato da origem do começo ao fim, mesmo que alguém importe no meio.
        source.transaction(isolation="repeatable_read", readonly=True),
    ):
        await check_pair(source, target)
        patch = await current_patch(source)
        if not patch:
            raise ImportFailed("a origem não tem dados. Rode npm run db:import-game antes.")
        found = await target.fetchval("SELECT imported_at FROM game_import")
        new = await read_version(source, patch)
        old = await read_version(target, await current_patch(target))
        size = await database_size(target)
        print(await report(new, old, source, target))
        if same(new, old):
            print("O destino já está igual à origem.")
            return
        if not send_it:
            print(f"Banco de destino: {megabytes(size)}.")
            print("Só comparação: nada foi alterado. Para enviar, use --send.")
            return
        check_version(new, old, allow_older, allow_drop)
        confirm(patch, "enviar")

        # Lido antes de abrir a transação no destino, para ela durar menos.
        rows = await rows_to_send(source, new, old)
        expected = {table: await fingerprint(source, table) for table in RECORDS}
        started = monotonic()
        async with target.transaction():
            await lock(target)
            if await target.fetchval("SELECT imported_at FROM game_import") != found:
                raise ImportFailed("o destino mudou depois da comparação. Compare de novo.")
            await apply(target, rows, new, old)
            for table, digest in expected.items():
                if await fingerprint(target, table) != digest:
                    raise ImportFailed(f"a conferência de {table} no destino falhou.")
        print(f"Enviado o {describe(patch)}. {_open_for(started)}")
        await clean(target)
        print(f"Banco de destino: {megabytes(size)} antes, {megabytes(await database_size(target))} depois.")


async def rows_to_send(source: asyncpg.Connection, new: Version, old: Version) -> Rows:
    rows = {}
    for table in RECORDS:
        changes = compare(new.rows[table], old.rows[table])
        rows[table] = await source.fetch(
            f"SELECT {', '.join(COLUMNS[table])} FROM {table} WHERE id = ANY($1::int[])",  # nosec B608
            changes.new + changes.changed,
        )
    rows["game_images"] = await source.fetch(
        "SELECT hash, content FROM game_images WHERE hash = ANY($1::text[])",
        list(new.images - old.images),
    )
    rows["game_import"] = await source.fetch(
        "SELECT region, patch, items, recipes, names FROM game_import"
    )
    return rows


async def apply(target: asyncpg.Connection, rows: Rows, new: Version, old: Version) -> None:
    await target.execute("DELETE FROM game_previous")
    for table in RECORDS:
        changes = compare(new.rows[table], old.rows[table])
        if old.patch:
            await target.execute(
                "INSERT INTO game_previous SELECT $1, id::text, NULL FROM unnest($2::int[]) AS id",
                table,
                changes.new,
            )
            await target.execute(
                f"INSERT INTO game_previous SELECT $1, id::text, row_to_json({table}) FROM {table} "  # nosec B608
                "WHERE id = ANY($2::int[])",
                table,
                changes.changed + changes.removed,
            )
        await target.execute(
            f"DELETE FROM {table} WHERE id = ANY($1::int[])", changes.changed + changes.removed  # nosec B608
        )
        await target.copy_records_to_table(table, columns=COLUMNS[table], records=rows[table])
    await target.copy_records_to_table(
        "game_images", columns=COLUMNS["game_images"], records=rows["game_images"]
    )
    await target.execute(
        "INSERT INTO game_previous SELECT 'game_import', 'true', row_to_json(game_import) FROM game_import"
    )
    await target.execute("DELETE FROM game_import")
    await target.execute(
        "INSERT INTO game_import (region, patch, items, recipes, names) VALUES ($1, $2, $3, $4, $5)",
        *rows["game_import"][0],
    )
    # As da versão anterior ficam, para poder voltar sem enviá-las de novo.
    await target.execute(
        "DELETE FROM game_images WHERE hash NOT IN ("
        "SELECT image FROM game_items WHERE image IS NOT NULL UNION "
        "SELECT content->>'image' FROM game_previous "
        "WHERE table_name = 'game_items' AND content->>'image' IS NOT NULL)"
    )


# Volta


async def restore() -> None:
    async with connect(target_url()) as target:
        patch = await target.fetchval(
            "SELECT (content->>'patch')::date FROM game_previous WHERE table_name = 'game_import'"
        )
        if not patch:
            raise ImportFailed("não há versão anterior no destino.")
        print(f"Destino: {describe(await current_patch(target))}. Anterior: {describe(patch)}.")
        confirm(patch, "restaurar")
        started = monotonic()
        async with target.transaction():
            await lock(target)
            for table in RECORDS:
                await target.execute(
                    f"DELETE FROM {table} WHERE id::text IN "  # nosec B608
                    "(SELECT key FROM game_previous WHERE table_name = $1)",
                    table,
                )
            await target.execute("DELETE FROM game_import")
            for table in (*RECORDS, "game_import"):
                await target.execute(
                    f"INSERT INTO {table} SELECT old.* FROM game_previous, "  # nosec B608
                    f"json_populate_record(NULL::{table}, content) AS old "
                    "WHERE table_name = $1 AND content IS NOT NULL",
                    table,
                )
            await target.execute("DELETE FROM game_previous")
        print(f"Restaurado o {describe(patch)}. {_open_for(started)}")
        await clean(target)


# Banco


async def lock(target: asyncpg.Connection) -> None:
    if not await target.fetchval("SELECT pg_try_advisory_xact_lock($1)", LOCK):
        raise ImportFailed("há outro envio em andamento no destino.")


async def clean(target: asyncpg.Connection) -> None:
    """Fora da transação: atualiza as estatísticas e libera o espaço das linhas antigas."""
    for table in (*COLUMNS, "game_import", "game_previous"):
        await target.execute(f"VACUUM ANALYZE {table}")


async def database_size(connection: asyncpg.Connection) -> int:
    return await connection.fetchval("SELECT pg_database_size(current_database())")


def _open_for(started: float) -> str:
    return f"Transação aberta por {monotonic() - started:.1f} s, sem bloquear a leitura.".replace(".", ",", 1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Envia os dados do jogo para outro banco.")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--send", action="store_true", help="grava, depois da confirmação")
    action.add_argument("--restore", action="store_true", help="desfaz o último envio")
    parser.add_argument("--allow-older", action="store_true", help="aceita um patch mais antigo")
    parser.add_argument("--allow-drop", action="store_true", help="aceita uma queda grande")
    options = parser.parse_args()
    try:
        asyncio.run(
            restore() if options.restore
            else send(options.send, options.allow_older, options.allow_drop)
        )
    except ImportFailed as exc:
        sys.exit(f"Erro: {exc} Nada foi alterado.")
    except asyncpg.InvalidAuthorizationSpecificationError:
        sys.exit("Erro: usuário ou senha recusados pelo banco.")
    except (asyncpg.UndefinedTableError, asyncpg.UndefinedColumnError):
        sys.exit("Erro: faltam migrações em um dos bancos. Nada foi alterado.")
    except asyncpg.PostgresError as exc:
        sys.exit(f"Erro no banco: {exc}")
    except (OSError, TimeoutError, ValueError, asyncpg.InterfaceError) as exc:
        # O texto destes erros pode trazer partes da URL.
        sys.exit(f"Erro: a conexão com o banco falhou ({type(exc).__name__}).")


if __name__ == "__main__":
    main()
