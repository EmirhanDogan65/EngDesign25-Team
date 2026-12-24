"""Topic and reply operations. Connections and transactions belong to server.py."""

import json
from . import ApiError, db
from . import moderation, search
from . import live


def _need(uid):
    if not uid:
        raise ApiError(401, "Giriş yapmalısın.")


def _post(c, post_id):
    row = c.execute("SELECT * FROM posts WHERE id=?", (post_id,)).fetchone()
    if not row:
        raise ApiError(404, "Konu bulunamadı.")
    return row


def _tags(c, post_id):
    return [
        r[0]
        for r in c.execute(
            "SELECT t.name FROM tags t JOIN post_tags pt ON pt.tag_id=t.id WHERE pt.post_id=? ORDER BY t.name",
            (post_id,),
        )
    ]


MAX_DEPTH = 50  # deepest reply level; level 0 is a top-level reply


def publish_comment(c, post_id, author_id, content, parent_id=None):
    """Insert a vetted reply and emit the same activity/notifications for every path."""
    count = c.execute(
        "SELECT count(*) FROM comments WHERE post_id=?", (post_id,)
    ).fetchone()[0]
    if count >= 200:
        raise ApiError(422, "Bu konuda yanıt sınırına ulaşıldı.")
    depth = 0
    if parent_id is not None:
        parent = c.execute(
            "SELECT depth FROM comments WHERE id=? AND post_id=?", (parent_id, post_id)
        ).fetchone()
        if not parent:
            raise ApiError(422, "Üst yanıt bulunamadı.")
        depth = parent[0] + 1
        if depth > MAX_DEPTH:
            raise ApiError(422, f"Yanıt ağacı en fazla {MAX_DEPTH} düzey iner.")
    cur = c.execute(
        "INSERT INTO comments(post_id,author_id,content,parent_id,depth,created_at) VALUES(?,?,?,?,?,?)",
        (post_id, author_id, content, parent_id, depth, db.now()),
    )
    author = c.execute(
        "SELECT name,username FROM users WHERE id=?", (author_id,)
    ).fetchone()
    title = c.execute("SELECT title FROM posts WHERE id=?", (post_id,)).fetchone()[0]
    live.emit(
        {
            "type": "reply.created",
            "post_id": post_id,
            "comment_id": cur.lastrowid,
            "name": author["name"],
            "username": author["username"],
        }
    )
    live.emit(
        {
            "type": "activity",
            "item": {
                "name": author["name"],
                "text": "yeni bir yanıt yazdı",
                "title": title,
                "post_id": post_id,
                "at": db.now(),
            },
        }
    )
    recipients = {
        r[0] for r in c.execute("SELECT author_id FROM posts WHERE id=?", (post_id,))
    }
    if parent_id is not None:
        recipients.update(
            r[0]
            for r in c.execute(
                "SELECT author_id FROM comments WHERE id=?", (parent_id,)
            )
        )
    for recipient in recipients - {author_id}:
        live.notify(
            c,
            recipient,
            author_id,
            "reply",
            "Konunuza yeni bir yanıt geldi.",
            post_id,
            cur.lastrowid,
        )
    return cur.lastrowid


