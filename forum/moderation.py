"""Moderation decisions, reports, appeals, and moderator queue."""

import time
import json

from . import ApiError, db, gemini, live
from .local_filter import assess_local


def assess_ex(text):
    """Real system path: Gemini first, local filter when Gemini gives no usable answer.

    cause is None when Gemini answered, otherwise the reason it did not."""
    started = time.monotonic()
    out = gemini.decide_ex(text)
    if out["decision"]:
        decision, reason, method, cause = out["decision"], out["reason"], "gemini", None
    else:
        decision, reason = assess_local(text)[:2]
        method, cause = "local", out["cause"]
    ms = int((time.monotonic() - started) * 1000)
    return {
        "decision": decision,
        "reason": reason,
        "method": method,
        "ms": ms,
        "cause": cause,
    }


def assess(text):
    out = assess_ex(text)
    return out["decision"], out["reason"], out["method"], out["ms"]


def _item(c, item_id):
    row = c.execute("SELECT * FROM moderation_items WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise ApiError(404, "Kayıt bulunamadı.")
    return row


def desk(c, uid):
    user = c.execute("SELECT role FROM users WHERE id=?", (uid,)).fetchone()
    if not user or user[0] != "moderator":
        raise ApiError(403, "Moderatör yetkisi gerekli.")
    counts = {
        "published": c.execute(
            "SELECT count(*) FROM moderation_log WHERE decision='publish'"
        ).fetchone()[0],
        "pending": c.execute(
            "SELECT count(*) FROM moderation_items WHERE state='open'"
        ).fetchone()[0],
        "blocked": c.execute(
            "SELECT count(*) FROM moderation_log WHERE decision='block'"
        ).fetchone()[0],
    }
    items = []
    for r in c.execute(
        "SELECT m.*,u.name author_name FROM moderation_items m LEFT JOIN users u ON u.id=m.author_id WHERE m.state='open' ORDER BY m.created_at,m.id"
    ):
        data = json.loads(r["payload"] or "{}")
        body = data.get("data", {})
        items.append(
            {
                "id": r["id"],
                "source": r["source"],
                "post_id": r["post_id"],
                "author_name": r["author_name"] or "Silinmiş kullanıcı",
                "content": body.get("title", "")
                + ("\n" if body.get("title") else "")
                + body.get("content", "")
                + (
                    "\nEtiketler: " + ", ".join(body.get("tags", []))
                    if body.get("tags")
                    else ""
                ),
                "reason": r["reason"],
                "created_at": r["created_at"],
                "is_mine": r["author_id"] == uid,
            }
        )
    logs = [
        {
            "text": r["excerpt"],
            "decision": {
                "publish": "published",
                "block": "blocked",
                "review": "pending",
                "remove": "removed",
            }.get(r["decision"], r["decision"]),
            "method": r["method"],
            "ms": r["ms"],
            "cause": r["cause"],
            "at": r["created_at"],
        }
        for r in c.execute("SELECT * FROM moderation_log ORDER BY id DESC LIMIT 100")
    ]
    return {"counts": counts, "items": items, "log": logs}


def decide(c, uid, item_id, body):
    _moderator(c, uid)
    action = body.get("decision")
    if action not in ("publish", "remove"):
        raise ApiError(422, "Karar publish veya remove olmalı.")
    row = _item(c, item_id)
    if row["author_id"] == uid:
        raise ApiError(403, "Kendi içeriğine karar veremezsin.")
    if row["state"] != "open":
        raise ApiError(422, "Bu kayıt artık açık değil.")
    changed = c.execute(
        "UPDATE moderation_items SET state='closed',decided_by=?,decided_at=? WHERE id=? AND state='open'",
        (uid, db.now(), item_id),
    )
    if changed.rowcount != 1:
        raise ApiError(409, "Bu kayıt için karar zaten verildi.")
    data = json.loads(row["payload"] or "{}")
    kind, payload = data.get("kind"), data.get("data", {})
    post_id = row["post_id"]
    if action == "publish" and row["source"] != "report":
        if kind in ("post", "post_edit"):
            if kind == "post":
                cur = c.execute(
                    "INSERT INTO posts(author_id,category_id,title,content,created_at) VALUES(?,?,?,?,?)",
                    (
                        row["author_id"],
                        payload["category_id"],
                        payload["title"],
                        payload["content"],
                        db.now(),
                    ),
                )
                post_id = cur.lastrowid
                author = c.execute(
                    "SELECT name FROM users WHERE id=?", (row["author_id"],)
                ).fetchone()
                live.emit(
                    {
                        "type": "activity",
                        "item": {
                            "name": author["name"],
                            "text": "sordu:",
                            "title": payload["title"],
                            "post_id": post_id,
                            "at": db.now(),
                        },
                    }
                )
            else:
                c.execute(
                    "UPDATE posts SET title=?,content=?,category_id=?,edited_at=? WHERE id=?",
                    (
                        payload["title"],
                        payload["content"],
                        payload["category_id"],
                        db.now(),
                        post_id,
                    ),
                )
            from .topics import _save_tags

            _save_tags(c, post_id, payload.get("tags", []))
        elif kind == "comment":
            from .topics import publish_comment

            publish_comment(
                c,
                post_id,
                row["author_id"],
                payload["content"],
                payload.get("parent_id"),
            )
        elif kind == "comment_edit":
            comment = c.execute(
                "SELECT deleted_at FROM comments WHERE id=? AND post_id=?",
                (row["comment_id"], post_id),
            ).fetchone()
            if not comment or comment["deleted_at"]:
                raise ApiError(422, "Silinmiş yanıtın düzenlemesi yayımlanamaz.")
            c.execute(
                "UPDATE comments SET content=?,edited_at=? WHERE id=?",
                (payload["content"], db.now(), row["comment_id"]),
            )
            live.emit({"type": "post.changed", "post_id": post_id})
    c.execute("UPDATE moderation_items SET payload=NULL WHERE id=?", (item_id,))
    c.execute(
        "INSERT INTO moderation_log(decision,method,ms,excerpt,created_at) VALUES(?, 'moderator',0,?,?)",
        (action, (row["reason"] or "")[:40], db.now()),
    )
    if row["author_id"]:
        live.notify(
            c,
            row["author_id"],
            uid,
            "moderation",
            "Yazınız yayımlandı."
            if action == "publish"
            else "Yazınız moderatör tarafından kaldırıldı.",
            post_id if action == "publish" else None,
        )
    if post_id and action == "publish" and kind in ("post", "post_edit"):
        live.reindex(post_id)
        live.emit({"type": "post.changed", "post_id": post_id})
    live.emit(
        {
            "type": "desk.count",
            "count": c.execute(
                "SELECT count(*) FROM moderation_items WHERE state='open'"
            ).fetchone()[0],
        }
    )
    if action == "remove" and row["source"] == "report":
        if row["comment_id"]:
            from .topics import delete_comment

            delete_comment(c, row["author_id"], row["comment_id"])
        elif post_id:
            c.execute("DELETE FROM posts WHERE id=?", (post_id,))
    return {"ok": True}


def _moderator(c, uid):
    if (
        not uid
        or not c.execute(
            "SELECT 1 FROM users WHERE id=? AND role='moderator'", (uid,)
        ).fetchone()
    ):
        raise ApiError(403, "Moderatör yetkisi gerekli.")


def report(c, uid, body):
    kind, ident, reason = body.get("kind"), body.get("id"), body.get("reason")
    if (
        kind not in ("post", "comment")
        or isinstance(ident, bool)
        or not isinstance(ident, int)
        or not isinstance(reason, str)
        or not 3 <= len(reason.strip()) <= 500
    ):
        raise ApiError(422, "Bildirim bilgileri geçersiz.")
    target = c.execute(
        "SELECT id,author_id,id post_id FROM posts WHERE id=?"
        if kind == "post"
        else "SELECT id,author_id,post_id FROM comments WHERE id=?",
        (ident,),
    ).fetchone()
    if not target:
        raise ApiError(404, "İçerik bulunamadı.")
    pid = ident if kind == "post" else target["post_id"]
    if c.execute(
        "SELECT 1 FROM moderation_items WHERE source='report' AND state='open' AND post_id=? AND comment_id IS ?",
        (pid, None if kind == "post" else ident),
    ).fetchone():
        raise ApiError(409, "Bu içerik için açık bildirimin var.")
    content = (
        c.execute("SELECT title,content FROM posts WHERE id=?", (ident,)).fetchone()
        if kind == "post"
        else c.execute("SELECT content FROM comments WHERE id=?", (ident,)).fetchone()
    )
    payload = json.dumps({"kind": "reported", "data": dict(content)})
    inserted = c.execute(
        "INSERT OR IGNORE INTO moderation_items(source,author_id,post_id,comment_id,payload,reason,state,created_at) VALUES('report',?,?,?,?,?,'open',?)",
        (
            target["author_id"],
            pid,
            None if kind == "post" else ident,
            payload,
            reason.strip(),
            db.now(),
        ),
    )
    if inserted.rowcount != 1:
        raise ApiError(409, "Bu içerik için zaten açık bildirim var.")
    live.emit(
        {
            "type": "desk.count",
            "count": c.execute(
                "SELECT count(*) FROM moderation_items WHERE state='open'"
            ).fetchone()[0],
        }
    )
    return {"ok": True}


def appeal(c, uid, item_id):
    row = _item(c, item_id)
    if row["author_id"] != uid or row["source"] not in ("model", "appeal"):
        raise ApiError(403, "Bu yazı için itiraz edemezsin.")
    if row["source"] == "appeal":
        raise ApiError(409, "Bu yazı için itiraz zaten gönderildi.")
    if row["state"] != "blocked":
        raise ApiError(403, "Bu yazı için itiraz edemezsin.")
    changed = c.execute(
        "UPDATE moderation_items SET source='appeal',state='open',decided_by=NULL,decided_at=NULL WHERE id=? AND state='blocked' AND source='model'",
        (item_id,),
    )
    if changed.rowcount != 1:
        raise ApiError(409, "Bu yazı için itiraz zaten gönderildi.")
    live.emit(
        {
            "type": "desk.count",
            "count": c.execute(
                "SELECT count(*) FROM moderation_items WHERE state='open'"
            ).fetchone()[0],
        }
    )
    return {"ok": True}
