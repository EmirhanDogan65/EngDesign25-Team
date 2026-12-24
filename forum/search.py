"""Forum araması: kelime, trigram ve isteğe bağlı anlam katmanları."""

import hashlib
import gzip
import json
import math
import os
import queue
import re
import struct
import threading
import unicodedata
from collections import Counter, OrderedDict
from functools import lru_cache
from pathlib import Path

from . import gemini
from . import ApiError

WEIGHTS = (8, 4, 1)
STOP = set(
    "nasil neden ne hangi ile ve veya icin mi mu bir bu su cok daha zaman yapmali lazim var yok olur nedir".split()
)
RRF_K = 60
_cache_lock = threading.Lock()
_query_cache = OrderedDict()
_CACHE_SIZE = 256
_work_lock = threading.Lock()
_scheduled = set()
_dirty = set()
_index_queue = queue.Queue()
_workers_started = False


def fold(text):
    text = text.replace("İ", "i").replace("I", "ı").casefold().replace("ı", "i")
    return "".join(
        ch
        for ch in unicodedata.normalize("NFKD", text)
        if not unicodedata.combining(ch)
    )


def words(text):
    return re.findall(r"\w+", text)


def grams(word):
    return [word[i : i + 3] for i in range(len(word) - 2)]


def by_word(c, query):
    match = " OR ".join('"' + w.replace('"', '""') + '"*' for w in words(query))
    if not match:
        return []
    sql = "SELECT rowid FROM posts_fts WHERE posts_fts MATCH ? ORDER BY bm25(posts_fts,?,?,?), rowid DESC"
    return [r[0] for r in c.execute(sql, (match, *WEIGHTS))]


def by_part(c, query):
    parts = dict.fromkeys(g for w in words(fold(query)) if len(w) > 2 for g in grams(w))
    if not parts:
        return []
    match = " OR ".join('"' + g + '"' for g in parts)
    sql = "SELECT rowid FROM posts_tri WHERE posts_tri MATCH ? ORDER BY bm25(posts_tri,?,?,?), rowid DESC"
    try:
        return [r[0] for r in c.execute(sql, (match, *WEIGHTS))]
    except Exception:
        return []


def merge(*rankings, k=RRF_K):
    score = Counter()
    for ranking in rankings:
        for place, pid in enumerate(ranking, 1):
            score[pid] += 1 / (k + place)
    return [pid for pid, _ in sorted(score.items(), key=lambda x: (-x[1], -x[0]))]


def document_words(text):
    found = words(fold(text))
    joined = {a + b for a, b in zip(found, found[1:]) if len(a) > 2 and len(b) > 2}
    return {w for w in found if len(w) > 2} | joined


def knows(word, document):
    for other in document:
        if len(word) == 3:
            if word == other:
                return True
            continue
        n = 0
        while n < min(len(word), len(other)) and word[n] == other[n]:
            n += 1
        if n >= 4 and n >= 0.5 * min(len(word), len(other)):
            return True
        if word[0] == other[0] and len(word) > 4 and len(other) > 4:
            parts = set(grams(word))
            if len(parts & set(grams(other))) / len(parts) >= 0.67:
                return True
    return False


def close_enough(query, text, share=0.5):
    asked = [w for w in words(fold(query)) if len(w) > 2 and w not in STOP]
    doc = document_words(text)
    return (
        bool(asked)
        and sum(len(w) for w in asked if knows(w, doc)) / sum(map(len, asked)) >= share
    )


def _post_text(c, pid):
    row = c.execute(
        "SELECT p.title,p.content,coalesce(group_concat(t.name,' '),'') tags FROM posts p LEFT JOIN post_tags x ON x.post_id=p.id LEFT JOIN tags t ON t.id=x.tag_id WHERE p.id=? GROUP BY p.id",
        (pid,),
    ).fetchone()
    return (row[0], row[1], row[2]) if row else None


def similarity(query, document):
    # Calibration uses the next float above a control score. Keep summation
    # identical across Python versions, including the 3.12 change to sum().
    return math.fsum(a * b for a, b in zip(query, document, strict=True))


