"""A API contra o banco local, com os dados reais do jogo. Só a pedido; veja api/README.md.

O esperado vem de SQL direto, e os itens são escolhidos na hora: nenhum dado do jogo fica aqui.
"""

import asyncio
import json
import os
import re
import sys
import unittest
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote, urlsplit
from urllib.request import urlopen

import asyncpg

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "api"))
from names import normalize

BASE = os.environ["BDO_API_URL"].rstrip("/")
DATABASE = os.environ["DATABASE_URL"]
BRONZE = 4067
# Dois por categoria do jogo: um negociável com receita e outro qualquer, sempre os mesmos.
SAMPLE = """
SELECT DISTINCT ON (category, pick) id FROM (
    SELECT i.id, i.category, 1 AS pick, i.id AS sort FROM game_items i
    WHERE marketable AND name IS NOT NULL AND EXISTS (SELECT FROM game_recipes WHERE output_id = i.id)
    UNION ALL
    SELECT id, category, 2, hashint4(id) FROM game_items WHERE NOT marketable AND name IS NOT NULL AND NOT internal
) AS options ORDER BY category, pick, sort
"""


def rows(query, *args):
    async def run():
        connection = await asyncpg.connect(DATABASE, timeout=5)
        try:
            return await connection.fetch(query, *args)
        finally:
            await connection.close()

    if urlsplit(DATABASE).hostname not in ("127.0.0.1", "::1", "localhost"):
        raise ValueError("Só o banco desta máquina.")
    return asyncio.run(run())


def get(path):
    try:
        response = urlopen(BASE + path, timeout=30)
    except HTTPError as error:
        response = error
    with response:
        body = response.read()
        return response.status, json.loads(body) if "json" in response.headers["content-type"] else body


def signature(record):
    """Os ingredientes como no banco, sem depender da ordem."""
    return tuple(sorted((i["id"], i.get("count") or 0, i.get("level") or 0) for i in record))