def _post_json(c, row, uid=None):
    pid = row["id"]
    counts = c.execute(
        "SELECT sum(value=1),sum(value=-1) FROM votes WHERE post_id=?", (pid,)
    ).fetchone()
    last = c.execute(
        "SELECT u.name,u.username,x.created_at FROM comments x JOIN users u ON u.id=x.author_id WHERE x.post_id=? AND x.deleted_at IS NULL ORDER BY x.created_at DESC,x.id DESC LIMIT 1",
        (pid,),
    ).fetchone()
    my_vote = (
        c.execute(
            "SELECT value FROM votes WHERE post_id=? AND user_id=?", (pid, uid)
        ).fetchone()
        if uid
        else None
    )
    solution = c.execute(
        "SELECT comment_id FROM solutions WHERE post_id=?", (pid,)
    ).fetchone()
    saved = (
        c.execute(
            "SELECT 1 FROM saves WHERE post_id=? AND user_id=?", (pid, uid)
        ).fetchone()
        if uid
        else None
    )
    return {
        "id": pid,
        "title": row["title"],
        "content": row["content"],
        "category_id": row["category_id"],
        "category_name": c.execute(
            "SELECT name FROM categories WHERE id=?", (row["category_id"],)
        ).fetchone()[0],
        "tags": _tags(c, pid),
        "author_name": c.execute(
            "SELECT name FROM users WHERE id=?", (row["author_id"],)
        ).fetchone()[0],
        "author_username": c.execute(
            "SELECT username FROM users WHERE id=?", (row["author_id"],)
        ).fetchone()[0],
        "created_at": row["created_at"],
        "edited_at": row["edited_at"],
        "likes_count": counts[0] or 0,
        "dislikes_count": counts[1] or 0,
        "comments_count": c.execute(
            "SELECT count(*) FROM comments WHERE post_id=? AND deleted_at IS NULL",
            (pid,),
        ).fetchone()[0],
        "my_vote": my_vote[0] if my_vote else 0,
        "saved": bool(saved),
        "is_owner": uid == row["author_id"],
        "solution_id": solution[0] if solution else None,
        "last_reply_name": last["name"] if last else None,
        "last_reply_username": last["username"] if last else None,
        "last_reply_at": last["created_at"] if last else None,
    }


def sidebar(c, uid):
    return {
        "categories": [
            dict(id=r[0], name=r[1], count=r[2])
            for r in c.execute(
                "SELECT c.id,c.name,count(p.id) FROM categories c LEFT JOIN posts p ON p.category_id=c.id GROUP BY c.id ORDER BY c.id"
            )
        ],
        "unanswered": [
            dict(id=r[0], title=r[1])
            for r in c.execute(
                "SELECT p.id,p.title FROM posts p LEFT JOIN comments x ON x.post_id=p.id WHERE x.id IS NULL ORDER BY p.created_at DESC,p.id DESC LIMIT 4"
            )
        ],
        "helpers": [
            dict(name=r[0], username=r[1], solutions=r[2])
            for r in c.execute(
                "SELECT u.name,u.username,count(*) FROM solutions s JOIN comments x ON x.id=s.comment_id JOIN users u ON u.id=x.author_id WHERE x.author_id != (SELECT author_id FROM posts WHERE id=s.post_id) GROUP BY u.id ORDER BY count(*) DESC,u.id LIMIT 3"
            )
        ],
        "activity": [
            dict(name=r[0], text=r[1], title=r[2], post_id=r[3], at=r[4])
            for r in c.execute(
                "SELECT name,text,title,post_id,at FROM (SELECT u.name,'sordu:' text,p.title,p.id post_id,p.created_at at,p.id id FROM posts p JOIN users u ON u.id=p.author_id UNION ALL SELECT u.name,'yanıtladı:' text,p.title,p.id post_id,x.created_at at,x.id id FROM comments x JOIN users u ON u.id=x.author_id JOIN posts p ON p.id=x.post_id WHERE x.deleted_at IS NULL) ORDER BY at DESC,id DESC LIMIT 4"
            )
        ],
    }