def _semantic_scores(c, qv):
    scores = {}
    for row in c.execute("SELECT post_id,model,content_hash,vector FROM embeddings"):
        try:
            raw = bytes(row["vector"])
            if row["model"] != gemini.EMBED_MODEL or len(raw) != 768 * 4:
                continue
            title, body, tags = _post_text(c, row["post_id"])
            digest = _content_hash(title, tags, body)
            if digest != row["content_hash"]:
                continue
            vec = struct.unpack("<768f", raw)
            if not _valid_vector(vec, 768):
                continue
            scores[row["post_id"]] = similarity(qv, vec)
        except (ValueError, TypeError, OverflowError):
            continue
    return scores


def _cached_embed(text, network=True):
    if not os.getenv("GEMINI_API_KEY", "").strip():
        return None
    digest = hashlib.sha256((gemini.EMBED_MODEL + "\n" + text).encode()).hexdigest()
    with _cache_lock:
        if digest in _query_cache:
            _query_cache.move_to_end(digest)
            return _query_cache[digest]
    value = None
    evidence = (
        Path(__file__).resolve().parent.parent
        / "evidence"
        / "semantic_controls.json.gz"
    )
    try:
        data = json.loads(gzip.decompress(evidence.read_bytes()))
        value = data.get(digest)
    except (OSError, ValueError, TypeError):
        pass
    if value is None and network:
        value = gemini.embed(text)
    if value is None:
        return None
    with _cache_lock:
        _query_cache[digest] = value
        _query_cache.move_to_end(digest)
        while len(_query_cache) > _CACHE_SIZE:
            _query_cache.popitem(last=False)
    return value


def _valid_vector(v, size):
    return (
        isinstance(v, (list, tuple))
        and len(v) == size
        and all(isinstance(x, (int, float)) and math.isfinite(x) for x in v)
    )


def _content_hash(title, tags, body):
    return hashlib.sha256(f"title: {title} | text: {tags} {body}".encode()).hexdigest()


def rank(c, q, suggest=False):
    if not isinstance(q, str) or not q.strip():
        return []
    layers = _rank_layers(c, q, include_network=True)
    ids = layers["semantic"] if layers["semantic_available"] else layers["part"]
    if suggest:
        return [
            pid
            for pid in ids
            if pid in layers["semantic_raw"] or _close_post(c, q, pid)
        ][:4]
    return ids


def _threshold():
    path = Path(__file__).resolve().parent.parent / "checks" / "semantic_threshold.json"
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        if value.get("model") == gemini.EMBED_MODEL and value.get("dimensions") == 768:
            return float(value["threshold"])
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return 0.99


def lab(c, q):
    if not isinstance(q, str) or len(q) > 160:
        raise ApiError(422, "Arama en çok 160 karakter olabilir.")
    target_id = dict(_queries()).get(q)
    target = None
    if target_id is not None:
        row = c.execute(
            "SELECT id,title FROM posts WHERE id=?", (target_id,)
        ).fetchone()
        if row:
            target = {"id": row[0], "title": row[1]}
    ranked = _rank_layers(c, q, include_network=True)
    methods = [
        ("november", "Kasım", sorted(by_word(c, q), reverse=True), "Kasım sıralaması"),
        ("word", "Kelime", ranked["word"], "BM25"),
        ("part", "+ Harf parçası", ranked["part"], "RRF k=60"),
    ]
    out = []
    for key, name, ids, note in methods:
        valid = ids
        out.append(
            {
                "key": key,
                "name": name,
                "note": note,
                "ids": valid,
                "items": [
                    {"id": pid, "title": row[0]}
                    for pid in valid
                    if (
                        row := c.execute(
                            "SELECT title FROM posts WHERE id=?", (pid,)
                        ).fetchone()
                    )
                ],
            }
        )
    if ranked["semantic_available"]:
        ids = ranked["semantic"]
        out.append(
            {
                "key": "semantic",
                "name": "+ Anlam",
                "note": "RRF k=60",
                "ids": ids,
                "items": [
                    {"id": pid, "title": row[0]}
                    for pid in ids
                    if (
                        row := c.execute(
                            "SELECT title FROM posts WHERE id=?", (pid,)
                        ).fetchone()
                    )
                ],
            }
        )
    if not ranked["semantic_available"]:
        out.append({"key": "semantic", "name": "+ Anlam", "note": "RRF k=60"})
    return {"target": target, "methods": out}


