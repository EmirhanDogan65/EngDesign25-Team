import hashlib, hmac, re, secrets, time
from . import ApiError
from .db import now

DEMO_PASSWORD = "Forum25!demo"
DEMOS = [
    ("muhittin", "Muhittin", "moderator"),
    ("defne", "Defne", "member"),
    ("selin", "Selin", "member"),
]
_failures = {}


def _hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def ensure_demos(c):
    for username, name, role in DEMOS:
        if not c.execute(
            "SELECT 1 FROM users WHERE username=?", (username,)
        ).fetchone():
            salt = secrets.token_bytes(16)
            c.execute(
                "INSERT INTO users(username,name,password_hash,salt,role,created_at) VALUES(?,?,?,?,?,?)",
                (username, name, _hash(DEMO_PASSWORD, salt), salt, role, now()),
            )


def user(c, uid):
    row = (
        c.execute("SELECT username,name,role FROM users WHERE id=?", (uid,)).fetchone()
        if uid
        else None
    )
    return dict(row) if row else None


def session(c, uid):
    token = secrets.token_urlsafe(32)
    expires = now()
    from datetime import datetime, timezone, timedelta

    expires = (
        (datetime.now(timezone.utc) + timedelta(days=7))
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )
    c.execute(
        "INSERT INTO sessions VALUES(?,?,?)",
        (hashlib.sha256(token.encode()).hexdigest(), uid, expires),
    )
    return token


def identify(c, token):
    if not token:
        return None
    row = c.execute(
        "SELECT user_id FROM sessions WHERE token_hash=? AND expires_at>?",
        (hashlib.sha256(token.encode()).hexdigest(), now()),
    ).fetchone()
    return row["user_id"] if row else None


def logout(c, token):
    if token:
        c.execute(
            "DELETE FROM sessions WHERE token_hash=?",
            (hashlib.sha256(token.encode()).hexdigest(),),
        )


def _canonical_login(c, name):
    # Preserve actual accounts on upgrades. Only alias an unused legacy name.
    if name == "moderator" and not c.execute(
        "SELECT 1 FROM users WHERE username=?", (name,)
    ).fetchone():
        if c.execute(
            "SELECT 1 FROM users WHERE username='muhittin' AND role='moderator'"
        ).fetchone():
            return "muhittin"
    return name


def login(c, body):
    name = str(body.get("username", "")).strip().lower()
    password = body.get("password", "")
    name = _canonical_login(c, name)
    key = name
    times = [t for t in _failures.get(key, []) if time.monotonic() - t < 300]
    if len(times) >= 5:
        raise ApiError(429, "Çok fazla deneme; daha sonra tekrar deneyin")
    row = c.execute("SELECT * FROM users WHERE username=?", (name,)).fetchone()
    valid = bool(
        row
        and row["password_hash"]
        and isinstance(password, str)
        and hmac.compare_digest(_hash(password, row["salt"]), row["password_hash"])
    )
    if not valid:
        times.append(time.monotonic())
        _failures[key] = times
        raise ApiError(401, "Kullanıcı adı veya parola hatalı")
    _failures.pop(key, None)
    return {"user": user(c, row["id"]), "token": session(c, row["id"])}


def register(c, body):
    raw_name = body.get("username")
    if not isinstance(raw_name, str):
        raise ApiError(422, "Kullanıcı adı 3–24 karakter olmalı")
    name = raw_name.strip().lower()
    password = body.get("password")
    if not re.fullmatch(r"[a-z0-9_-]{3,24}", name):
        raise ApiError(422, "Kullanıcı adı 3–24 karakter olmalı")
    if not isinstance(password, str) or len(password) < 8:
        raise ApiError(422, "Parola en az 8 karakter olmalı")
    if name == "moderator" or c.execute("SELECT 1 FROM users WHERE username=?", (name,)).fetchone():
        raise ApiError(422, "Bu kullanıcı adı kullanılıyor")
    salt = secrets.token_bytes(16)
    uid = c.execute(
        "INSERT INTO users(username,name,password_hash,salt,role,created_at) VALUES(?,?,?,?,?,?)",
        (name, name, _hash(password, salt), salt, "member", now()),
    ).lastrowid
    return {"user": user(c, uid), "token": session(c, uid)}


