"""Compara duas versões dos dados do jogo sem trazer o conteúdo: cada linha vira um resumo no banco."""

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date

import asyncpg

COLUMNS = {
    "game_items": [
        "id", "name", "description", "use_text", "grade", "category", "market_category",
        "market_subcategory", "marketable", "weight", "classes", "max_durability", "max_enhance",
        "base_stats", "effects", "gathered_from", "vendor_ids", "node_ids", "image", "internal",
    ],
    "game_recipes": ["id", "output_id", "type", "station", "byproduct_of", "inputs"],
    "game_npcs": ["id", "name", "title", "places"],
    "game_nodes": ["id", "place"],
    "game_images": ["hash", "content"],
}
# As que têm uma linha por registro do jogo. As imagens são comparadas só pelo hash.
RECORDS = ("game_items", "game_recipes", "game_npcs", "game_nodes")
EXAMPLES = 10


@dataclass
class Version:
    # Nulo quando ainda não há importação.
    patch: date | None
    # Por tabela, o resumo de cada linha.
    rows: dict[str, dict[int, bytes]]
    # Item produzido e resumo, sem a posição, que muda a cada extração.
    recipes: Counter[tuple[int, bytes]]
    images: set[str]


@dataclass
class Changes:
    new: list[int]
    changed: list[int]
    removed: list[int]

    def __bool__(self) -> bool:
        return bool(self.new or self.changed or self.removed)


def _digest(columns: list[str]) -> str:
    return f"decode(md5(ROW({', '.join(columns)})::text), 'hex')"


async def read_version(
    connection: asyncpg.Connection, patch: date | None, prefix: str = ""
) -> Version:
    """`prefix` escolhe tabelas temporárias com as mesmas colunas. Todos os nomes são fixos."""
    rows = {}
    for table in RECORDS:
        rows[table] = dict(
            await connection.fetch(f"SELECT id, {_digest(COLUMNS[table])} FROM {prefix}{table}")  # nosec B608
        )
    recipes = await connection.fetch(
        f"SELECT output_id, {_digest(COLUMNS['game_recipes'][1:])} FROM {prefix}game_recipes"  # nosec B608
    )
    images = await connection.fetch(f"SELECT hash FROM {prefix}game_images")  # nosec B608
    return Version(patch, rows, Counter(map(tuple, recipes)), {row["hash"] for row in images})


def compare(new: dict[int, bytes], old: dict[int, bytes]) -> Changes:
    return Changes(
        sorted(new.keys() - old.keys()),
        sorted(key for key in new.keys() & old.keys() if new[key] != old[key]),
        sorted(old.keys() - new.keys()),
    )


def same(new: Version, old: Version) -> bool:
    """Imagens a mais no destino são as guardadas para voltar atrás."""
    return new.patch == old.patch and new.rows == old.rows and new.images <= old.images


async def report(
    new: Version,
    old: Version,
    source: asyncpg.Connection,
    target: asyncpg.Connection,
    prefix: str = "",
) -> str:
    """O texto da comparação. `source` tem os nomes novos, com `prefix`, e `target`, os antigos."""
    items = compare(new.rows["game_items"], old.rows["game_items"])
    added, removed = new.recipes - old.recipes, old.recipes - new.recipes
    outputs = sorted({output for output, _ in added + removed})
    shown = [*items.new[:EXAMPLES], *items.changed[:EXAMPLES], *outputs[:EXAMPLES]]
    names = await _names(target, [*items.removed[:EXAMPLES], *outputs[:EXAMPLES]])
    names |= await _names(source, shown, prefix)
    images = sorted(new.images - old.images)
    size = await source.fetchval(
        f"SELECT coalesce(sum(length(content)), 0) FROM {prefix}game_images WHERE hash = ANY($1::text[])",  # nosec B608
        images,
    )
    lines = [
        f"Origem: {describe(new.patch)}.",
        f"Destino: {describe(old.patch)}.",
        f"Itens: {_counts(items)} ({len(new.rows['game_items'])} no total).",
        *_examples("Novos", items.new, names),
        *_examples("Alterados", items.changed, names),
        *_examples("Removidos", items.removed, names),
        (f"Receitas: {_count(added.total(), 'nova')}, {_count(removed.total(), 'removida')} "
        f"({new.recipes.total()} no total). Uma receita alterada conta nas duas."),
        *_examples("De", outputs, names),
        f"NPCs: {_counts(compare(new.rows['game_npcs'], old.rows['game_npcs']))}.",
        f"Nodes: {_counts(compare(new.rows['game_nodes'], old.rows['game_nodes']))}.",
        f"Imagens a enviar: {len(images)} ({megabytes(size)}).",
    ]
    return "\n".join(lines)


def describe(patch: date | None) -> str:
    return f"patch de {patch:%d/%m/%Y}" if patch else "vazio"


def megabytes(size: int) -> str:
    return f"{size / 1024 / 1024:.1f} MB".replace(".", ",")


async def _names(
    connection: asyncpg.Connection, ids: list[int], prefix: str = ""
) -> dict[int, str | None]:
    return dict(
        await connection.fetch(
            f"SELECT id, name FROM {prefix}game_items WHERE id = ANY($1::int[])", ids  # nosec B608
        )
    )


def _count(number: int, word: str) -> str:
    return f"{number} {word}{'' if number == 1 else 's'}"


def _counts(changes: Changes) -> str:
    return ", ".join(
        (
            _count(len(changes.new), "novo"),
            _count(len(changes.changed), "alterado"),
            _count(len(changes.removed), "removido"),
        )
    )


def _examples(label: str, ids: Iterable[int], names: dict[int, str | None]) -> list[str]:
    ids = list(ids)
    if not ids:
        return []
    more = f" e mais {len(ids) - EXAMPLES}" if len(ids) > EXAMPLES else ""
    listed = ", ".join(f"{names.get(i) or 'sem nome'} ({i})" for i in ids[:EXAMPLES])
    return [f"  {label}: {listed}{more}"]