def results(c):
    samples = _queries()
    counts = [0, 0, 0]
    semantic_complete = True
    for query, target in samples:
        layers = _rank_layers(c, query, include_network=False)
        for i, ranking in enumerate(
            (layers["word"], layers["part"], layers["semantic"] or layers["part"])
        ):
            counts[i] += int(target in ranking[:3])
        semantic_complete = semantic_complete and layers["semantic_available"]
    november_hits = 0
    for q, target in samples:
        november_hits += int(target in sorted(by_word(c, q), reverse=True)[:3])
    scores = [
        {"name": "Kasım", "hits": november_hits, "best": False},
        {"name": "Kelime", "hits": counts[0], "best": False},
        {"name": "+ Harf parçası", "hits": counts[1], "best": False},
        {
            "name": "+ Anlam",
            "hits": counts[2] if semantic_complete else None,
            "best": bool(counts[2]) if semantic_complete else None,
        },
    ]
    maximum = max((s["hits"] for s in scores if s["hits"] is not None), default=None)
    for score in scores:
        score["best"] = score["hits"] == maximum if score["hits"] is not None else None
    return {
        "samples": [q for q, _ in samples],
        "prevented": c.execute("SELECT count(*) FROM helped").fetchone()[0],
        "sets": [
            {
                "name": "A",
                "note": "20 sabit sorgu",
                "total": len(samples),
                "scores": scores,
            },
            {
                "name": "B",
                "note": "bekliyor",
                "total": 0,
                "scores": [dict(s, hits=None, best=None) for s in scores],
            },
        ],
    }


def _queries():
    path = Path(__file__).resolve().parent.parent / "checks" / "queries.tsv"
    try:
        return [
            (q, int(pid))
            for q, pid in (
                line.split("\t", 1) for line in path.read_text(encoding="utf-8").splitlines()
            )
        ]
    except (OSError, ValueError):
        return []


def _close_post(c, q, pid):
    content = _post_text(c, pid)
    return bool(
        content and close_enough(q, " ".join((content[0], content[2], content[1])))
    )


def _rank_layers(c, q, include_network=False):
    word = by_word(c, q)
    part_raw = by_part(c, q)
    text = "task: search result | query: " + q
    qv = _cached_embed(text, network=include_network)
    semantic = {}
    semantic_available = _valid_vector(qv, 768)
    if semantic_available:
        threshold = _threshold()
        for pid, score in _semantic_scores(c, qv).items():
            if score >= threshold:
                semantic[pid] = score
    semantic_rank = [
        pid for pid, _ in sorted(semantic.items(), key=lambda x: (-x[1], -x[0]))
    ]
    part = [
        pid for pid in merge(word, part_raw) if pid in word or _close_post(c, q, pid)
    ]
    semantic_ids = merge(word, part_raw, semantic_rank) if semantic_available else []
    semantic_ids = [
        pid
        for pid in semantic_ids
        if pid in word or pid in semantic_rank or _close_post(c, q, pid)
    ]
    return {
        "word": word,
        "word_raw": word,
        "part": part,
        "part_raw": part_raw,
        "semantic": semantic_ids,
        "semantic_raw": semantic_rank,
        "semantic_available": semantic_available,
    }


def helped(c, uid, pid, body):
    q = body.get("q", "") if isinstance(body, dict) else ""
    if not isinstance(q, str) or not 1 <= len(q) <= 160:
        raise ApiError(422, "q 1-160 karakter olmalı.")
    if not c.execute(
        "SELECT 1 FROM posts p JOIN solutions s ON s.post_id=p.id WHERE p.id=?", (pid,)
    ).fetchone():
        raise ApiError(422, "Çözümü olan konu bulunamadı.")
    from .db import now

    c.execute(
        "INSERT OR IGNORE INTO helped(post_id,user_id,query,created_at) VALUES(?,?,?,?)",
        (pid, uid, q, now()),
    )
    return {"ok": True}


