"""Dört arama yöntemini iki sorgu kümesinde karşılaştırır: Hit@1, Hit@3, MRR.

    python3 checks/additional_search.py            # anahtar varsa eksik vektörleri alır
    python3 checks/additional_search.py --offline  # ağ yok; kayıtlı vektörlerle tekrar

Yöntemler (laboratuvardakiyle aynı kod yolu, forum.search):
  Kasım           ilk sürümün sırası: kelime önekleriyle eşleşenler, konu kimliği azalan
  Kelime          FTS5 BM25, ağırlıklar 8/4/1
  + Harf parçası  BM25 ve trigram listeleri RRF (k=60) ile birleşir
  + Anlam         + gemini-embedding-2 sıralaması, aynı RRF; eşik kalibre edilmiş
Kümeler:
  A  checks/queries.tsv, 20 sorgu, hedefler konulara bakılarak seçildi (kör değil)
  B  checks/data/search_queries_b.tsv, 80 sorgu, yalnız kategori adlarına bakılarak yazıldı;
     ilgili konular checks/data/search_judgments_b.json içinde, sonuçlardan önce donduruldu.
     Konusu olmayan sorgular Hit@k dışında tutulur; onlar için "boş sonuç oranı" bildirilir.
Anlam sütunu: sorgu vektörleri önbellekte tam ise REPLAY, anahtarla alındıysa LIVE, aksi halde SKIPPED.
"""

import argparse
import gzip
import hashlib
import json
import math
import os
import sys
import tempfile
import time
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import main as app_main  # noqa: E402
from checks.moderation_eval import git, wilson  # noqa: E402
from forum import db, gemini, search  # noqa: E402

DATA = ROOT / "checks" / "data"
RESULTS = ROOT / "checks" / "results"
VECTORS_A = ROOT / "evidence" / "v2" / "query_vectors.json.gz"
VECTORS_B = RESULTS / "search_vectors_b.json.gz"
METHODS = ("november", "word", "part", "semantic")
NAMES = {
    "november": "Kasım",
    "word": "Kelime",
    "part": "+ Harf parçası",
    "semantic": "+ Anlam",
}
PREFIX = "task: search result | query: "


def digest(text):
    return hashlib.sha256((gemini.EMBED_MODEL + "\n" + text).encode()).hexdigest()


def valid(v):
    return (
        isinstance(v, list)
        and len(v) == 768
        and all(isinstance(x, (int, float)) and math.isfinite(x) for x in v)
    )


def read_vectors(path):
    try:
        return json.loads(gzip.decompress(path.read_bytes()))
    except (OSError, ValueError, TypeError):
        return {}


def write_vectors(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(data, sort_keys=True).encode(), mtime=0))


def fetch_missing(queries, path):
    """Eksik sorgu vektörlerini alır. Dönüş: (vektörler, alınamayan sorgu sayısı)."""
    data = read_vectors(path)
    failed = 0
    for q in queries:
        key = digest(PREFIX + q)
        if valid(data.get(key)):
            continue
        for attempt in range(3):
            if attempt:
                time.sleep(attempt)
            value = gemini.embed(PREFIX + q)
            if valid(value):
                data[key] = value
                break
        else:
            failed += 1
    write_vectors(path, data)
    return data, failed


def load_sets():
    a = []
    for line in (ROOT / "checks" / "queries.tsv").read_text(encoding="utf-8").splitlines():
        q, target = line.split("\t", 1)
        a.append({"id": f"A{len(a) + 1:02d}", "query": q, "relevant": [int(target)]})
    judged = json.loads((DATA / "search_judgments_b.json").read_text(encoding="utf-8"))
    b = []
    for line in (DATA / "search_queries_b.tsv").read_text(encoding="utf-8").splitlines()[1:]:
        qid, category, style, q = line.split("\t")
        b.append(
            {
                "id": qid,
                "category": category,
                "style": style,
                "query": q,
                "relevant": judged["relevant"][qid],
            }
        )
    return a, b, judged


def rank_one(conn, query, vector):
    """Her yöntemin tam sıralaması. vector None ise anlam yöntemi None döner."""
    with patch.object(search, "_cached_embed", return_value=vector):
        layers = search._rank_layers(conn, query)
        suggested = search.rank(conn, query, suggest=True)
    return {
        "suggest": suggested,
        "november": sorted(search.by_word(conn, query), reverse=True),
        "word": layers["word"],
        "part": layers["part"],
        "semantic": layers["semantic"] if layers["semantic_available"] else None,
    }


def first_rank(ids, relevant):
    for place, pid in enumerate(ids, 1):
        if pid in relevant:
            return place
    return None


def run_set(conn, items, vectors):
    rows = []
    for item in items:
        vector = vectors.get(digest(PREFIX + item["query"])) if vectors is not None else None
        ranked = rank_one(conn, item["query"], vector if valid(vector) else None)
        row = dict(item)
        row["suggest"] = ranked.pop("suggest")
        row["top5"] = {m: (ids[:5] if ids is not None else None) for m, ids in ranked.items()}
        row["n_results"] = {m: (len(ids) if ids is not None else None) for m, ids in ranked.items()}
        row["rank"] = {
            m: (first_rank(ids, item["relevant"]) if ids is not None and item["relevant"] else None)
            for m, ids in ranked.items()
        }
        rows.append(row)
    return rows


