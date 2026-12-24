"""Sadece kurgusal demo ve ilgisiz kontrollerle anlam eşiğini seçer.

python3 checks/calibrate.py --fetch  eksik vektörleri Gemini'den ister.
python3 checks/calibrate.py          kaydedilmiş vektörlerle çevrimdışı doğrular.
"""

import gzip
import hashlib
import json
import math
import struct
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from forum import db, gemini, search
from main import load_env

STORE = ROOT / "evidence" / "semantic_controls.json.gz"
REPORT = ROOT / "checks" / "semantic_threshold.json"
MODEL = gemini.EMBED_MODEL
SIZE = 768


def vector_for(text, cache, fetch):
    key = hashlib.sha256((MODEL + "\n" + text).encode()).hexdigest()
    if key not in cache and fetch:
        for attempt in range(3):
            if attempt:
                time.sleep(attempt)
            v = gemini.embed(text)
            if v and len(v) == SIZE and all(math.isfinite(x) for x in v):
                cache[key] = v
                break
    if key not in cache:
        raise RuntimeError("Eksik vektör, eşik değiştirilmedi.")
    return cache[key]


def calculate(c, cache, fetch):
    controls = (ROOT / "checks" / "alakasiz_sorgular.txt").read_text(encoding="utf-8").splitlines()
    assert len(set(controls)) == 15
    documents = {}
    for i in range(1, 25):
        title, body, tags = search._post_text(c, i)
        text = f"title: {title} | text: {tags} {body}"
        # Üretimde soru vektörü 32 bit olarak SQLite'a yazılır.
        v = vector_for(text, cache, fetch)
        documents[i] = (
            f"{title} {tags} {body}",
            struct.unpack("<768f", struct.pack("<768f", *v)),
        )
    samples = []
    for q in controls:
        qv = vector_for("task: search result | query: " + q, cache, fetch)
        matched = set(search.by_word(c, q)) | set(search.by_part(c, q))
        lexical = any(search.close_enough(q, documents[i][0]) for i in matched)
        peak = max(sum(a * b for a, b in zip(qv, v)) for _, v in documents.values())
        samples.append(dict(query=q, lexical=lexical, max_similarity=peak))
    # >= eşiği için izin verilen sayıdan sonraki en büyük benzerliği dışla.
    budget = 1 - sum(r["lexical"] for r in samples)
    if budget < 0:
        raise ValueError("Harf parçası tek başına birden fazla yanlış öneri verdi.")
    peaks = sorted(
        (r["max_similarity"] for r in samples if not r["lexical"]), reverse=True
    )
    threshold = math.nextafter(peaks[budget], math.inf)
    false = sum(r["lexical"] or r["max_similarity"] >= threshold for r in samples)
    return dict(
        model=MODEL,
        dimensions=SIZE,
        threshold=threshold,
        documents=24,
        rule="En çok bir hatalı öneri bırakan en düşük eşik, karşılaştırma >=.",
        false_suggestions=false,
        controls=samples,
    )


def main():
    fetch = "--fetch" in sys.argv
    if fetch:
        load_env()
    cache = json.loads(gzip.decompress(STORE.read_bytes())) if STORE.exists() else {}
    with tempfile.TemporaryDirectory() as tmp:
        db.DB_PATH = Path(tmp) / "forum.db"
        db.init_db()
        try:
            with closing(db.connect()) as c:
                report = calculate(c, cache, fetch)
        finally:
            if fetch and cache:
                STORE.parent.mkdir(exist_ok=True)
                STORE.write_bytes(
                    gzip.compress(json.dumps(cache, sort_keys=True).encode(), mtime=0)
                )
                print(len(cache), "vektör")
    if fetch:
        REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    elif report != json.loads(REPORT.read_text(encoding="utf-8")):
        raise ValueError("Çevrimdışı doğrulama kayıtla eşleşmiyor.")
    print(
        f"Eşik {report['threshold']:.8f} • yanlış öneri {report['false_suggestions']}/15"
    )


if __name__ == "__main__":
    main()
