"""Aramanın referansı: kelime + harf parçası, sıra birleştirme ve öneri kuralı.

Yalnızca standart kitaplık ve SQLite FTS5 kullanır. Ön denemede ölçülen davranış budur.
Projeye taşırken forum/search.py içine al, veritabanı bağlantısını db.py'den geçir.
"""
import re
import unicodedata
from collections import Counter

WEIGHTS = (8, 4, 1)  # başlık, etiket, metin
STOP = set(
    "nasil neden ne hangi ile ve veya icin mi mu bir bu su cok daha "
    "zaman yapmali lazim var yok olur nedir".split()
)


def fold(text):
    """Büyük/küçük harf, Türkçe işaret ve ı/i farkını kaldırır."""
    text = text.replace("İ", "i").replace("I", "ı").casefold().replace("ı", "i")
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def words(text):
    return re.findall(r"\w+", text)


def grams(word):
    return [word[i : i + 3] for i in range(len(word) - 2)]


def create_tables(db):
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS posts_fts USING fts5(title,tags,content)")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS posts_tri USING fts5(title,tags,content,tokenize='trigram')")


def by_word(db, query):
    """Kelime başı eşleşmesi, en uygun üstte."""
    match = " OR ".join(f'"{w}"*' for w in words(query))
    if not match:
        return []
    sql = "SELECT rowid FROM posts_fts WHERE posts_fts MATCH ? ORDER BY bm25(posts_fts,?,?,?), rowid DESC"
    return [row[0] for row in db.execute(sql, (match, *WEIGHTS))]


def by_part(db, query):
    """Üç harflik parçalar. posts_tri içindeki metin fold() ile yazılmış olmalı."""
    parts = dict.fromkeys(g for w in words(fold(query)) if len(w) > 2 for g in grams(w))
    match = " OR ".join(f'"{g}"' for g in parts)
    if not match:
        return []
    sql = "SELECT rowid FROM posts_tri WHERE posts_tri MATCH ? ORDER BY bm25(posts_tri,?,?,?), rowid DESC"
    return [row[0] for row in db.execute(sql, (match, *WEIGHTS))]


def merge(*rankings, k=60):
    """Sıra birleştirme (RRF): her listede üstte olan toplamda da üste çıkar."""
    score = Counter()
    for ranking in rankings:
        for place, post_id in enumerate(ranking, 1):
            score[post_id] += 1 / (k + place)
    return [post_id for post_id, _ in sorted(score.items(), key=lambda item: (-item[1], -item[0]))]


def document_words(text):
    """Komşu kelimeler birleşik de sayılır: "veri tabanı" = "veritabanı"."""
    found = words(fold(text))
    joined = {a + b for a, b in zip(found, found[1:]) if len(a) > 2 and len(b) > 2}
    return {w for w in found if len(w) > 2} | joined


def knows(word, document):
    """Türkçe ekler sonda: baş kısmı tutuyorsa aynı kelime say. Yazım hatasında parçalara bak."""
    for other in document:
        if len(word) == 3:
            if word == other:
                return True
            continue
        start = 0
        while start < min(len(word), len(other)) and word[start] == other[start]:
            start += 1
        if start >= 4 and start >= 0.5 * min(len(word), len(other)):
            return True
        if word[0] == other[0] and len(word) > 4 and len(other) > 4:
            mine = set(grams(word))
            if len(mine & set(grams(other))) / len(mine) >= 0.67:
                return True
    return False


def close_enough(query, text, share=0.5):
    """Sorudaki harflerin en az yarısı tanıdık kelimelerdeyse öneri gösterilir."""
    asked = [w for w in words(fold(query)) if len(w) > 2 and w not in STOP]
    document = document_words(text)
    known = sum(len(w) for w in asked if knows(w, document))
    return bool(asked) and known / sum(map(len, asked)) >= share
