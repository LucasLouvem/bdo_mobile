"""Contrato da CLI de política de caminhos, sem criar arquivos de exemplo."""

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class PolicyTests(unittest.TestCase):
    def assert_exit(self, expected, *paths):
        result = subprocess.run(
            [sys.executable, "ci/policy.py", *paths],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(result.returncode, expected, result.stderr or result.stdout)

    def test_blocked_paths(self):
        for path in (".env", "api/.env.production", "key.pem", "api/keys/test.pem"):
            with self.subTest(path=path):
                self.assert_exit(1, path)

    def test_allowed_paths(self):
        for path in ("mobile/.env.example", "README.md", "api/main.py"):
            with self.subTest(path=path):
                self.assert_exit(0, path)

    def test_all_allowed(self):
        self.assert_exit(0, "README.md", "mobile/.env.example", "api/main.py")

    def test_blocked_among_allowed(self):
        self.assert_exit(1, "README.md", "api/.env.production", "mobile/App.tsx")