def schedule(post_id):
    global _workers_started
    with _work_lock:
        if post_id in _scheduled:
            _dirty.add(post_id)
            return
        _scheduled.add(post_id)
        if not _workers_started:
            _workers_started = True
            for _ in range(2):
                threading.Thread(target=_index_worker, daemon=True).start()
    _index_queue.put(post_id)


def _index_worker():
    from .db import connect

    while True:
        pid = _index_queue.get()
        try:
            while True:
                with _work_lock:
                    _dirty.discard(pid)
                c = connect()
                try:
                    row = c.execute(
                        "SELECT p.title,p.content,coalesce(group_concat(t.name,' '),'') tags FROM posts p LEFT JOIN post_tags x ON x.post_id=p.id LEFT JOIN tags t ON t.id=x.tag_id WHERE p.id=? GROUP BY p.id",
                        (pid,),
                    ).fetchone()
                    if not row:
                        with _work_lock:
                            _scheduled.discard(pid)
                            _dirty.discard(pid)
                        break
                    title, body, tags = row[0], row[1], row[2]
                    digest = _content_hash(title, tags, body)
                    embedding_text = f"title: {title} | text: {tags} {body}"
                    vec = _demo_vector(embedding_text) or gemini.embed(embedding_text)
                    if _valid_vector(vec, 768):
                        c.execute(
                            "INSERT INTO embeddings(post_id,model,content_hash,vector) VALUES(?,?,?,?) ON CONFLICT(post_id) DO UPDATE SET model=excluded.model,content_hash=excluded.content_hash,vector=excluded.vector",
                            (
                                pid,
                                gemini.EMBED_MODEL,
                                digest,
                                struct.pack("<768f", *vec),
                            ),
                        )
                        c.commit()
                finally:
                    c.close()
                with _work_lock:
                    if pid not in _dirty:
                        _scheduled.discard(pid)
                        break
        except Exception:
            with _work_lock:
                _scheduled.discard(pid)
                _dirty.discard(pid)
        finally:
            _index_queue.task_done()


@lru_cache(maxsize=1)
def _demo_controls():
    path = (
        Path(__file__).resolve().parent.parent
        / "evidence"
        / "semantic_controls.json.gz"
    )
    try:
        return json.loads(gzip.decompress(path.read_bytes()))
    except (OSError, ValueError, TypeError):
        return None


def _demo_vector(text):
    key = hashlib.sha256((gemini.EMBED_MODEL + "\n" + text).encode()).hexdigest()
    return (_demo_controls() or {}).get(key)


def initialize_embeddings():
    from .db import connect

    c = connect()
    try:
        rows = c.execute(
            "SELECT p.id,p.title,p.content,coalesce(group_concat(t.name,' '),'') tags FROM posts p LEFT JOIN post_tags x ON x.post_id=p.id LEFT JOIN tags t ON t.id=x.tag_id GROUP BY p.id"
        ).fetchall()
        for row in rows:
            text = f"title: {row['title']} | text: {row['tags']} {row['content']}"
            vec = _demo_vector(text)
            if not _valid_vector(vec, 768):
                continue
            digest = _content_hash(row["title"], row["tags"], row["content"])
            c.execute(
                "INSERT INTO embeddings(post_id,model,content_hash,vector) VALUES(?,?,?,?) ON CONFLICT(post_id) DO UPDATE SET model=excluded.model,content_hash=excluded.content_hash,vector=excluded.vector",
                (row["id"], gemini.EMBED_MODEL, digest, struct.pack("<768f", *vec)),
            )
        c.commit()
        current = {
            r["id"]: _content_hash(r["title"], r["tags"], r["content"]) for r in rows
        }
        stale = [
            r[0]
            for r in c.execute(
                "SELECT p.id,coalesce(e.model,''),coalesce(e.content_hash,'') FROM posts p LEFT JOIN embeddings e ON e.post_id=p.id"
            )
            if r[1] != gemini.EMBED_MODEL or r[2] != current.get(r[0])
        ]
    finally:
        c.close()
    for pid in stale:
        schedule(pid)
