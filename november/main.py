import json
import os
import re
import sqlite3
import urllib.error
import urllib.request
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

# ==========================================
# 1. AYARLAR VE GEMINI API ANAHTARI
# ==========================================
# Google AI Studio'dan (aistudio.google.com) ücretsiz alacağın API anahtarını buraya yapıştır:
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "BURAYA_API_KEY_GELECEK")
DB_FILE = "forum.db"


# ==========================================
# 2. VERİTABANI VE FULL-TEXT SEARCH (FTS5) KURULUMU
# ==========================================
def get_db():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            description TEXT
        );

        CREATE TABLE IF NOT EXISTS tags (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );

        CREATE TABLE IF NOT EXISTS posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            author_name TEXT NOT NULL,
            category_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            content TEXT NOT NULL,
            likes_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (category_id) REFERENCES categories (id)
        );

        CREATE TABLE IF NOT EXISTS post_tags (
            post_id INTEGER NOT NULL,
            tag_id INTEGER NOT NULL,
            PRIMARY KEY (post_id, tag_id)
        );

        CREATE TABLE IF NOT EXISTS comments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            author_name TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS post_likes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            post_id INTEGER NOT NULL,
            username TEXT NOT NULL,
            UNIQUE (post_id, username)
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS posts_fts USING fts5(
            post_id UNINDEXED,
            title,
            content,
            tags
        );
    """)

    # Örnek veriler (Seed Data) yoksa ekle
    cur.execute("SELECT COUNT(*) FROM categories")
    if cur.fetchone()[0] == 0:
        categories = [
            ("Yazılım & Mimari", "Algoritmalar, sistem tasarımı ve kodlama tartışmaları"),
            ("Yapay Zekâ & LLM", "Büyük dil modelleri, makine öğrenmesi ve veri bilimi"),
            ("Kampüs & Mühendislik", "Ders projeleri, stajlar ve kariyer tavsiyeleri"),
        ]
        cur.executemany("INSERT INTO categories (name, description) VALUES (?, ?)", categories)

        now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
        cur.execute(
            """INSERT INTO posts (author_name, category_id, title, content, likes_count, created_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                "Sistem_Admin",
                1,
                "Engineering Design Projesi: Topluluk Platformu Nasıl Çalışır?",
                "Bu platformda tam metin arama (Full-Text Search - FTS5), etiketleme ve LLM tabanlı otomatik küfür/hakaret filtreleme sistemi aktif olarak çalışmaktadır.",
                5,
                now_str,
            ),
        )
        post_id = cur.lastrowid

        sample_tags = ["python", "fts5", "llm"]
        for t_name in sample_tags:
            cur.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (t_name,))
            cur.execute("SELECT id FROM tags WHERE name = ?", (t_name,))
            tag_id = cur.fetchone()[0]
            cur.execute("INSERT INTO post_tags (post_id, tag_id) VALUES (?, ?)", (post_id, tag_id))

        cur.execute(
            "INSERT INTO posts_fts (post_id, title, content, tags) VALUES (?, ?, ?, ?)",
            (
                post_id,
                "Engineering Design Projesi: Topluluk Platformu Nasıl Çalışır?",
                "Bu platformda tam metin arama (Full-Text Search - FTS5), etiketleme ve LLM tabanlı otomatik küfür/hakaret filtreleme sistemi aktif olarak çalışmaktadır.",
                "python fts5 llm",
            ),
        )

    conn.commit()
    conn.close()


