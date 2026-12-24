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
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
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
            source = path.read_text(encoding="utf-8")
            with self.subTest(path=path.name):
                self.assertNotIn("innerHTML", source)
                if path != root / "api.js":
                    self.assertNotRegex(source, r"\b(?:fetch|EventSource)\b")
                if path != root / "route.js":
                    self.assertNotRegex(
                        source, r"\b(?:location|history)\s*[.\[]|\blocation\s*="
                    )



class FileEncoding(unittest.TestCase):
    """Windows opens text files as cp1252 unless told otherwise: Turkish letters turn into mojibake."""

    def test_text_files_name_their_encoding(self):
        missing = []
        paths = [ROOT / "main.py", ROOT / "genis_demo.py", *(ROOT / "forum").glob("*.py"), *(ROOT / "checks").glob("*.py")]
        for path in paths:
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute | ast.Name)):
                    continue
                name = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id
                text_call = name in ("read_text", "write_text") or (name == "open" and not _binary(node))
                if text_call and not any(k.arg == "encoding" for k in node.keywords):
                    if name == "open" and isinstance(node.func, ast.Attribute) and node.func.attr == "open" and _owner(node) in ("urllib.request", "webbrowser"):
                        continue
                    missing.append(f"{path.name}:{node.lineno} {name}")
        self.assertEqual(missing, [])


def _binary(call):
    args = [a.value for a in call.args[1:2] if isinstance(a, ast.Constant)]
    args += [k.value.value for k in call.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)]
    return any("b" in str(a) for a in args)


def _owner(call):
    return ast.unparse(call.func.value) if isinstance(call.func, ast.Attribute) else ""


if __name__ == "__main__":
    unittest.main()