def list_posts(c, uid, params):
    q = params.get("q", "")
    if not isinstance(q, str) or len(q) > 160:
        raise ApiError(422, "Arama en çok 160 karakter olabilir.")
    ids = search.rank(c, q) if q else []
    clauses = []
    args = []
    if ids:
        clauses.append("p.id IN (" + ",".join("?" for _ in ids) + ")")
        args.extend(ids)
    elif q:
        return {"items": [], "total": 0}
    if params.get("tag"):
        clauses.append(
            "EXISTS(SELECT 1 FROM post_tags pt JOIN tags t ON t.id=pt.tag_id WHERE pt.post_id=p.id AND t.name=?)"
        )
        args.append(params["tag"])
    if params.get("status") == "open":
        clauses.append("NOT EXISTS(SELECT 1 FROM solutions s WHERE s.post_id=p.id)")
    if params.get("status") not in (None, "", "open"):
        raise ApiError(422, "Durum filtresi geçersiz.")
    if params.get("category_id"):
        if (
            not str(params["category_id"]).isdigit()
            or not c.execute(
                "SELECT 1 FROM categories WHERE id=?", (params["category_id"],)
            ).fetchone()
        ):
            raise ApiError(422, "Kategori bulunamadı.")
        clauses.append("p.category_id=?")
        args.append(params["category_id"])
    where = " WHERE " + " AND ".join(clauses) if clauses else ""
    total = c.execute("SELECT count(*) FROM posts p" + where, args).fetchone()[0]
    sort = params.get("sort", "relevance" if q else "active")
    if sort not in ("active", "new", "likes", "relevance"):
        raise ApiError(422, "Sıralama geçersiz.")
    order = {
        "new": "p.created_at DESC,p.id DESC",
        "active": "coalesce((SELECT max(created_at) FROM comments WHERE post_id=p.id AND deleted_at IS NULL),p.created_at) DESC,p.id DESC",
        "likes": "(SELECT count(*) FROM votes WHERE post_id=p.id AND value=1) DESC,p.id DESC",
        "relevance": "p.id DESC",
    }[sort]
    if sort == "relevance" and ids:
        order = (
            "CASE p.id "
            + " ".join(f"WHEN {pid} THEN {rank}" for rank, pid in enumerate(ids))
            + " ELSE 999999 END,p.id DESC"
        )
    raw_offset = params.get("offset", "0")
    if not str(raw_offset).isdigit() or len(str(raw_offset)) > 9:
        raise ApiError(422, "offset sıfır veya pozitif tam sayı olmalı.")
    offset = int(raw_offset)
    rows = c.execute(
        "SELECT p.* FROM posts p" + where + f" ORDER BY {order} LIMIT 12 OFFSET ?",
        (*args, offset),
    ).fetchall()
    return {"items": [_post_json(c, r, uid) for r in rows], "total": total}


def detail(c, uid, post_id):
    row = _post(c, post_id)
    post = _post_json(c, row, uid)
    comments = []
    for r in c.execute(
        "SELECT x.*,u.name author_name,u.username author_username,(SELECT count(*) FROM comment_likes l WHERE l.comment_id=x.id) likes_count,EXISTS(SELECT 1 FROM comment_likes l WHERE l.comment_id=x.id AND l.user_id=?) my_like FROM comments x JOIN users u ON u.id=x.author_id WHERE x.post_id=? ORDER BY x.id",
        (uid or -1, post_id),
    ):
        comments.append(
            {
                "id": r["id"],
                "author_name": r["author_name"],
                "author_username": r["author_username"],
                "content": r["content"],
                "parent_id": r["parent_id"],
                "depth": r["depth"],
                "created_at": r["created_at"],
                "edited_at": r["edited_at"],
                "likes_count": r["likes_count"],
                "my_like": bool(r["my_like"]),
                "is_mine": uid == r["author_id"],
                "deleted": bool(r["deleted_at"]),
            }
        )
    similar_ids = []
    for word in search.by_word(c, row["title"]):
        if word != post_id and word not in similar_ids:
            similar_ids.append(word)
        if len(similar_ids) == 3:
            break
    similar = [
        dict(
            id=x["id"],
            title=x["title"],
            solution_id=(lambda z: z[0] if z else None)(
                c.execute(
                    "SELECT comment_id FROM solutions WHERE post_id=?", (x["id"],)
                ).fetchone()
            ),
        )
        for x in (
            c.execute("SELECT id,title FROM posts WHERE id=?", (i,)).fetchone()
            for i in similar_ids
        )
        if x
    ]
    return {
        **post,
        "comments": comments,
        "watching": live.watching(post_id),
        "similar": similar,
    }


