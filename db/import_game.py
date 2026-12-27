"""Importa os dados extraídos do jogo para o banco local. Pode ser repetido.

Lê e confere tudo antes de abrir a conexão. A troca é uma transação: quem consulta vê a
importação anterior até o fim, e uma falha no meio a mantém. Com --compare, só mostra o que mudaria.
"""

import argparse
import asyncio
import gzip
import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Iterator
from datetime import date
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import parse_qsl, urlsplit

import asyncpg
from game_diff import COLUMNS, read_version, report
from pydantic import BaseModel, Field, ValidationError

# Diferente da trava das migrações.
LOCK = 1735171201
REGION = "SA"
LOCAL_HOSTS = {"127.0.0.1", "::1", "localhost"}
CHUNK = 1 << 20

# Os limites das colunas.
Id = Annotated[int, Field(ge=1, le=2**31 - 1)]
Count = Annotated[int, Field(ge=0, le=2**31 - 1)]
Grade = Annotated[int, Field(ge=0, le=2**15 - 1)]

type Row = tuple[Any, ...]
type Tables = dict[str, tuple[list[str], list[Row]]]


class ImportFailed(Exception):
    """A mensagem vai para quem roda o comando."""


# Leitura


def read_rows(path: Path, chunk: int = CHUNK) -> Iterator[dict[str, Any]]:
    """Os objetos de uma lista JSON, um a um: há arquivo com centenas de MB."""
    corrupted = ImportFailed(f"{path.name} está corrompido ou não é uma lista de objetos.")
    decoder = json.JSONDecoder()
    try:
        with path.open(encoding="utf-8") as file:
            text, position, ended = "", 0, False

            def peek() -> str:
                """O próximo caractere que não é espaço; vazio no fim do arquivo."""
                nonlocal text, position, ended
                while True:
                    while position < len(text) and text[position].isspace():
                        position += 1
                    if position < len(text) or ended:
                        return text[position : position + 1]
                    text, position = file.read(chunk), 0
                    ended = not text

            if peek() != "[":
                raise corrupted
            position += 1
            separator = "["
            while (character := peek()) != "]" or separator == ",":
                if separator != "[" and separator != ",":
                    raise corrupted
                if character != "{":
                    raise corrupted
                size = chunk
                while True:
                    try:
                        row, position = decoder.raw_decode(text, position)
                        break
                    except json.JSONDecodeError:
                        # Pode só faltar o resto do objeto. Dobrar evita reler demais um objeto grande.
                        more = file.read(size)
                        if not more:
                            raise corrupted from None
                        text, position, size = text[position:] + more, 0, size * 2
                yield row
                separator = peek()
                if separator == ",":
                    position += 1
                elif separator != "]":
                    raise corrupted
            position += 1
            if peek():
                raise corrupted
    except OSError as exc:
        raise ImportFailed(f"não foi possível ler {path.name} ({type(exc).__name__}).") from exc
    except UnicodeDecodeError as exc:
        raise corrupted from exc


_COLOR = re.compile(r"<PA(?:OldColor|Colou?r?0x[0-9a-fA-F]+)>?")
_IN_PARENTHESES = re.compile(r"[ \t]*\([ \t]*\{\w+:\w+\}[ \t]*\)")
_KEY = re.compile(r"\{KeyBind:\w+\}")
_TOKEN = re.compile(r"[ \t]*\{\w+:\w+\}")
_ONLY_LABEL = re.compile(r"[^\w]*(?:[^:\n]*:)?[^\w]*")


