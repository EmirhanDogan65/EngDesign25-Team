import json
import os
import sqlite3
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("FORUM_DB", ROOT / "forum.db"))


def now():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


def connect():
    from .search import fold as normalize

    c = sqlite3.connect(DB_PATH, timeout=10)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.create_function("fold", 1, normalize, deterministic=True)
    return c


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        probe = sqlite3.connect(DB_PATH)
        try:
            cols = {r[1] for r in probe.execute("PRAGMA table_info(users)")}
        except sqlite3.DatabaseError:
            cols = set()
        finally:
            probe.close()
        if cols and "username" not in cols:
            backup = DB_PATH.with_name("forum.v1.db")
            n = 1
            while backup.exists():
                backup = DB_PATH.with_name(f"forum.v1.{n}.db")
                n += 1
            DB_PATH.rename(backup)
    c = connect()
    try:
        c.executescript((Path(__file__).with_name("schema.sql")).read_text(encoding="utf-8"))
        if "cause" not in {r[1] for r in c.execute("PRAGMA table_info(moderation_log)")}:
            c.execute("ALTER TABLE moderation_log ADD COLUMN cause TEXT")
        c.execute(
            "INSERT OR IGNORE INTO categories(id,name) VALUES(1,'Yazılım'),(2,'Veri tabanı'),(3,'Yapay zekâ'),(4,'Donanım'),(5,'Kampüs')"
        )
        from .accounts import ensure_demos

        ensure_demos(c)
        seed_demo(c)
        c.commit()
    finally:
        c.close()


def seed_demo(c):
    if c.execute("SELECT count(*) FROM posts").fetchone()[0]:
        return
    path = ROOT / "demo.json"
    if not path.exists():
        return

    authors = {}
    demo = json.loads(path.read_text(encoding="utf-8"))
    fixture_path = ROOT / "demo_threads.json"
    fixture = (
        json.loads(fixture_path.read_text(encoding="utf-8"))
        if fixture_path.exists()
        else {}
    )
    topic_ages = fixture.get("topics", {})
    comment_ages = fixture.get("created_minutes_ago", {})
    from datetime import timedelta

    def ago(minutes):
        return (
            (datetime.now(timezone.utc) - timedelta(minutes=int(minutes or 0)))
            .isoformat(timespec="microseconds")
            .replace("+00:00", "Z")
        )

    for item_no, item in enumerate(demo, 1):
        author_name = item["author_name"]
        if author_name not in authors:
            slug = (
                unicodedata.normalize("NFKD", author_name)
                .encode("ascii", "ignore")
                .decode()
                .lower()
            )
            base = re.sub(r"[^a-z0-9]+", "-", slug).strip("-")[:19] or "demo-author"
            suffix = 0
            username = base
            while c.execute(
                "SELECT 1 FROM users WHERE username=?", (username,)
            ).fetchone():
                suffix += 1
                username = f"{base}_{suffix}"
            authors[author_name] = c.execute(
                "INSERT INTO users(username,name,role,created_at) VALUES(?,?,?,?)",
                (username, author_name, "member", now()),
            ).lastrowid
        author = authors[author_name]
        age = topic_ages.get(str(item_no), {}).get(
            "minutes_ago", comment_ages.get(str(item_no), 10000 + item_no)
        )
        pid = c.execute(
            "INSERT INTO posts(author_id,category_id,title,content,created_at) VALUES(?,?,?,?,?)",
            (author, item["category_id"], item["title"], item["content"], ago(age)),
        ).lastrowid
        for tag in item.get("tags", []):
            c.execute("INSERT OR IGNORE INTO tags(name) VALUES(?)", (tag,))
            tid = c.execute("SELECT id FROM tags WHERE name=?", (tag,)).fetchone()[0]
            c.execute("INSERT OR IGNORE INTO post_tags VALUES(?,?)", (pid, tid))
        tree = topic_ages.get(str(item_no))
        if tree:
            _seed_replies(c, pid, tree.get("replies", []), ago)
        else:
            _seed_flat_replies(
                c, pid, author_name, item, comment_ages.get(str(item_no)), age, ago
            )
        for val, count in ((1, item.get("likes", 0)), (-1, item.get("dislikes", 0))):
            for n in range(int(count or 0)):
                voter = c.execute(
                    "INSERT INTO users(username,name,role,created_at) VALUES(?,?,?,?)",
                    (f"vote_{pid}_{val}_{n}", "Demo üyesi", "member", now()),
                ).lastrowid
                c.execute("INSERT INTO votes VALUES(?,?,?)", (pid, voter, val))


def _demo_user(c, username, name):
    row = c.execute("SELECT id FROM users WHERE username=?", (username,)).fetchone()
    if row:
        return row["id"]
    return c.execute(
        "INSERT INTO users(username,name,role,created_at) VALUES(?,?,?,?)",
        (username, name, "member", now()),
    ).lastrowid


def _seed_flat_replies(c, post_id, author_name, item, age, post_age, ago):
    guest_name = "Konuk " + author_name
    guest_slug = (
        "konuk-"
        + re.sub(
            r"[^a-z0-9]+",
            "-",
            unicodedata.normalize("NFKD", author_name)
            .encode("ascii", "ignore")
            .decode()
            .lower(),
        ).strip("-")[:18]
    )
    author = _demo_user(c, guest_slug, guest_name)
    for index, content in enumerate(item.get("comments", [])):
        reply_age = max(0, (age if age is not None else post_age) - 1 - index)
        cid = c.execute(
            "INSERT INTO comments(post_id,author_id,content,parent_id,depth,created_at) VALUES(?,?,?,?,0,?)",
            (post_id, author, content, None, ago(reply_age)),
        ).lastrowid
        if item.get("solution_index") == index:
            c.execute("INSERT OR IGNORE INTO solutions VALUES(?,?)", (post_id, cid))


def _seed_replies(c, post_id, replies, ago):
    stack = [(node, None, 0) for node in reversed(replies)]
    while stack:
        node, parent, depth = stack.pop()
        name = str(node.get("author", "Demo"))
        slug = (
            re.sub(
                r"[^a-z0-9]+",
                "-",
                unicodedata.normalize("NFKD", name)
                .encode("ascii", "ignore")
                .decode()
                .lower(),
            ).strip("-")[:24]
            or "demo-author"
        )
        author = _demo_user(c, slug, name)
        cid = c.execute(
            "INSERT INTO comments(post_id,author_id,content,parent_id,depth,created_at) VALUES(?,?,?,?,?,?)",
            (
                post_id,
                author,
                node.get("content", ""),
                parent,
                depth,
                ago(node.get("minutes_ago", 10000)),
            ),
        ).lastrowid
        if node.get("solution"):
            c.execute("INSERT OR REPLACE INTO solutions VALUES(?,?)", (post_id, cid))
        for index in range(int(node.get("likes", 0))):
            voter = _demo_user(c, f"like_{cid}_{index}", "Demo üyesi")
            c.execute("INSERT INTO comment_likes VALUES(?,?)", (cid, voter))
        stack.extend(
            (child, cid, depth + 1) for child in reversed(node.get("replies", []))
        )
