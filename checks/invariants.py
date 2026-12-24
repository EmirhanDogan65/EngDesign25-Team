"""Independent SQL probes on a new, private database. No application writes."""

import hashlib
import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def probe(c):
    sql = c.execute

    def found(word):
        return {
            row[0]
            for row in sql(
                "SELECT rowid FROM posts_fts WHERE posts_fts MATCH ?", (word,)
            )
        }

    def reject(statement):
        sql("SAVEPOINT bad")
        try:
            sql(statement)
        except db.sqlite3.IntegrityError:
            pass
        else:
            raise AssertionError(statement)
        finally:
            sql("ROLLBACK TO bad")
            sql("RELEASE bad")

    assert sql("PRAGMA foreign_keys").fetchone()[0] == 1
    reject("INSERT INTO votes VALUES(1,1,0)")
    reject("INSERT INTO solutions VALUES(3,1)")
    reject("UPDATE solutions SET comment_id=3 WHERE post_id=1")
    reject(
        "INSERT INTO comments(post_id,author_id,content,parent_id,depth,created_at) VALUES(1,1,'x',3,1,'now')"
    )
    reject(
        "INSERT INTO comments(post_id,author_id,content,parent_id,depth,created_at) VALUES(1,1,'x',1,2,'now')"
    )
    reject("UPDATE comments SET parent_id=id WHERE id=1")
    print(
        "OK • FK on, invalid vote, cross-topic solution / parent, wrong depth and self-parent rejected"
    )
    sql("BEGIN")
    sql("UPDATE posts SET title='deneybaslik',content='deneygovde' WHERE id=2")
    assert found("deneybaslik") == found("deneygovde") == {2} and not found("mutex")
    original = found("sqlite")
    sql("UPDATE tags SET name='deneyetiket' WHERE name='sqlite'")
    linked = {
        row[0]
        for row in sql(
            "SELECT post_id FROM post_tags JOIN tags ON tags.id=tag_id WHERE name='deneyetiket'"
        )
    }
    assert found("deneyetiket") == linked
    assert found("fts5") == {1}, "Shared tag rename leaked another post’s tags"
    sql(
        "UPDATE post_tags SET post_id=2 WHERE post_id=1 AND tag_id=(SELECT id FROM tags WHERE name='deneyetiket')"
    )
    assert found("deneyetiket") == linked - {1} | {2}
    sql("DELETE FROM post_tags WHERE post_id=2")
    assert found("deneyetiket") == linked - {1}
    sql("DELETE FROM posts WHERE id=2")
    assert not found("deneygovde")
    c.rollback()
    assert (
        not found("deneyetiket")
        and found("sqlite") == original
        and found("mutex") == {2}
    )
    print(
        "OK • title, body, shared tag rename, link move & removal, post deletion and rollback"
    )
    try:
        with c:
            pid = sql(
                "INSERT INTO posts(author_id,category_id,title,content,created_at) VALUES(1,1,'rollbackprobe','x','now')"
            ).lastrowid
            sql("INSERT INTO post_tags VALUES(?,1)", (pid,))
            sql("INSERT INTO post_tags VALUES(?,1)", (pid,))
    except db.sqlite3.IntegrityError:
        pass
    assert (
        not found("rollbackprobe")
        and not sql("SELECT * FROM posts WHERE id=?", (pid,)).fetchall()
    )
    assert not sql("SELECT * FROM post_tags WHERE post_id=?", (pid,)).fetchall()
    print("OK • forced duplicate tag link rolled back post, link and FTS record")

    def tri(term):
        return {
            r[0]
            for r in sql("SELECT rowid FROM posts_tri WHERE posts_tri MATCH ?", (term,))
        }

    sql("UPDATE posts SET title='Çığlık parçası' WHERE id=1")
    assert tri("ciglik") == {1}
    sql("UPDATE tags SET name='çığlıketiketi' WHERE name='sqlite'")
    assert tri("cigliketiketi") == linked
    sql("DELETE FROM posts WHERE id=1")
    assert 1 not in tri("ciglik")
    c.rollback()
    assert not tri("ciglik")
    print("OK • trigram normalization, shared tags and rollback")


def check_demo(c):
    assert not c.execute("PRAGMA foreign_key_check").fetchall()
    assert c.execute("SELECT count(*) FROM posts").fetchone()[0] == 24
    assert not c.execute(
        "SELECT x.id FROM comments x JOIN posts p ON p.id=x.post_id WHERE x.created_at<p.created_at"
    ).fetchall()
    actors = c.execute(
        "SELECT id,salt,password_hash FROM users WHERE password_hash IS NOT NULL"
    ).fetchall()
    assert len(actors) == len({row["salt"] for row in actors}) == 3
    assert len({row["password_hash"] for row in actors}) == 3
    assert all(len(row["salt"]) == 16 for row in actors)
    uid = actors[0]["id"]
    token = accounts.session(c, uid)
    assert accounts.identify(c, token) == uid
    assert (
        c.execute("SELECT token_hash FROM sessions").fetchone()[0]
        == hashlib.sha256(token.encode()).hexdigest()
    )
    c.execute("UPDATE sessions SET expires_at='2000-01-01T00:00:00Z'")
    assert accounts.identify(c, token) is None
    c.rollback()
    print("OK • demo order, salts, session digest and expiry")

    def fake_service(text):
        assert not c.in_transaction, "Denetim öncesinde yazma işlemi başladı"
        return dict(decision=None, reason=None, cause="timeout", attempts=1, ms=0)

    with patch.object(gemini, "decide_ex", side_effect=fake_service):
        result = topics.create_comment(
            c, uid, 1, {"content": "Sen aptalsın " + "x" * 60}
        )
        assert result["state"] == "blocked"
        record = c.execute(
            "SELECT decision,method,length(excerpt) FROM moderation_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        assert tuple(record) == ("block", "local", 40)
        assert (
            c.execute(
                "SELECT state FROM moderation_items WHERE id=?", (result["item_id"],)
            ).fetchone()[0]
            == "blocked"
        )
        c.rollback()
    print("OK • moderation outside write transaction, local decision and bounded log")


with tempfile.TemporaryDirectory() as tmp:
    path = Path(tmp) / "forum.db"
    backup = Path(tmp) / "forum.v1.db"
    os.environ["FORUM_DB"] = str(path)
    from forum import accounts, db, gemini, topics

    with closing(db.connect()) as old:
        old.executescript(
            "CREATE TABLE users(id INTEGER PRIMARY KEY, name TEXT NOT NULL); INSERT INTO users VALUES (1,'v1');"
        )
    before = path.read_bytes()
    db.init_db()
    assert backup.read_bytes() == before
    db.init_db()
    assert backup.read_bytes() == before
    print("OK • V1 backup preserved on restart")
    with closing(db.connect()) as cx:
        check_demo(cx)
        probe(cx)