def clean_text(text: str | None) -> str | None:
    """Tira as cores e os marcadores que só o jogo sabe preencher."""
    lines = []
    for line in _COLOR.sub("", text or "").splitlines():
        cleaned = _KEY.sub("[tecla do jogo]", _IN_PARENTHESES.sub("", line))
        cleaned = _TOKEN.sub("", cleaned)
        # Sem o marcador, sobrou só o rótulo ou a pontuação.
        if cleaned != line and _TOKEN.search(line) and _ONLY_LABEL.fullmatch(cleaned):
            continue
        lines.append(cleaned.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip() or None


# Formato dos arquivos. Só o que é usado; o resto é ignorado.


class Urns(BaseModel):
    urns: list[str] | None = None


class Reference(BaseModel):
    urn: str


class Stat(BaseModel):
    statId: str | None = None
    op: str | None = None
    value: float | None = None
    unit: str | None = None


class Stats(BaseModel):
    stats: list[Stat] | None = None


class Effects(BaseModel):
    durationMs: int | None = None
    cooldownMs: int | None = None
    stats: Stats | None = None


class Item(BaseModel):
    urn: str
    id: Id
    name: str | None = None
    description: str | None = None
    useText: str | None = None
    icon: str | None = None
    # O jogo só tem o nome e o texto do registro.
    ghost: bool = False
    grade: Grade
    category: str | None = None
    marketCategory: str | None = None
    marketSubCategory: str | None = None
    marketable: bool = False
    weight: float | None = None
    classes: list[str] | None = None
    maxDurability: Count | None = None
    maxEnhance: Count | None = None
    enhancement: Reference | None = None
    effects: Effects | None = None
    gatheredFrom: list[str] | None = None
    vendors: Urns | None = None


class RecipeInput(BaseModel):
    item: str
    count: Id | None = None
    level: Id | None = None


class Recipe(BaseModel):
    output: str
    type: str
    station: str | None = None
    byproductOf: str | None = None
    inputs: list[RecipeInput]
    countsUnknown: bool = False


class Spawn(BaseModel):
    regionName: str | None = None


class Npc(BaseModel):
    urn: str
    id: Id
    name: str
    title: str | None = None
    spawns: list[Spawn] | None = None


class Node(BaseModel):
    urn: str
    key: Id
    name: str
    managerNode: str | None = None
    products: Urns | None = None


class World(BaseModel):
    nodes: list[Node]


class Level(BaseModel):
    """Os atributos que a ficha mostra."""

    level: int
    ap: float | None = None
    apMin: float | None = None
    apMax: float | None = None
    dp: float | None = None
    accuracy: float | None = None
    evasion: float | None = None
    damageReduction: float | None = None
    maxHp: float | None = None


class Enhancement(BaseModel):
    urn: str
    levels: list[Level]


def parse[T: BaseModel](model: type[T], row: object, file: str) -> T:
    try:
        return model.model_validate(row)
    except ValidationError as exc:
        error = exc.errors()[0]
        field = ".".join(map(str, error["loc"]))
        raise ImportFailed(f"{file}: campo {field} inválido ({error['type']}).") from exc


def load[T: BaseModel](folder: Path, file: str, model: type[T]) -> Iterator[T]:
    for row in read_rows(folder / file):
        yield parse(model, row, file)


# Conferência e montagem das tabelas

# O caminho vem da extração: nada além de pastas e nomes simples.
_ICON = re.compile(r"icons/((?:[\w-]+/)*[\w -]+\.webp)", re.ASCII)


def _images(folder: Path, items: dict[int, Item]) -> tuple[dict[str, str], dict[str, bytes]]:
    """O hash da imagem de cada item, por urn, só quando o arquivo existe, e o conteúdo de cada hash."""
    path = folder / "asset_redirects.json"
    try:
        redirects = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ImportFailed(f"não foi possível ler {path.name} ({type(exc).__name__}).") from exc
    except ValueError as exc:
        raise ImportFailed(f"{path.name} está corrompido.") from exc
    if not isinstance(redirects, dict):
        raise ImportFailed(f"{path.name} não é um objeto.")
    root = folder / "icons"
    files = {file.relative_to(root).as_posix() for file in root.rglob("*.webp")}
    known = {item.urn for item in items.values()}
    hashes: dict[str, str] = {}
    images, contents = {}, {}
    for urn, target in redirects.items():
        if not urn.startswith("urn::item:"):
            continue
        match = _ICON.fullmatch(target) if isinstance(target, str) else None
        if not match:
            raise ImportFailed(f"{path.name}: caminho inválido em {urn}.")
        file = match[1]
        if file not in files or urn not in known:
            continue
        if file not in hashes:
            content = _read_image(root, file)
            hashes[file] = hashlib.sha256(content).hexdigest()[:32]
            contents[hashes[file]] = content
        images[urn] = hashes[file]
    return images, contents


def _read_image(root: Path, file: str) -> bytes:
    path = (root / file).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ImportFailed(f"icons/{file} aponta para fora da pasta.")
    try:
        content = path.read_bytes()
    except OSError as exc:
        raise ImportFailed(f"não foi possível ler icons/{file} ({type(exc).__name__}).") from exc
    if content[:4] != b"RIFF" or content[8:12] != b"WEBP":
        raise ImportFailed(f"icons/{file} não é uma imagem WebP.")
    return content


def id_of(urn: str, kind: str, known: Iterable[int], owner: str) -> int:
    match = re.fullmatch(rf"urn::{kind}:([1-9]\d{{0,9}})", urn, re.ASCII)
    if not match or int(match[1]) not in known:
        label = kind.rpartition(":")[2]
        raise ImportFailed(f"{owner} cita o {label} {match[1] if match else urn}, que não existe.")
    return int(match[1])


def by_id[T: (Item, Npc)](rows: Iterable[T], kind: str, file: str) -> dict[int, T]:
    found: dict[int, T] = {}
    for row in rows:
        if row.id in found:
            raise ImportFailed(f"{file}: {kind} {row.id} repetido.")
        if row.urn != f"urn::{kind}:{row.id}":
            raise ImportFailed(f"{file}: o urn do {kind} {row.id} não corresponde ao ID.")
        found[row.id] = row
    if not found:
        raise ImportFailed(f"{file} está vazio.")
    return found


def build(recipes_dir: Path, game_dir: Path) -> Tables:
    items = by_id(load(recipes_dir, "items.json", Item), "item", "items.json")
    npcs = by_id(load(game_dir, "npcs.json", Npc), "npc", "npcs.json")
    recipes = _recipes(recipes_dir, items)
    nodes, producers = _nodes(game_dir, items)
    stats = _base_stats(game_dir, items)
    images, contents = _images(game_dir, items)
    used = _used_items(recipes)
    return {
        "game_items": (
            COLUMNS["game_items"],
            [
                (
                    item.id, item.name or None, clean_text(item.description),
                    clean_text(item.useText), item.grade, item.category, item.marketCategory,
                    item.marketSubCategory, item.marketable, item.weight, item.classes or [],
                    item.maxDurability, item.maxEnhance, stats.get(item.id), _compact(item.effects),
                    item.gatheredFrom or [],
                    [
                        id_of(urn, "npc", npcs, f"O item {item.id}")
                        for urn in (item.vendors and item.vendors.urns) or []
                    ],
                    producers.get(item.id, []),
                    images.get(item.urn), _is_internal(item, used),
                )
                for item in items.values()
            ],
        ),
        "game_recipes": (COLUMNS["game_recipes"], recipes),
        "game_npcs": (
            COLUMNS["game_npcs"],
            [
                (
                    npc.id, npc.name or None, (npc.title or "").strip("<>") or None,
                    list(dict.fromkeys(s.regionName for s in npc.spawns or [] if s.regionName)),
                )
                for npc in npcs.values()
            ],
        ),
        "game_nodes": (COLUMNS["game_nodes"], nodes),
        "game_images": (COLUMNS["game_images"], list(contents.items())),
    }


def pack_names(tables: Tables) -> bytes:
    """O que a API lê ao iniciar: os nomes da busca em um registro só. Quem o lê é api/game.py."""
    columns, rows = tables["game_items"]
    items = [dict(zip(columns, row, strict=True)) for row in rows]
    items = sorted((i for i in items if i["name"] and not i["internal"]), key=lambda i: i["id"])
    ids = [item["id"] for item in items]
    packed: dict[str, list] = {
        # A diferença para o anterior ocupa menos que o ID.
        "id": [item_id - before for before, item_id in zip([0, *ids], ids, strict=False)],
        # Do hash, só o que a API usa: ele quase não comprime.
        "image": [item["image"] and item["image"][:8] for item in items],
        **{name: [item[name] for item in items] for name in ("name", "category", "market_category")},
    }
    content = json.dumps(packed, ensure_ascii=False, separators=(",", ":")).encode()
    # Sem a hora, o mesmo conteúdo dá sempre os mesmos bytes.
    return gzip.compress(content, 9, mtime=0)


# A imagem dos registros de conhecimento.
_KNOWLEDGE_ICON = "_know_icon.dds"


def _is_internal(item: Item, used: set[int]) -> bool:
    """Se o registro não é um item. O que uma receita ainda cita continua valendo como item."""
    knowledge = (item.icon or "").lower().endswith(_KNOWLEDGE_ICON)
    return knowledge or (item.ghost and item.id not in used)


def _used_items(recipes: list[Row]) -> set[int]:
    used = set()
    for _, output, _, _, main, inputs in recipes:
        used |= {output, main, *(entry["id"] for entry in json.loads(inputs))}
    return used


def _recipes(folder: Path, items: dict[int, Item]) -> list[Row]:
    rows: list[Row] = []
    any_unknown = False
    for position, recipe in enumerate(load(folder, "recipes.json", Recipe)):
        owner = f"A receita {position} de {recipe.output}"
        inputs = []
        for entry in recipe.inputs:
            if entry.count is None and not recipe.countsUnknown:
                raise ImportFailed(f"{owner} tem um ingrediente sem quantidade.")
            inputs.append(
                {
                    "id": id_of(entry.item, "item", items, owner),
                    # O arquivo traz um número mesmo quando o jogo não o informa.
                    "count": None if recipe.countsUnknown else entry.count,
                    **({"level": entry.level} if entry.level else {}),
                }
            )
        any_unknown |= recipe.countsUnknown
        main = recipe.byproductOf
        rows.append(
            (
                position, id_of(recipe.output, "item", items, owner), recipe.type, recipe.station,
                id_of(main, "item", items, owner) if main else None, json.dumps(inputs),
            )
        )
    if not rows:
        raise ImportFailed("recipes.json está vazio.")
    if not any_unknown:
        raise ImportFailed(
            "recipes.json não marca nenhuma receita com countsUnknown: é a extração antiga, "
            "com quantidades erradas. Confira GAME_RECIPES_DIR."
        )
    return rows


def _nodes(folder: Path, items: dict[int, Item]) -> tuple[list[Row], dict[int, list[int]]]:
    """Os lugares de produção e, para cada item, os nodes que o têm entre os próprios produtos.

    O gatherNodes do item não serve: também cita nodes que produzem outra coisa.
    """
    path = folder / "world.json"
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ImportFailed(f"não foi possível ler world.json ({type(exc).__name__}).") from exc
    except ValueError as exc:
        raise ImportFailed("world.json está corrompido.") from exc
    nodes = {node.key: node for node in parse(World, content, "world.json").nodes}
    if not nodes:
        raise ImportFailed("world.json não tem nodes: está vazio.")
    rows: list[Row] = []
    producers: dict[int, list[int]] = defaultdict(list)
    for node in nodes.values():
        products = (node.products and node.products.urns) or []
        # Sem node principal, é um banco de investimento, e não um lugar de produção.
        if not products or not node.managerNode:
            continue
        owner = f"O node {node.key}"
        manager = nodes[id_of(node.managerNode, "world:node", nodes, owner)]
        rows.append((node.key, manager.name))
        for urn in dict.fromkeys(products):
            producers[id_of(urn, "item", items, owner)].append(node.key)
    return rows, producers


def _base_stats(folder: Path, items: dict[int, Item]) -> dict[int, str]:
    """Atributos sem aprimoramento, por item."""
    owners: dict[str, list[int]] = defaultdict(list)
    for item in items.values():
        if item.enhancement:
            owners[item.enhancement.urn].append(item.id)
    stats: dict[int, str] = {}
    for enhancement in load(folder, "item_enhancements.json", Enhancement):
        base = next((level for level in enhancement.levels if level.level == 0), None)
        content = base and base.model_dump_json(exclude_none=True, exclude={"level"})
        for item_id in owners.pop(enhancement.urn, []):
            if content and content != "{}":
                stats[item_id] = content
    if owners:
        urn, ids = next(iter(owners.items()))
        raise ImportFailed(f"O item {ids[0]} cita o aprimoramento {urn}, que não existe.")
    return stats


def _compact(effects: Effects | None) -> str | None:
    content = effects.model_dump_json(exclude_none=True) if effects else "{}"
    return content if content != "{}" else None


# Banco


def local_url(url: str | None) -> str:
    """Só o banco desta máquina: os dados do jogo não podem ir para produção."""
    refused = ImportFailed("MIGRATION_DATABASE_URL precisa apontar para o banco local.")
    try:
        parts = urlsplit(url or "")
        host = parts.hostname
        # Estes parâmetros trocariam o servidor da URL.
        redirects = {name.lower() for name, _ in parse_qsl(parts.query, keep_blank_values=True)} & {
            "host", "hostaddr", "service", "servicefile",
        }
    except ValueError:
        raise refused from None
    if parts.scheme not in ("postgresql", "postgres") or host not in LOCAL_HOSTS or redirects:
        raise refused
    return url or ""


async def add_images(connection: asyncpg.Connection, rows: list[Row]) -> None:
    """Só as que faltam: são 70 MB, e quase nenhuma muda de um patch para o outro."""
    stored = {row["hash"] for row in await connection.fetch("SELECT hash FROM game_images")}
    missing = [row for row in rows if row[0] not in stored]
    await connection.copy_records_to_table("game_images", columns=COLUMNS["game_images"], records=missing)


async def replace(url: str, patch: date, tables: Tables) -> None:
    images = tables["game_images"][1]
    connection = await asyncpg.connect(url, timeout=10)
    try:
        async with connection.transaction():
            await connection.execute("SELECT pg_advisory_xact_lock($1)", LOCK)
            for table, (columns, rows) in tables.items():
                if table == "game_images":
                    continue
                # DELETE, e não TRUNCATE, que faria a API esperar até o fim. Os nomes são fixos.
                await connection.execute(f"DELETE FROM {table}")  # nosec B608
                await connection.copy_records_to_table(table, columns=columns, records=rows)
            await add_images(connection, images)
            await connection.execute(
                "DELETE FROM game_images WHERE NOT hash = ANY($1::text[])", [row[0] for row in images]
            )
            # Só um envio pode ser desfeito.
            await connection.execute("DELETE FROM game_previous")
            await connection.execute("DELETE FROM game_import")
            await connection.execute(
                "INSERT INTO game_import (region, patch, items, recipes, names) "
                "VALUES ($1, $2, $3, $4, $5)",
                REGION,
                patch,
                len(tables["game_items"][1]),
                len(tables["game_recipes"][1]),
                pack_names(tables),
            )
        # Fora da transação: atualiza as estatísticas e libera o espaço das linhas antigas.
        for table in tables:
            await connection.execute(f"VACUUM ANALYZE {table}")
    finally:
        await connection.close()


async def compare_with_database(url: str, patch: date, tables: Tables) -> str:
    """O que mudaria, com a extração em tabelas temporárias, que somem no fim."""
    connection = await asyncpg.connect(url, timeout=10)
    try:
        for table, (columns, rows) in tables.items():
            await connection.execute(f"CREATE TEMP TABLE new_{table} (LIKE {table})")
            await connection.copy_records_to_table(f"new_{table}", columns=columns, records=rows)
        new = await read_version(connection, patch, "new_")
        old = await read_version(connection, await connection.fetchval("SELECT patch FROM game_import"))
        return await report(new, old, connection, connection, "new_")
    finally:
        await connection.close()


# Comando


def folder_from(name: str) -> Path:
    value = os.environ.get(name)
    if not value or not Path(value).is_dir():
        raise ImportFailed(f"{name} precisa ser uma pasta existente.")
    return Path(value).resolve()


def patch_of(recipes_dir: Path) -> date:
    """A extração não traz a data do patch. Vem de GAME_PATCH ou do fim do nome da pasta."""
    value = os.environ.get("GAME_PATCH") or recipes_dir.name[-10:]
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ImportFailed("informe o patch em GAME_PATCH, como 2026-12-24.") from None


def run(only_compare: bool) -> str:
    url = local_url(os.environ.get("MIGRATION_DATABASE_URL"))
    recipes_dir, game_dir = folder_from("GAME_RECIPES_DIR"), folder_from("GAME_DATA_DIR")
    patch = patch_of(recipes_dir)
    tables = build(recipes_dir, game_dir)
    if only_compare:
        return asyncio.run(compare_with_database(url, patch, tables))
    columns, items = tables["game_items"]
    icons = sum(row[columns.index("image")] is not None for row in items)
    internal = sum(row[columns.index("internal")] for row in items)
    asyncio.run(replace(url, patch, tables))
    counts = [len(rows) for _, rows in tables.values()]
    return (
        f"Importados {counts[0]} itens ({icons} com imagem, em {counts[4]} arquivos; {internal} registros internos), "
        f"{counts[1]} receitas, "
        f"{counts[2]} NPCs e {counts[3]} nodes de produção ({REGION}, patch de {patch})."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Importa os dados do jogo para o banco local.")
    parser.add_argument("--compare", action="store_true", help="só mostra o que mudaria")
    options = parser.parse_args()
    try:
        print(run(options.compare))
    except ImportFailed as exc:
        sys.exit(f"Erro: {exc} Nada foi alterado.")
    except asyncpg.InvalidAuthorizationSpecificationError:
        sys.exit("Erro: usuário ou senha recusados pelo banco.")
    except (asyncpg.UndefinedTableError, asyncpg.UndefinedColumnError):
        sys.exit("Erro: faltam tabelas. Rode npm run db:migrate antes.")
    except asyncpg.PostgresError as exc:
        sys.exit(f"Erro no banco: {exc}")
    except (OSError, TimeoutError, ValueError, asyncpg.InterfaceError) as exc:
        # O texto destes erros pode trazer partes da URL.
        sys.exit(f"Erro: não foi possível conectar ao banco ({type(exc).__name__}).")


if __name__ == "__main__":
    main()