# ==========================================
# 3. LLM İÇERİK MODERASYON SERVİSİ (GEMINI REST API)
# ==========================================
def moderate_content_with_llm(content_text: str) -> dict:
    # 1. Gemini API Anahtarı girilmişse doğrudan Google Gemini API'ye sor
    if GEMINI_API_KEY and GEMINI_API_KEY != "BURAYA_API_KEY_GELECEK":
        url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        system_prompt = (
            "Sen bir topluluk forumu içerik moderatörüsün. Verilen Türkçe metni küfür, "
            "hakaret, aşağılama, nefret söylemi, zorbalık ve saldırganlık açısından incele. "
            'Yalnızca geçerli bir JSON objesi döndür: {"is_appropriate": true/false, "reason": "Uygunsuzsa Türkçe uyarı mesajı"}'
        )
        payload = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"parts": [{"text": f"İncelenecek metin: {content_text}"}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
        }
        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=10) as response:
                res_data = json.loads(response.read().decode("utf-8"))
                raw_text = res_data["candidates"][0]["content"]["parts"][0]["text"]
                result = json.loads(raw_text)
                return {
                    "is_appropriate": bool(result.get("is_appropriate", True)),
                    "reason": result.get("reason", "Topluluk kurallarına aykırı içerik tespit edildi."),
                }
        except Exception as e:
            print(f"LLM API Uyarısı (Yedek filtreye geçiliyor): {e}")

    # 2. API Anahtarı henüz girilmemişse çalışan Yedek (Fallback) Moderasyon Filtresi
    bad_words = ["aptal", "salak", "gerizekalı", "ahmak", "küfür", "saçmalık", "berbat", "rezil"]
    lowered = content_text.lower()
    for word in bad_words:
        if word in lowered:
            return {
                "is_appropriate": False,
                "reason": f"LLM Moderasyon Uyarısı: İçeriğinizde uygunsuz/saldırgan ifade ('{word}') tespit edildiği için yayınlanmadı.",
            }
    return {"is_appropriate": True, "reason": "İçerik temiz."}


