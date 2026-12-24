"""Tur 3 deneyleri. Canlı kipler yalnızca açıkça seçilince çalışır."""

import gzip
import hashlib
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main as app_main
from forum import db, gemini, moderation, search

VECTORS = ROOT / "evidence" / "v2" / "query_vectors.json.gz"
MODERATION = ROOT / "evidence" / "v2" / "moderation.json"
SEARCH = ROOT / "evidence" / "v2" / "search.json"
SIZE = 768


def digest(text):
    return hashlib.sha256((gemini.EMBED_MODEL + "\n" + text).encode()).hexdigest()


def read_vectors():
    try:
        return json.loads(gzip.decompress(VECTORS.read_bytes()))
    except (OSError, ValueError, TypeError):
        return {}


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_vectors(data):
    VECTORS.parent.mkdir(parents=True, exist_ok=True)
    VECTORS.write_bytes(
        gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0)
    )


def queries():
    return [
        line.split("\t", 1)[0]
        for line in (ROOT / "checks" / "queries.tsv").read_text(encoding="utf-8").splitlines()
    ]


def fetch_search():
    app_main.load_env()
    if not os.getenv("GEMINI_API_KEY", "").strip():
        print("Arama vektörleri alınmadı: süreçte API anahtarı yok.")
        return
    data = read_vectors()
    for query in queries():
        text = "task: search result | query: " + query
        key = digest(text)
        if valid(data.get(key)):
            continue
        for attempt in range(3):
            if attempt:
                time.sleep(attempt)
            try:
                value = gemini.embed(text)
            except Exception:  # noqa: BLE001 - keep API error details out of logs.
                value = None
            if valid(value):
                data[key] = value
                write_vectors(data)
                break
        else:
            print("Bir sorgu vektörü alınamadı; ayrıntılar gizlendi.")
    write_vectors(data)
    print(f"Sorgu vektörleri kaydedildi: {sum(valid(v) for v in data.values())}")


def valid(value):
    return (
        isinstance(value, list)
        and len(value) == SIZE
        and all(isinstance(x, (int, float)) and math.isfinite(x) for x in value)
    )


def read_cases():
    lines = (ROOT / "checks" / "moderation_cases.tsv").read_text(encoding="utf-8").splitlines()
    return [
        dict(zip(("id", "expected", "text"), line.split("\t", 2))) for line in lines[1:]
    ]


def moderate():
    app_main.load_env()
    if not os.getenv("GEMINI_API_KEY", "").strip():
        print("Moderasyon denemesi atlandı: süreçte API anahtarı yok.")
        return
    active_model = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    try:
        prior = json.loads(MODERATION.read_text(encoding="utf-8"))
        if prior.get("model") != active_model:
            print("Moderasyon atlandı: kayıtlı dosya başka modele ait.")
            return
        rows = prior.get("rows", [])
    except (OSError, ValueError, TypeError):
        rows = []
    done = {
        row.get("id")
        for row in rows
        if all(k in row for k in ("text", "expected", "decision", "method", "ms"))
    }
    cases = read_cases()
    by_id = {case["id"]: case for case in cases}
    for row in rows:
        if row.get("id") in done and (
            row.get("text") != by_id.get(row["id"], {}).get("text")
            or row.get("expected") != by_id.get(row["id"], {}).get("expected")
        ):
            raise ValueError("Kayıtlı moderasyon örneği kaynak dosyayla uyuşmuyor.")
    output = [row for row in rows if row.get("id") in done]
    for index, case in enumerate(cases):
        if case["id"] in done:
            continue
        started = time.monotonic()
        try:
            decision, _reason, method, elapsed = moderation.assess(case["text"])
        except Exception:  # noqa: BLE001 - persist only a sanitized failure row.
            decision, method = "error", "error"
            elapsed = int((time.monotonic() - started) * 1000)
        output.append({**case, "decision": decision, "method": method, "ms": elapsed})
        write_json(MODERATION, {"model": active_model, "rows": output})
        if index < len(cases) - 1:
            time.sleep(1)
    report = {
        "model": active_model,
        "rows": output,
    }
    write_json(MODERATION, report)
    print(f"Moderasyon: {len(output)}/{len(cases)} satır kaydedildi.")


def offline_search():
    vectors = read_vectors()
    with tempfile.TemporaryDirectory() as tmp:
        db.DB_PATH = Path(tmp) / "forum.db"
        db.init_db()
        search.initialize_embeddings()
        conn = db.connect()
        try:
            rows = []
            hits = [0, 0, 0, 0]
            for query, target in (
                line.split("\t", 1)
                for line in (ROOT / "checks" / "queries.tsv").read_text(encoding="utf-8").splitlines()
            ):
                text = "task: search result | query: " + query
                qv = vectors.get(digest(text))
                with patch.object(
                    search, "_cached_embed", return_value=qv if valid(qv) else None
                ):
                    lab = search.lab(conn, query)
                    old, word, part = lab["methods"][:3]
                    semantic = lab["methods"][3]
                    top3 = [
                        old["ids"][:3],
                        word["ids"][:3],
                        part["ids"][:3],
                        semantic.get("ids", [])[:3] if "ids" in semantic else None,
                    ]
                for i, ids in enumerate(top3):
                    if ids is not None:
                        hits[i] += int(int(target) in ids)
                rows.append({"query": query, "target": int(target), "top3": top3})
            report = {
                "methods": ["Kasım", "Kelime", "+ Harf parçası", "+ Anlam"],
                "hits": hits
                if all(r["top3"][3] is not None for r in rows)
                else hits[:3] + [None],
                "rows": rows,
            }
        finally:
            conn.close()
    write_json(SEARCH, report)
    print(f"Arama: {report['hits']} isabet / 20 sorgu; search.json kaydedildi.")


def main():
    args = set(sys.argv[1:])
    if args == {"--fetch-search"}:
        fetch_search()
    elif args == {"--moderate"}:
        moderate()
    elif not args:
        offline_search()
    else:
        raise SystemExit("Kullanım: experiment.py [--fetch-search|--moderate]")


if __name__ == "__main__":
    main()