def profile(c, username, viewer=None):
    username = _canonical_login(c, username)
    row = c.execute(
        "SELECT id,username,name,role FROM users WHERE username=?", (username,)
    ).fetchone()
    if not row:
        raise ApiError(404, "Kullanıcı bulunamadı")
    uid = row["id"]
    questions = [
        dict(r)
        for r in c.execute(
            "SELECT p.id post_id,p.title,p.content text,EXISTS(SELECT 1 FROM solutions s WHERE s.post_id=p.id) solved,(SELECT count(*) FROM comments x WHERE x.post_id=p.id) count,p.created_at at FROM posts p WHERE p.author_id=? ORDER BY p.created_at DESC",
            (uid,),
        )
    ]
    answers = [
        dict(r)
        for r in c.execute(
            "SELECT p.id post_id,p.title,c.content text,EXISTS(SELECT 1 FROM solutions s WHERE s.comment_id=c.id AND s.post_id=c.post_id) solved,(SELECT count(*) FROM comment_likes l WHERE l.comment_id=c.id) count,c.created_at at FROM comments c JOIN posts p ON p.id=c.post_id WHERE c.author_id=? AND c.deleted_at IS NULL ORDER BY c.created_at DESC",
            (uid,),
        )
    ]
    solved = c.execute(
        "SELECT count(*) FROM solutions s JOIN comments c ON c.id=s.comment_id JOIN posts p ON p.id=s.post_id WHERE c.author_id=? AND c.author_id!=p.author_id AND c.deleted_at IS NULL",
        (uid,),
    ).fetchone()[0]
    top_category = c.execute(
        "SELECT p.category_id,cg.name,count(*) n FROM solutions s JOIN comments c ON c.id=s.comment_id JOIN posts p ON p.id=s.post_id JOIN categories cg ON cg.id=p.category_id WHERE c.author_id=? AND p.author_id!=c.author_id AND c.deleted_at IS NULL GROUP BY p.category_id ORDER BY n DESC,p.category_id LIMIT 1",
        (uid,),
    ).fetchone()
    badges = [
        {
            "name": "İlk yanıt",
            "rule": "İlk yanıtını yazdı",
            "icon": "reply",
            "earned": len(answers) > 0,
        },
        {
            "name": "İlk çözüm",
            "rule": "Bir çözüm yanıtı yazdı",
            "icon": "check",
            "earned": solved > 0,
        },
        {
            "name": "Dolu portakal",
            "rule": "Sekiz çözüm yanıtı yazdı",
            "icon": "orange",
            "earned": solved >= 8,
        },
        {
            "name": "Çok beğenilen",
            "rule": "Bir yanıtı on beğeni aldı",
            "icon": "up",
            "earned": c.execute(
                "SELECT 1 FROM comment_likes l JOIN comments x ON x.id=l.comment_id WHERE x.author_id=? GROUP BY x.id HAVING count(*)>=10 LIMIT 1",
                (uid,),
            ).fetchone()
            is not None,
        },
    ]
    result = {
        "username": row["username"],
        "name": row["name"],
        "role": row["role"],
        "solutions": solved,
        "top_category": top_category["name"] if top_category else None,
        "questions": questions,
        "answers": answers,
        "badges": badges,
    }
    if viewer == uid:
        result["saved"] = [
            dict(r)
            for r in c.execute(
                "SELECT p.id post_id,p.title,p.content text,EXISTS(SELECT 1 FROM solutions s WHERE s.post_id=p.id) solved,(SELECT count(*) FROM comments x WHERE x.post_id=p.id AND x.deleted_at IS NULL) count,p.created_at at FROM saves s JOIN posts p ON p.id=s.post_id WHERE s.user_id=? ORDER BY p.created_at DESC",
                (uid,),
            )
        ]
    return result
