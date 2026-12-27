"""O nome exibido do projeto, no app, no site e na API."""

import json
import re
import unittest
from pathlib import Path

from offline import Sources, start_app

ROOT = Path(__file__).resolve().parents[1]


class NameTests(unittest.TestCase):
    def test_app_and_api_use_the_project_name(self):
        app = json.loads((ROOT / "mobile/app.json").read_text(encoding="utf-8"))["expo"]
        self.assertEqual((app["name"], app["slug"]), ("Guia BDO", "guia-bdo"))
        schema = start_app(self, Sources(), docs="on").get("/openapi.json").json()
        self.assertEqual(schema["info"]["title"], "Guia BDO API")

    def test_old_name_is_gone(self):
        files = [
            *ROOT.glob("api/*.*"), *ROOT.glob("mobile/src/*"),
            ROOT / "mobile/app.json", ROOT / "mobile/App.tsx", ROOT / "mobile/README.md",
        ]
        for file in files:
            if file.is_file():
                text = file.read_text(encoding="utf-8")
                self.assertIsNone(re.search(r"bdo[ -]companion", text, re.IGNORECASE), file.name)


if __name__ == "__main__":
    unittest.main()