def _moderated(c, uid, kind, payload, post_id=None, comment_id=None):
    checked = " ".join(
        [
            payload.get("title", ""),
            payload.get("content", ""),
            " ".join(payload.get("tags", [])),
        ]
    )
    verdict = moderation.assess_ex(checked)
    decision, reason = verdict["decision"], verdict["reason"]
    excerpt = checked[:40]
    log = c.execute(
        "INSERT INTO moderation_log(decision,method,ms,excerpt,created_at,cause) SELECT ?,?,?,?,?,? WHERE ?!='comment' OR (SELECT count(*) FROM comments WHERE post_id=?)<200",
        (
            decision,
            verdict["method"],
            verdict["ms"],
            excerpt,
            db.now(),
            verdict["cause"],
            kind,
            post_id,
        ),
    )
    if not log.rowcount:
        raise ApiError(422, "Bu konuda yanıt sınırına ulaşıldı.")
    if decision == "block":
        cur = c.execute(
            "INSERT INTO moderation_items(source,author_id,post_id,comment_id,payload,reason,state,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (
                "model",
                uid,
                post_id,
                comment_id,
                json.dumps({"kind": kind, "data": payload}),
                reason,
                "blocked",
                db.now(),
            ),
        )
        return {"state": "blocked", "detail": reason, "item_id": cur.lastrowid}
    if decision == "review":
        cur = c.execute(
            "INSERT INTO moderation_items(source,author_id,post_id,comment_id,payload,reason,state,created_at) VALUES('model',?,?,?,?,?,'open',?)",
            (
                uid,
                post_id,
                comment_id,
                json.dumps({"kind": kind, "data": payload}),
                reason,
                db.now(),
            ),
        )
        live.emit(
            {
                "type": "desk.count",
                "count": c.execute(
                    "SELECT count(*) FROM moderation_items WHERE state='open'"
                ).fetchone()[0],
            }
        )
        return {"state": "pending", "detail": reason}
    return None


def _save_tags(c, pid, tags):
    c.execute("DELETE FROM post_tags WHERE post_id=?", (pid,))
    for tag in dict.fromkeys(
        str(t).strip().lower() for t in (tags or []) if str(t).strip()
    ):
        c.execute("INSERT OR IGNORE INTO tags(name) VALUES(?)", (tag,))
        tid = c.execute("SELECT id FROM tags WHERE name=?", (tag,)).fetchone()[0]
        c.execute("INSERT INTO post_tags VALUES(?,?)", (pid, tid))


def _validate_tags(tags):
    import re

    if (
        not isinstance(tags, list)
        or len(tags) > 5
        or any(
            not isinstance(tag, str) or not re.fullmatch(r"[\w-]{1,24}", tag)
            for tag in tags
        )
        or len({tag.lower() for tag in tags}) != len(tags)
    ):
        raise ApiError(422, "En çok 5 farklı, 1–24 karakterlik etiket kullan.")


def _post_fields(c, body):
    title, content, category_id = (
        body.get("title"),
        body.get("content"),
        body.get("category_id"),
    )
    if (
        not isinstance(title, str)
        or not 3 <= len(title.strip()) <= 160
        or not isinstance(content, str)
        or not 1 <= len(content.strip()) <= 5000
        or isinstance(category_id, bool)
        or not isinstance(category_id, int)
        or not c.execute(
            "SELECT 1 FROM categories WHERE id=?", (category_id,)
        ).fetchone()
    ):
        raise ApiError(422, "Başlık, içerik veya kategori geçersiz.")
    tags = body.get("tags", [])
    _validate_tags(tags)
    return title.strip(), content.strip(), category_id, tags


def create_post(c, uid, body):
    _need(uid)
    title, content, cat, tags = _post_fields(c, body)
    data = {
        "title": title,
        "content": content,
        "category_id": cat,
        "tags": tags,
    }
    blocked = _moderated(c, uid, "post", data)
    if blocked:
        return blocked
    cur = c.execute(
        "INSERT INTO posts(author_id,category_id,title,content,created_at) VALUES(?,?,?,?,?)",
        (uid, cat, title, content, db.now()),
    )
    _save_tags(c, cur.lastrowid, data["tags"])
    author = c.execute("SELECT name FROM users WHERE id=?", (uid,)).fetchone()
    live.emit(
        {
            "type": "activity",
            "item": {
                "name": author["name"],
                "text": "sordu:",
                "title": title,
                "post_id": cur.lastrowid,
                "at": db.now(),
            },
        }
    )
    live.emit({"type": "post.changed", "post_id": cur.lastrowid})
    live.reindex(cur.lastrowid)
    return {"state": "published", "id": cur.lastrowid}


