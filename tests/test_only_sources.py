"""Só há duas fontes: os dados do jogo e a Arsha."""

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Escritos em partes, para este arquivo não encontrar a si mesmo.
REMOVED = re.compile("bdo" + "db|wi" + "ki|velia" + "inn|velia" + " inn|raw.github" + "usercontent", re.IGNORECASE)
FOLDERS = ("api", "db", "tests", "scripts", "mobile/src", "mobile/README.md", "README.md", ".env.example")
# A migração precisa citar o que apaga.
ALLOWED = {"0003_only_game_and_market.sql"}


class RemovedSourceTests(unittest.TestCase):
    def test_nothing_mentions_the_removed_sources(self):
        for name in FOLDERS:
            root = ROOT / name
            files = [root] if root.is_file() else root.rglob("*")
            for file in files:
                hidden = {".venv", "__pycache__", "node_modules"} & set(file.parts)
                if hidden or file.name in ALLOWED or file.suffix not in (
                    ".py", ".sql", ".sh", ".md", ".ts", ".tsx", ".cjs", ".example", "",
                ) or not file.is_file():
                    continue
                with self.subTest(file=str(file.relative_to(ROOT))):
                    self.assertIsNone(REMOVED.search(file.read_text(encoding="utf-8")))
