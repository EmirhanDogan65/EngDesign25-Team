"""Tur 1 • uygulamanın katman sınırları. Kasım arşivi ve testler kapsam dışı."""

import ast
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Architecture(unittest.TestCase):
    def test_python_boundaries(self):
        modules = ROOT / "forum"
        expected = {
            "server",
            "accounts",
            "topics",
            "search",
            "moderation",
            "live",
            "gemini",
            "db",
        }
        self.assertFalse(expected - {p.stem for p in modules.glob("*.py")})
        for path in [ROOT / "main.py", *modules.rglob("*.py")]:
            for node in ast.walk(ast.parse(path.read_text())):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom):
                    names = [f"{node.module}.{a.name}" for a in node.names]
                for name in names:
                    if name.split(".")[0] == "sqlite3":
                        self.assertEqual(path, modules / "db.py", name)
                    if name == "urllib.request" or name.startswith("urllib.request."):
                        self.assertEqual(path, modules / "gemini.py", name)
                if path.name == "server.py":
                    if isinstance(node, ast.Attribute):
                        self.assertNotIn(
                            node.attr, ("execute", "executemany", "executescript")
                        )
                    if isinstance(node, ast.Constant) and isinstance(node.value, str):
                        self.assertNotRegex(
                            node.value,
                            r"(?is)\b(select\s+.+?\s+from|insert\s+into|update\s+\w+\s+set|delete\s+from|create\s+table|pragma\s+)\b",
                        )

    def test_browser_boundaries(self):
        root = ROOT / "web" / "js"
        for name in ("app.js", "api.js", "route.js"):
            self.assertTrue((root / name).is_file())
        for path in root.rglob("*.js"):
            source = path.read_text()
            with self.subTest(path=path.name):
                self.assertNotIn("innerHTML", source)
                if path != root / "api.js":
                    self.assertNotRegex(source, r"\b(?:fetch|EventSource)\b")
                if path != root / "route.js":
                    self.assertNotRegex(
                        source, r"\b(?:location|history)\s*[.\[]|\blocation\s*="
                    )


if __name__ == "__main__":
    unittest.main()