class LocalData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ids = [BRONZE, *(row["id"] for row in rows(SAMPLE))]
        cls.items = rows(
            "SELECT * FROM game_items WHERE id = ANY($1::int[]) ORDER BY id <> $2, category, id", ids, BRONZE
        )

    def ok(self, path):
        status, body = get(path)
        self.assertEqual(status, 200, f"{path}: {body}"[:300])
        return body

    def each(self):
        for record in self.items:
            with self.subTest(id=record["id"], category=record["category"]):
                yield record

    def test_sample(self):
        self.assertGreaterEqual(len(self.items), 20)
        self.assertGreaterEqual(len({record["category"] for record in self.items}), 15)
        print("\nItens:", ", ".join(f"{r['id']} {r['category'] or '-'}" for r in self.items))

    def test_sheet(self):
        for record in self.each():
            info = self.ok(f"/items/{record['id']}")
            self.assertEqual((info["id"], info["grade"]), (record["id"], record["grade"]))
            if record["description"]:
                self.assertEqual(info["description"], record["description"])
            self.assertEqual(len(info["classes"]), len(record["classes"]))
            for label, column in (("Peso", "weight"), ("Durabilidade", "max_durability"), ("Aprimoramento", "max_enhance")):
                shown = re.sub(r"[^\d,]", "", info["stats"].get(label, "0")).replace(",", ".")
                self.assertAlmostEqual(float(shown), record[column] or 0, msg=label)
            if record["image"]:
                self.assertEqual(self.ok(info["iconUrl"])[:4], b"RIFF")

    def test_search_in_portuguese_and_english(self):
        english = 0
        for record in self.each():
            info = self.ok(f"/items/{record['id']}")
            queries = {record["name"], info["name"], normalize(record["name"])}
            if normalize(info["nameEn"]) != normalize(info["name"]):
                queries.add(info["nameEn"])
                english += 1
            for query in queries:
                found = {row["id"] for row in self.ok(f"/search?q={quote(query)}")}
                if record["id"] not in found:
                    # Está em uma linha de mesmo nome: a ficha dela tem de levar a ele.
                    others = self.versions(record["id"])
                    self.assertTrue(found & others, query)
        self.assertGreaterEqual(english, 10)
        print("\nCom nome em inglês:", english)

    def test_internal_records_stay_out(self):
        """Quem divide o nome com um item negociável não aparece com ele; os outros continuam."""
        shared = rows(
            "SELECT a.id, array_agg(b.id) FILTER (WHERE b.internal) AS internal FROM game_items a "
            "JOIN game_items b ON b.name = a.name AND b.id <> a.id WHERE a.marketable "
            "GROUP BY a.id HAVING bool_or(b.internal) ORDER BY hashint4(a.id) LIMIT 40"
        )
        self.assertEqual(len(shared), 40)
        for record in shared:
            with self.subTest(id=record["id"]):
                self.assertFalse(self.versions(record["id"]) & set(record["internal"]))

    def versions(self, item_id):
        ids, offset = set(), 0
        while True:
            page = self.ok(f"/items/{item_id}/versions?offset={offset}")
            ids |= {version["id"] for version in page["versions"]}
            offset += 10
            if offset >= page["total"]:
                return ids

    def test_recipes_and_ingredients(self):
        cards = opened = 0
        for record in self.each():
            stored = rows("SELECT * FROM game_recipes WHERE output_id = $1", record["id"])
            recipes = self.ok(f"/items/{record['id']}/recipes")
            cards += len(recipes)
            self.assertEqual(
                Counter(i for recipe in recipes for i in recipe["ids"]), Counter(str(row["id"]) for row in stored)
            )
            expected = {
                (r["type"], r["station"], r["byproduct_of"], signature(json.loads(r["inputs"]))) for r in stored
            }
            self.assertEqual({option for recipe in recipes for option in self.expand(recipe)}, expected)
            refs = {ref["id"]: ref for r in recipes for i in r["ingredients"] for ref in (i, *i["alternatives"])}
            for item_id, ref in list(refs.items())[:25]:
                opened += 1
                info = self.ok(f"/items/{item_id}")
                self.assertEqual((info["id"], info["name"]), (item_id, ref["name"] or "Item sem nome"))
        print("\nReceitas:", cards, "• ingredientes abertos:", opened)

    def expand(self, recipe):
        """As receitas do banco que o cartão representa."""
        by = recipe["byproductOf"]
        options = [[{**i, "id": x["id"], "count": i["quantity"]} for x in (i, *i["alternatives"])] for i in recipe["ingredients"]]
        return {
            (recipe["type"], recipe["station"], by and by["id"], signature(choice)) for choice in product(*options)
        }

    def test_uses(self):
        """Tudo que o banco diz que se faz com o item, sem faltar nem sobrar."""
        most_used = rows(
            "SELECT (i->>'id')::int AS id FROM game_recipes, json_array_elements(inputs) AS i "
            "GROUP BY 1 ORDER BY count(DISTINCT output_id) DESC LIMIT 3"
        )
        made = rows("SELECT id, output_id, type, station, byproduct_of, inputs FROM game_recipes")
        names = {row["id"]: row["name"] for row in rows("SELECT id, name FROM game_items")}
        total = 0
        for item_id in [row["id"] for row in (*most_used, *self.items)]:
            with self.subTest(id=item_id):
                expected = defaultdict(lambda: (set(), set()))
                for recipe in made:
                    for entry in json.loads(recipe["inputs"]):
                        if entry["id"] == item_id and recipe["byproduct_of"] is None and recipe["output_id"] != item_id:
                            methods, counts = expected[recipe["output_id"]]
                            methods.add((recipe["type"], recipe["station"]))
                            counts.add(entry["count"])
                shown, offset = [], 0
                while offset is not None:
                    page = self.ok(f"/items/{item_id}/uses?offset={offset}")
                    self.assertEqual(page["total"], len(expected))
                    shown += page["items"]
                    offset = page["nextOffset"]
                self.assertEqual(sorted(row["id"] for row in shown), sorted(expected))
                for row in shown:
                    methods, counts = expected[row["id"]]
                    self.assertEqual({(m["type"], m["station"]) for m in row["methods"]}, methods)
                    self.assertEqual(row["quantity"], next(iter(counts)) if len(counts) == 1 else None)
                    self.assertEqual(row["name"], names[row["id"]])
                total += len(shown)
        print("\nProdutos conferidos:", total)

    def test_sources(self):
        for record in self.each():
            groups = {group["method"]: group["total"] for group in self.ok(f"/items/{record['id']}/sources")}
            places = rows("SELECT DISTINCT place FROM game_nodes WHERE id = ANY($1)", record["node_ids"])
            self.assertEqual(groups.get("nodes", 0), len(places))
            self.assertEqual(groups.get("gathering", 0), len(set(record["gathered_from"])))
            named = rows("SELECT DISTINCT name FROM game_npcs WHERE id = ANY($1) AND name IS NOT NULL", record["vendor_ids"])
            self.assertGreaterEqual(groups.get("vendors", 0), len(named))
            self.assertEqual("vendors" in groups, bool(named))

    def test_bronze_down_to_the_raw_materials(self):
        """Todo o caminho por ID, sem se perder em ciclos."""
        seen, queue = set(), [BRONZE]
        while queue and len(seen) < 150:
            item_id = queue.pop(0)
            if item_id in seen:
                continue
            seen.add(item_id)
            self.assertEqual(self.ok(f"/items/{item_id}")["id"], item_id)
            queue += [i["id"] for recipe in self.ok(f"/items/{item_id}/recipes") for i in recipe["ingredients"]]
        self.assertGreater(len(seen), 5)
        print("\nItens abertos a partir da barra:", len(seen), "• por abrir:", len(set(queue) - seen))

    def test_bronze_price_by_id(self):
        [row] = self.ok("/search?q=Bronze%20Ingot")
        self.assertEqual(row["id"], BRONZE)
        price = self.ok(f"/market/{row['id']}")
        self.assertEqual((price["id"], price["name"]), (BRONZE, row["name"]))
        self.assertGreater(price["enhancements"][0]["basePrice"], 0)


if __name__ == "__main__":
    unittest.main()
