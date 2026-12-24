"""Tur 2 kabul testleri. Her koşu için geçici, anahtarsız gerçek sunucu."""

import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
DEMO_PASSWORD = "Forum25!demo"


class Client:
    def __init__(self, port):
        self.port = port
        self.cookie = ""

    def call(self, method, path, body=None, expected=200, **query):
        con = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Cookie": self.cookie} if self.cookie else {}
        raw = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            raw = json.dumps(body).encode()
        url = "/api/" + path + ("?" + urlencode(query) if query else "")
        try:
            con.request(method, url, raw, headers)
            response = con.getresponse()
            obj = json.loads(response.read())
            new = response.getheader("Set-Cookie")
            if new:
                self.cookie = new.split(";", 1)[0]
            statuses = expected if isinstance(expected, tuple) else (expected,)
            if response.status not in statuses:
                raise AssertionError(
                    (
                        method,
                        path,
                        response.status,
                        expected,
                        obj.get("detail") if isinstance(obj, dict) else None,
                    )
                )
            if response.status >= 400 and not obj.get("detail"):
                raise AssertionError((path, "Eksik hata"))
            return obj
        finally:
            con.close()

    def get(self, path, **query):
        return self.call("GET", path, **query)

    def login(self, username):
        return self.call(
            "POST", "login", dict(username=username, password=DEMO_PASSWORD)
        )["user"]


@contextmanager
def server(*, simulated_review=False, wide_demo=False):
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = dict(
            os.environ,
            PORT=str(port),
            FORUM_DB=str(Path(tmp) / "forum.db"),
            GEMINI_API_KEY="",
            **({"WIDE_DEMO": "1"} if wide_demo else {}),
        )
        # İnceleme kararı yalnızca bu geçici test sürecinde taklit edilir.
        command = [sys.executable, "main.py"]
        if wide_demo:  # 120 konuluk geniş demo (genis_demo.py), geçici veritabanıyla
            command = [sys.executable, "-c", "import os; from genis_demo import main; main(os.environ['FORUM_DB'])"]
        if simulated_review:
            command = [
                sys.executable,
                "-c",
                """
from forum import gemini
import os
if os.environ.get("WIDE_DEMO"):
    from genis_demo import main as _wide
    main = lambda: _wide(os.environ["FORUM_DB"])
else:
    from main import main
gemini.decide_ex = lambda text: dict(decision="review", reason="Sınırda örnek", cause=None, attempts=1, ms=1) if "İncelemeÖrneği" in text else dict(decision=None, reason=None, cause="no_key", attempts=0, ms=0)
main()
""",
            ]
        proc = subprocess.Popen(
            command,
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(150):
                if proc.poll() is not None:
                    raise RuntimeError("Sunucu başlatılamadı")
                try:
                    Client(port).get("session")
                    break
                except OSError:
                    time.sleep(0.05)
            else:
                raise TimeoutError("Sunucu hazır değil")
            yield port
        finally:
            proc.terminate()
            proc.wait(timeout=5)


def ranking(client):
    # Sabit sorgularda Kasım aynı önek adaylarını p.id DESC ile sıralıyordu.
    rows = (ROOT / "checks/queries.tsv").read_text(encoding="utf-8").splitlines()
    assert len(rows) == 20
    recorded = json.loads((ROOT / "evidence/ranking.json").read_text(encoding="utf-8"))["rows"]
    assert len(recorded) == len(rows)
    old = word = new = 0
    for line, reference in zip(rows, recorded):
        q, target = line.split("\t")
        results = client.get("posts", q=q, sort="relevance")
        items = results["items"]
        while len(items) < results["total"]:
            page = client.get("posts", q=q, sort="relevance", offset=len(items))[
                "items"
            ]
            assert page
            items.extend(page)
        ids = [r["id"] for r in items]
        assert (reference["query"], reference["target"]) == (q, int(target))
        lab = client.get("lab", q=q)
        assert lab["target"]["id"] == int(target)
        prior, prefix, combined, semantic = lab["methods"]
        assert prior["ids"][:3] == reference["old"], q
        assert sorted(prefix["ids"], reverse=True)[:3] == reference["old"], q
        assert combined["ids"][:5] == ids[:5], q
        assert "ids" not in semantic and "items" not in semantic
        word += int(target) in prefix["ids"][:3]
        old += int(target) in reference["old"]
        new += int(target) in ids[:3]
    scores = client.get("lab/results")["sets"][0]["scores"]
    assert [row["hits"] for row in scores] == [old, word, new, None]
    for score in scores:
        assert bool(score["best"]) == (score["hits"] == max(old, word, new))
    print(f"Hit@3 • Kasım {old}/20, kelime {word}/20, harf parçası ile {new}/20")
    assert word > old, "Kelime sırası Kasım sırasını geçemedi"
    assert new > old, "Yeni sıra Kasım sırasını geçemedi"


def deep_chain(client):
    post = client.call(
        "POST",
        "posts",
        dict(
            title="Döngü ile yanıt ağacı",
            category_id=1,
            content="Derinlik denemesi <script>örnek</script>",
            tags=["python", "agac"],
        ),
        201,
    )
    assert post["state"] == "published"
    path = "posts/" + str(post["id"])
    parent = None
    for depth in range(51):
        result = client.call(
            "POST",
            path + "/comments",
            dict(parent_id=parent, content=f"Derinlik {depth} için yanıt"),
            201,
        )
        parent = result["id"]
    detail = client.get(path)
    assert [c["depth"] for c in detail["comments"]] == list(range(51))
    return post["id"], parent


if __name__ == "__main__":
    with server() as port:
        ranking(Client(port))
        if "--browser" in sys.argv:
            from checks.browser import live_flow, run

            run(port)
    if "--browser" in sys.argv:
        with server() as port:
            live_flow(port)
