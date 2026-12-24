"""120 konuluk geniş demoda dört arama yöntemi: Hit@1, Hit@3, MRR (küme C).

    python3 checks/wide_search.py            # anahtar varsa eksik vektörleri alır
    python3 checks/wide_search.py --offline  # kayıtlı vektörlerle, ağ yok

Küme C: checks/data/search_cases_c_120.tsv, 22 sorgu (18 hedefli, 4 kapsam dışı). Sorgular
korpusu da yazan yardımcı tarafından, korpusu bilerek yazıldı: kör DEĞİL. Çalıştırmadan önce
commit edildi (bkz. git log). Yöntemler ve metrikler checks/additional_search.py ile aynıdır.
"""

import argparse
import json
import os
import struct
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import genis_demo  # noqa: E402
import main as app_main  # noqa: E402
from checks import additional_search as AS  # noqa: E402
from checks.moderation_eval import git  # noqa: E402
from forum import db, gemini, search  # noqa: E402

CASES = ROOT / "checks" / "data" / "search_cases_c_120.tsv"
VECTORS = ROOT / "checks" / "results" / "search_vectors_c.json.gz"


def load_cases():
    items = []
    for line in CASES.read_text(encoding="utf-8").splitlines()[1:]:
        qid, query, *rest = line.split("\t")
        targets = [int(x) for x in (rest[0] if rest else "").split(",") if x.strip()]
        items.append({"id": qid, "query": query, "relevant": targets})
    return items


def topic_texts(conn):
    rows = conn.execute(
        "SELECT p.id,p.title,p.content,coalesce(group_concat(t.name,' '),'') tags FROM posts p "
        "LEFT JOIN post_tags x ON x.post_id=p.id LEFT JOIN tags t ON t.id=x.tag_id GROUP BY p.id"
    ).fetchall()
    return {r["id"]: (r["title"], r["tags"], r["content"]) for r in rows}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args(argv)
    app_main.load_env()
    live = bool(os.getenv("GEMINI_API_KEY", "").strip()) and not args.offline
    items = load_cases()

    with tempfile.TemporaryDirectory() as tmp:
        db.DB_PATH = Path(tmp) / "forum.db"
        db.init_db()
        conn = db.connect()
        try:
            genis_demo._ensure_extras(conn)
            genis_demo._ensure_extras(conn, genis_demo.CAMPUS_DATA, genis_demo.CAMPUS_MARKER)
            texts = topic_texts(conn)
            wanted = {
                pid: f"title: {t} | text: {g} {c}" for pid, (t, g, c) in texts.items()
            }
            vectors = AS.read_vectors(VECTORS)
            missing = [v for v in wanted.values() if not AS.valid(vectors.get(AS.digest(v)))]
            qmissing = [i["query"] for i in items if not AS.valid(vectors.get(AS.digest(AS.PREFIX + i["query"])))]
            if live and (missing or qmissing):
                for text in missing + [AS.PREFIX + q for q in qmissing]:
                    for attempt in range(3):
                        v = gemini.embed(text)
                        if AS.valid(v):
                            vectors[AS.digest(text)] = v
                            break
                AS.write_vectors(VECTORS, vectors)
            have = sum(AS.valid(vectors.get(AS.digest(v))) for v in wanted.values())
            qhave = sum(AS.valid(vectors.get(AS.digest(AS.PREFIX + i["query"]))) for i in items)
            semantic_ok = have == len(wanted) and qhave == len(items)
            for pid, (t, g, c) in texts.items():
                v = vectors.get(AS.digest(wanted[pid]))
                if AS.valid(v):
                    conn.execute(
                        "INSERT INTO embeddings(post_id,model,content_hash,vector) VALUES(?,?,?,?) "
                        "ON CONFLICT(post_id) DO UPDATE SET model=excluded.model,content_hash=excluded.content_hash,vector=excluded.vector",
                        (pid, gemini.EMBED_MODEL, search._content_hash(t, g, c), struct.pack("<768f", *v)),
                    )
            conn.commit()
            rows = AS.run_set(conn, items, vectors if semantic_ok else None)
            n_topics = conn.execute("SELECT count(*) FROM posts").fetchone()[0]
        finally:
            conn.close()

    summary = {
        "methods": {m: AS.score(rows, m) for m in AS.METHODS},
        "suggestion_box": AS.suggestion_score(rows),
    }
    result = {
        "schema": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "code_commit": git("rev-parse", "HEAD"),
        "corpus": {"topics": n_topics, "source": "genis_demo.py (24 + demo_ek 16 + demo_kampus 80)"},
        "set": {"file": "checks/data/search_cases_c_120.tsv", "n": len(items), "answerable": sum(1 for r in items if r["relevant"]), "blind": False},
        "embedding": {"model": gemini.EMBED_MODEL, "threshold": search._threshold(), "topic_vectors": have, "query_vectors": qhave},
        "semantic_status": ("LIVE" if live else "REPLAY") if semantic_ok else "SKIPPED",
        "summary": summary,
        "rows": rows,
    }
    out = ROOT / "checks" / "results" / f"search_wide_{date.today().isoformat()}.json"
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("Konu:", n_topics, "| anlam:", result["semantic_status"])
    AS.show(f"KÜME C ({len(items)} sorgu, {result['set']['answerable']} hedefli, 120 konu)", summary["methods"])
    print("Öneri kutusu:", summary["suggestion_box"])
    print("Yazıldı:", out.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
