"""Ayrı, tekrarlanabilir 120 soruluk forum demosu."""

import json
import os
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_FILE = ROOT / "forum.genis.db"
DATA_FILE = ROOT / "demo_ek.json"
MARKER = "genis_demo_v1"
CAMPUS_DATA = ROOT / "demo_kampus.json"
CAMPUS_MARKER = "genis_demo_v2"


def _ago(minutes):
    return (
        (datetime.now(timezone.utc) - timedelta(minutes=minutes))
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


def _ensure_extras(db, data_file=None, marker=MARKER):
    if data_file is None:
        data_file = DATA_FILE
    # Transaction includes the version marker: failures leave no partial seed.
    db.execute(
        "CREATE TABLE IF NOT EXISTS demo_seed_marker "
        "(name TEXT PRIMARY KEY, version INTEGER NOT NULL)"
    )
    db.execute("BEGIN")
    try:
        row = db.execute(
            "SELECT version FROM demo_seed_marker WHERE name=?", (marker,)
        ).fetchone()
        if row:
            db.commit()
            return
        authors = {}

        def user(name):
            if name not in authors:
                slug = (
                    unicodedata.normalize("NFKD", name)
                    .encode("ascii", "ignore")
                    .decode("ascii")
                    .lower()
                )
                base = re.sub(r"[^a-z0-9_-]+", "-", slug).strip("-_")[:18]
                base = "genis-" + (base or "ogrenci")
                username = base
                suffix = 0
                while db.execute(
                    "SELECT 1 FROM users WHERE username=?", (username,)
                ).fetchone():
                    suffix += 1
                    tail = "-" + str(suffix)
                    username = base[: 24 - len(tail)] + tail
                authors[name] = db.execute(
                    "INSERT INTO users(username,name,role,created_at) VALUES(?,?,?,?)",
                    (username, name, "member", _ago(400)),
                ).lastrowid
            return authors[name]

        def replies(post_id, nodes):
            stack = [(node, None, 0) for node in reversed(nodes)]
            while stack:
                node, parent, depth = stack.pop()
                cid = db.execute(
                    "INSERT INTO comments(post_id,author_id,content,parent_id,depth,created_at) "
                    "VALUES(?,?,?,?,?,?)",
                    (
                        post_id,
                        user(node["author"]),
                        node["content"],
                        parent,
                        depth,
                        _ago(node.get("minutes_ago", 0)),
                    ),
                ).lastrowid
                if node.get("solution"):
                    db.execute("INSERT INTO solutions VALUES(?,?)", (post_id, cid))
                for n in range(node.get("likes", 0)):
                    voter = user(
                        "Forum öğrencisi "
                        + str(post_id)
                        + "-"
                        + str(cid)
                        + "-"
                        + str(n)
                    )
                    db.execute("INSERT INTO comment_likes VALUES(?,?)", (cid, voter))
                stack.extend(
                    (child, cid, depth + 1)
                    for child in reversed(node.get("replies", []))
                )

        for number, item in enumerate(
            json.loads(data_file.read_text(encoding="utf-8")), 1
        ):
            pid = db.execute(
                "INSERT INTO posts(author_id,category_id,title,content,created_at) "
                "VALUES(?,?,?,?,?)",
                (
                    user(item["author_name"]),
                    item["category_id"],
                    item["title"],
                    item["content"],
                    _ago(item.get("minutes_ago", number)),
                ),
            ).lastrowid
            for tag in item["tags"]:
                db.execute("INSERT OR IGNORE INTO tags(name) VALUES(?)", (tag,))
                tid = db.execute("SELECT id FROM tags WHERE name=?", (tag,)).fetchone()[
                    0
                ]
                db.execute("INSERT INTO post_tags VALUES(?,?)", (pid, tid))
            replies(pid, item.get("replies", []))
            for value, count in (
                (1, item.get("likes", 0)),
                (-1, item.get("dislikes", 0)),
            ):
                for n in range(count):
                    voter = user(
                        "Oy veren " + str(pid) + "-" + str(value) + "-" + str(n)
                    )
                    db.execute("INSERT INTO votes VALUES(?,?,?)", (pid, voter, value))
        db.execute("INSERT INTO demo_seed_marker VALUES(?,1)", (marker,))
        db.commit()
    except BaseException:
        db.rollback()
        raise


def main(db_file=DB_FILE):
    # The normal demo and temporary browser runs use distinct database files.
    os.environ["FORUM_DB"] = str(db_file)
    import main as app

    app.load_env()  # PORT and other standard settings retain main.py behavior.
    from forum import db

    db.init_db()  # Creates the unchanged original 24-question fixture first.
    connection = db.connect()
    try:
        _ensure_extras(connection)
        _ensure_extras(connection, CAMPUS_DATA, CAMPUS_MARKER)
    finally:
        connection.close()
    app.main()  # Reuses the normal embedding setup and HTTP server.


if __name__ == "__main__":
    main()