def edit_post(c, uid, post_id, body):
    _need(uid)
    row = _post(c, post_id)
    if row["author_id"] != uid:
        raise ApiError(403, "Yalnızca kendi konunu düzenleyebilirsin.")
    title, content, category_id, tags = _post_fields(c, body)
    data = {
        "title": title,
        "content": content,
        "category_id": category_id,
        "tags": tags,
    }
    blocked = _moderated(c, uid, "post_edit", data, post_id)
    if blocked:
        return blocked
    c.execute(
        "UPDATE posts SET title=?,content=?,category_id=?,edited_at=? WHERE id=?",
        (data["title"], data["content"], data["category_id"], db.now(), post_id),
    )
    _save_tags(c, post_id, data["tags"])
    live.emit({"type": "post.changed", "post_id": post_id})
    live.reindex(post_id)
    return {"state": "published", "id": post_id}


def delete_post(c, uid, post_id):
    _need(uid)
    row = _post(c, post_id)
    if row["author_id"] != uid:
        raise ApiError(403, "Yalnızca kendi konunu silebilirsin.")
    c.execute("DELETE FROM posts WHERE id=?", (post_id,))
    return {}


def vote(c, uid, post_id, body):
    _need(uid)
    row = _post(c, post_id)
    if row["author_id"] == uid:
        raise ApiError(403, "Kendi konuna oy veremezsin.")
    value = body.get("value")
    if isinstance(value, bool) or not isinstance(value, int) or value not in (-1, 0, 1):
        raise ApiError(422, "Oy -1, 0 veya 1 olmalı.")
    c.execute("DELETE FROM votes WHERE post_id=? AND user_id=?", (post_id, uid))
    if value:
        c.execute("INSERT INTO votes VALUES(?,?,?)", (post_id, uid, value))
    live.emit({"type": "post.changed", "post_id": post_id})
    return {"ok": True}


def save(c, uid, post_id, body):
    _need(uid)
    _post(c, post_id)
    if not isinstance(body.get("on"), bool):
        raise ApiError(422, "on alanı boolean olmalı.")
    if body["on"]:
        c.execute("INSERT OR IGNORE INTO saves VALUES(?,?)", (post_id, uid))
    else:
        c.execute("DELETE FROM saves WHERE post_id=? AND user_id=?", (post_id, uid))
    return {"ok": True}


def solution(c, uid, post_id, body):
    _need(uid)
    post = _post(c, post_id)
    if post["author_id"] != uid:
        raise ApiError(403, "Çözümü yalnızca konu yazarı seçebilir.")
    if "comment_id" not in body:
        raise ApiError(422, "comment_id alanı gerekli.")
    cid = body.get("comment_id")
    previous = c.execute(
        "SELECT comment_id FROM solutions WHERE post_id=?", (post_id,)
    ).fetchone()
    if cid is None:
        c.execute("DELETE FROM solutions WHERE post_id=?", (post_id,))
    else:
        if (
            isinstance(cid, bool)
            or not isinstance(cid, int)
            or not c.execute(
                "SELECT 1 FROM comments WHERE id=? AND post_id=? AND deleted_at IS NULL",
                (cid, post_id),
            ).fetchone()
        ):
            raise ApiError(422, "Yanıt bu konuya ait değil.")
        c.execute(
            "INSERT INTO solutions VALUES(?,?) ON CONFLICT(post_id) DO UPDATE SET comment_id=excluded.comment_id",
            (post_id, cid),
        )
        solved_author = c.execute(
            "SELECT author_id FROM comments WHERE id=?", (cid,)
        ).fetchone()[0]
        if (not previous or previous[0] != cid) and solved_author != uid:
            live.notify(
                c,
                solved_author,
                uid,
                "solution",
                "Yanıtınız çözüm olarak seçildi.",
                post_id,
                cid,
            )
    live.emit({"type": "post.changed", "post_id": post_id})
    return {"ok": True}