def score(rows, method, skip=()):
    answerable = [r for r in rows if r["relevant"] and r["id"] not in skip]
    if any(r["top5"][method] is None for r in answerable):
        return "SKIPPED"
    n = len(answerable)
    ranks = [r["rank"][method] for r in answerable]
    h1 = sum(1 for k in ranks if k == 1)
    h3 = sum(1 for k in ranks if k is not None and k <= 3)
    unanswerable = [r for r in rows if not r["relevant"]]
    out = {
        "n": n,
        "hit1": h1,
        "hit1_rate": round(h1 / n, 3) if n else None,
        "hit1_ci95": wilson(h1, n),
        "hit3": h3,
        "hit3_rate": round(h3 / n, 3) if n else None,
        "hit3_ci95": wilson(h3, n),
        "mrr": round(sum(1 / k for k in ranks if k) / n, 3) if n else None,
        "not_found": sum(1 for k in ranks if k is None),
    }
    if unanswerable and all(r["top5"][method] is not None for r in unanswerable):
        shown = sum(1 for r in unanswerable if r["n_results"][method])
        out["no_answer_queries"] = len(unanswerable)
        out["no_answer_nonempty"] = shown
        out["no_answer_nonempty_rate"] = round(shown / len(unanswerable), 3)
        out["no_answer_nonempty_ci95"] = wilson(shown, len(unanswerable))
    return out


def suggestion_score(rows, skip=()):
    """Ürünün öneri kutusu: sıkı kabul kuralı, en fazla 4 sonuç (forum.search.rank suggest=True)."""
    answerable = [r for r in rows if r["relevant"] and r["id"] not in skip]
    empty = [r for r in rows if not r["relevant"]]
    found = sum(1 for r in answerable if set(r["suggest"]) & set(r["relevant"]))
    shown = sum(1 for r in empty if r["suggest"])
    return {
        "answerable": len(answerable),
        "target_suggested": found,
        "target_suggested_ci95": wilson(found, len(answerable)),
        "no_answer_queries": len(empty),
        "no_answer_with_suggestion": shown,
        "no_answer_with_suggestion_ci95": wilson(shown, len(empty)) if empty else None,
    }


def vector_status(items, vectors, live):
    have = sum(valid((vectors or {}).get(digest(PREFIX + i["query"]))) for i in items)
    if have != len(items):
        return "SKIPPED"
    return "LIVE" if live else "REPLAY"


def show(title, summary):
    print(f"\n{title}")
    print(f"  {'yöntem':<16}{'n':>4}{'Hit@1':>8}{'Hit@3':>8}{'MRR':>8}{'boş değil':>12}")
    for m in METHODS:
        s = summary[m]
        if s == "SKIPPED":
            print(f"  {NAMES[m]:<16}  SKIPPED")
            continue
        extra = f"{s['no_answer_nonempty']}/{s['no_answer_queries']}" if "no_answer_queries" in s else "-"
        print(f"  {NAMES[m]:<16}{s['n']:>4}{s['hit1']:>8}{s['hit3']:>8}{s['mrr']:>8}{extra:>12}")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--offline", action="store_true", help="ağ kullanma")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)

    app_main.load_env()
    key = bool(os.getenv("GEMINI_API_KEY", "").strip()) and not args.offline
    set_a, set_b, judged = load_sets()
    vec_a = read_vectors(VECTORS_A)
    live = False
    if key:
        vec_b, failed = fetch_missing([i["query"] for i in set_b], VECTORS_B)
        live = True
        if failed:
            print(f"Uyarı: {failed} B sorgusunun vektörü alınamadı.")
    else:
        vec_b = read_vectors(VECTORS_B)
        print("API anahtarı yok veya --offline: anlam sütunu yalnız önbellek tamsa hesaplanır.")
    status = {"A": vector_status(set_a, vec_a, False), "B": vector_status(set_b, vec_b, live)}

    with tempfile.TemporaryDirectory() as tmp:
        db.DB_PATH = Path(tmp) / "forum.db"
        db.init_db()
        search.initialize_embeddings()
        conn = db.connect()
        try:
            rows_a = run_set(conn, set_a, vec_a)
            rows_b = run_set(conn, set_b, vec_b)
        finally:
            conn.close()

    borderline = set(judged["borderline_included"])
    summary = {
        "suggestion_box": {"A": suggestion_score(rows_a), "B": suggestion_score(rows_b)},
        "A": {m: score(rows_a, m) for m in METHODS},
        "B": {m: score(rows_b, m) for m in METHODS},
        "B_without_borderline": {m: score(rows_b, m, skip=borderline) for m in METHODS},
    }
    now = datetime.now(timezone.utc)
    result = {
        "schema": 1,
        "generated_at": now.isoformat(timespec="seconds"),
        "code_commit": git("rev-parse", "HEAD"),
        "code_dirty": bool(git("status", "--porcelain", "--", "forum")),
        "embedding": {"model": gemini.EMBED_MODEL, "dimensions": 768, "threshold": search._threshold()},
        "semantic_status": status,
        "sets": {
            "A": {"file": "checks/queries.tsv", "n": len(set_a), "blind": False},
            "B": {
                "file": "checks/data/search_queries_b.tsv",
                "judgments": "checks/data/search_judgments_b.json",
                "n": len(set_b),
                "answerable": sum(1 for r in set_b if r["relevant"]),
                "blind": True,
            },
        },
        "methods": NAMES,
        "summary": summary,
        "rows": {"A": rows_a, "B": rows_b},
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    out = args.out or RESULTS / f"search_{date.today().isoformat()}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Anlam durumu:", status)
    show("KÜME A (20 sorgu, hedefler konulara bakılarak seçildi)", summary["A"])
    show(f"KÜME B (80 sorgu, {result['sets']['B']['answerable']} tanesinin konusu var)", summary["B"])
    print("\nYazıldı:", out.relative_to(ROOT) if out.is_relative_to(ROOT) else out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