# ==========================================
# 4. WEB SUNUCUSU VE API UÇ NOKTALARI
# ==========================================
class ForumHandler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        body = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", 0))
        if length == 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        # Ana Sayfa (index.html)
        if path == "/":
            try:
                with open("index.html", "rb") as f:
                    content = f.read()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(content)))
                self.end_headers()
                self.wfile.write(content)
            except FileNotFoundError:
                self._send_json({"detail": "index.html bulunamadı."}, 404)
            return

        # Kategorileri Listele
        if path == "/api/categories":
            conn = get_db()
            rows = conn.execute("SELECT id, name, description FROM categories").fetchall()
            conn.close()
            self._send_json([dict(r) for r in rows])
            return

        # Başlıkları Listele & Full-Text Search (FTS5)
        if path == "/api/posts":
            q = params.get("q", [""])[0].strip()
            category_id = params.get("category_id", [None])[0]
            tag = params.get("tag", [""])[0].strip().lower()

            conn = get_db()
            sql = """
                SELECT p.*, c.name AS category_name
                FROM posts p
                LEFT JOIN categories c ON p.category_id = c.id
                WHERE 1=1
            """
            sql_params = []

            # 1. Tam Metin Arama (FTS5)
            if q:
                clean_q = re.sub(r"[^\w\s]", "", q)
                if clean_q:
                    fts_query = " OR ".join([f'"{w}"*' for w in clean_q.split()])
                    fts_rows = conn.execute(
                        "SELECT post_id FROM posts_fts WHERE posts_fts MATCH ? ORDER BY rank",
                        (fts_query,),
                    ).fetchall()
                    matched_ids = [r["post_id"] for r in fts_rows]
                    if not matched_ids:
                        conn.close()
                        self._send_json([])
                        return
                    placeholders = ",".join(["?"] * len(matched_ids))
                    sql += f" AND p.id IN ({placeholders})"
                    sql_params.extend(matched_ids)

            # 2. Kategori Filtresi
            if category_id:
                sql += " AND p.category_id = ?"
                sql_params.append(int(category_id))

            # 3. Etiket Filtresi
            if tag:
                sql += """
                    AND p.id IN (
                        SELECT pt.post_id FROM post_tags pt
                        JOIN tags t ON pt.tag_id = t.id
                        WHERE t.name = ?
                    )
                """
                sql_params.append(tag)

            sql += " ORDER BY p.id DESC"
            post_rows = conn.execute(sql, sql_params).fetchall()

            result = []
            for p in post_rows:
                tag_rows = conn.execute(
                    """SELECT t.name FROM tags t
                       JOIN post_tags pt ON pt.tag_id = t.id
                       WHERE pt.post_id = ?""",
                    (p["id"],),
                ).fetchall()

                comment_rows = conn.execute(
                    "SELECT id, author_name, content, created_at FROM comments WHERE post_id = ? ORDER BY id ASC",
                    (p["id"],),
                ).fetchall()

                result.append(
                    {
                        "id": p["id"],
                        "author_name": p["author_name"],
                        "category_id": p["category_id"],
                        "category_name": p["category_name"] or "",
                        "title": p["title"],
                        "content": p["content"],
                        "likes_count": p["likes_count"],
                        "created_at": p["created_at"],
                        "tags": [t["name"] for t in tag_rows],
                        "comments": [dict(c) for c in comment_rows],
                    }
                )

            conn.close()
            self._send_json(result)
            return

        self._send_json({"detail": "Sayfa bulunamadı."}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        payload = self._read_json()

        # Yeni Başlık Oluştur
        if path == "/api/posts":
            title = payload.get("title", "").strip()
            content = payload.get("content", "").strip()
            author_name = payload.get("author_name", "").strip() or "Anonim"
            category_id = int(payload.get("category_id", 1))
            raw_tags = payload.get("tags", [])

            moderation = moderate_content_with_llm(f"{title}\n{content}")
            if not moderation["is_appropriate"]:
                self._send_json({"detail": moderation["reason"]}, 400)
                return

            conn = get_db()
            cur = conn.cursor()
            now_str = datetime.now().strftime("%d.%m.%Y %H:%M")

            cur.execute(
                """INSERT INTO posts (author_name, category_id, title, content, likes_count, created_at)
                   VALUES (?, ?, ?, ?, 0, ?)""",
                (author_name, category_id, title, content, now_str),
            )
            post_id = cur.lastrowid

            clean_tags = []
            for rt in raw_tags:
                t_name = rt.strip().lower().replace("#", "")
                if not t_name:
                    continue
                clean_tags.append(t_name)
                cur.execute("INSERT OR IGNORE INTO tags (name) VALUES (?)", (t_name,))
                cur.execute("SELECT id FROM tags WHERE name = ?", (t_name,))
                tag_id = cur.fetchone()[0]
                cur.execute("INSERT OR IGNORE INTO post_tags (post_id, tag_id) VALUES (?, ?)", (post_id, tag_id))

            cur.execute(
                "INSERT INTO posts_fts (post_id, title, content, tags) VALUES (?, ?, ?, ?)",
                (post_id, title, content, " ".join(clean_tags)),
            )
            conn.commit()
            conn.close()
            self._send_json({"message": "Başlık oluşturuldu.", "post_id": post_id}, 201)
            return

        # Yorum Ekle (/api/posts/{id}/comments)
        comment_match = re.match(r"^/api/posts/(\d+)/comments$", path)
        if comment_match:
            post_id = int(comment_match.group(1))
            author_name = payload.get("author_name", "").strip() or "Anonim"
            content = payload.get("content", "").strip()

            moderation = moderate_content_with_llm(content)
            if not moderation["is_appropriate"]:
                self._send_json({"detail": moderation["reason"]}, 400)
                return

            conn = get_db()
            now_str = datetime.now().strftime("%d.%m.%Y %H:%M")
            conn.execute(
                "INSERT INTO comments (post_id, author_name, content, created_at) VALUES (?, ?, ?, ?)",
                (post_id, author_name, content, now_str),
            )
            conn.commit()
            conn.close()
            self._send_json({"message": "Yorum eklendi."}, 201)
            return

        # Beğeni Ekle / Çıkar (/api/posts/{id}/like)
        like_match = re.match(r"^/api/posts/(\d+)/like$", path)
        if like_match:
            post_id = int(like_match.group(1))
            username = payload.get("username", "").strip() or "Misafir"

            conn = get_db()
            cur = conn.cursor()
            existing = cur.execute(
                "SELECT id FROM post_likes WHERE post_id = ? AND username = ?",
                (post_id, username),
            ).fetchone()

            if existing:
                cur.execute("DELETE FROM post_likes WHERE id = ?", (existing["id"],))
                cur.execute("UPDATE posts SET likes_count = MAX(0, likes_count - 1) WHERE id = ?", (post_id,))
                action = "unliked"
            else:
                cur.execute("INSERT INTO post_likes (post_id, username) VALUES (?, ?)", (post_id, username))
                cur.execute("UPDATE posts SET likes_count = likes_count + 1 WHERE id = ?", (post_id,))
                action = "liked"

            conn.commit()
            likes_count = cur.execute("SELECT likes_count FROM posts WHERE id = ?", (post_id,)).fetchone()[0]
            conn.close()
            self._send_json({"action": action, "likes_count": likes_count}, 200)
            return

        self._send_json({"detail": "Geçersiz istek."}, 404)


if __name__ == "__main__":
    init_db()
    server = HTTPServer(("127.0.0.1", 8000), ForumHandler)
    print("====================================================")
    print("Sunucu baslatildi! Tarayicida su adresi acin:")
    print("http://127.0.0.1:8000")
    print("Durdurmak icin: CTRL + C")
    print("====================================================")
    server.serve_forever()