def create_comment(c, uid, post_id, body):
    _need(uid)
    _post(c, post_id)
    content = body.get("content")
    parent = body.get("parent_id")
    if not isinstance(content, str) or not 1 <= len(content.strip()) <= 2000:
        raise ApiError(422, "Yanıt boş olamaz.")
    content = content.strip()
    if parent is not None:
        if isinstance(parent, bool) or not isinstance(parent, int) or parent <= 0:
            raise ApiError(422, "parent_id null veya pozitif tam sayı olmalı.")
        p = c.execute(
            "SELECT depth FROM comments WHERE id=? AND post_id=?", (parent, post_id)
        ).fetchone()
        if not p:
            raise ApiError(422, "Üst yanıt bulunamadı.")
        if p[0] + 1 > MAX_DEPTH:
            raise ApiError(422, f"Yanıt ağacı en fazla {MAX_DEPTH} düzey iner.")
    blocked = _moderated(
        c, uid, "comment", {"content": content, "parent_id": parent}, post_id
    )
    if blocked:
        return blocked
    cid = publish_comment(c, post_id, uid, content, parent)
    return {"state": "published", "id": cid}


def _comment(c, cid):
    row = c.execute("SELECT * FROM comments WHERE id=?", (cid,)).fetchone()
    if not row:
        raise ApiError(404, "Yanıt bulunamadı.")
    return row


def edit_comment(c, uid, comment_id, body):
    _need(uid)
    row = _comment(c, comment_id)
    if row["author_id"] != uid:
        raise ApiError(403, "Yalnızca kendi yanıtını düzenleyebilirsin.")
    content = body.get("content")
    if row["deleted_at"]:
        raise ApiError(422, "Silinmiş yanıt düzenlenemez.")
    if not isinstance(content, str) or not 1 <= len(content.strip()) <= 2000:
        raise ApiError(422, "Yanıt boş olamaz.")
    content = content.strip()
    blocked = _moderated(
        c, uid, "comment_edit", {"content": content}, row["post_id"], comment_id
    )
    if blocked:
        return blocked
    c.execute(
        "UPDATE comments SET content=?,edited_at=? WHERE id=?",
        (content, db.now(), comment_id),
    )
    live.emit({"type": "post.changed", "post_id": row["post_id"]})
    return {"state": "published", "id": comment_id}


def delete_comment(c, uid, comment_id):
    _need(uid)
    row = _comment(c, comment_id)
    if row["author_id"] != uid:
        raise ApiError(403, "Yalnızca kendi yanıtını silebilirsin.")
    c.execute(
        "DELETE FROM solutions WHERE post_id=? AND comment_id=?",
        (row["post_id"], comment_id),
    )
    c.execute("DELETE FROM comment_likes WHERE comment_id=?", (comment_id,))
    if c.execute(
        "SELECT 1 FROM comments WHERE parent_id=? LIMIT 1", (comment_id,)
    ).fetchone():
        c.execute(
            "UPDATE comments SET content='',deleted_at=? WHERE id=?",
            (db.now(), comment_id),
        )
    else:
        c.execute("DELETE FROM comments WHERE id=?", (comment_id,))
    live.emit({"type": "post.changed", "post_id": row["post_id"]})
    return {}


def like_comment(c, uid, comment_id, body):
    _need(uid)
    row = _comment(c, comment_id)
    if row["deleted_at"]:
        raise ApiError(422, "Silinmiş yanıt beğenilemez.")
    if row["author_id"] == uid:
        raise ApiError(403, "Kendi yanıtını beğenemezsin.")
    if not isinstance(body.get("on"), bool):
        raise ApiError(422, "on alanı boolean olmalı.")
    if body["on"]:
        c.execute("INSERT OR IGNORE INTO comment_likes VALUES(?,?)", (comment_id, uid))
    else:
        c.execute(
            "DELETE FROM comment_likes WHERE comment_id=? AND user_id=?",
            (comment_id, uid),
        )
    live.emit({"type": "post.changed", "post_id": row["post_id"]})
    return {"ok": True}


def suggestions(c, uid, q):
    if not isinstance(q, str) or len(q) > 160:
        raise ApiError(422, "Arama en çok 160 karakter olabilir.")
    if not q.strip():
        return []
    ids = search.rank(c, q, suggest=True)[:4]
    return [
        _post_json(c, row, uid)
        for row in (
            c.execute("SELECT * FROM posts WHERE id=?", (pid,)).fetchone()
            for pid in ids
        )
        if row
    ]
