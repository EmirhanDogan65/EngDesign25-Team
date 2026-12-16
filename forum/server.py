import json
import mimetypes
import re
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import ApiError
from . import accounts, db, live, moderation, search, topics

ROOT = Path(__file__).resolve().parent.parent


def _json(handler, value, status=200, headers=()):
    raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(raw)))
    for key, val in headers:
        handler.send_header(key, val)
    handler.end_headers()
    handler.wfile.write(raw)


def _params(query):
    return {k: v[-1] for k, v in parse_qs(query, keep_blank_values=True).items()}


def _body(handler):
    if (
        handler.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        != "application/json"
    ):
        raise ApiError(400, "application/json gerekli")
    try:
        size = int(handler.headers.get("Content-Length", "-1"))
    except ValueError:
        size = -1
    if size < 0 or size > 30000:
        raise ApiError(400, "İstek boyutu geçersiz")
    try:
        value = json.loads(handler.rfile.read(size).decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise ApiError(400, "Geçersiz JSON") from None
    if not isinstance(value, dict):
        raise ApiError(400, "JSON nesnesi gerekli")
    return value


def _identity(handler, c):
    cookie = SimpleCookie()
    cookie.load(handler.headers.get("Cookie", ""))
    token = cookie["forum_session"].value if "forum_session" in cookie else ""
    return accounts.identify(c, token)


def _static(handler, path):
    rel = "index.html" if path == "/" else path.lstrip("/")
    if any(part == ".env" or part.startswith(".env.") for part in Path(rel).parts):
        raise ApiError(404, "Bulunamadı")
    target = (ROOT / "web" / rel).resolve()
    if (
        ROOT.joinpath("web").resolve() not in target.parents
        and target != (ROOT / "web" / "index.html").resolve()
    ):
        raise ApiError(404, "Bulunamadı")
    if not target.is_file():
        raise ApiError(404, "Bulunamadı")
    raw = target.read_bytes()
    handler.send_response(200)
    handler.send_header(
        "Content-Type",
        mimetypes.guess_type(target.name)[0] or "application/octet-stream",
    )
    handler.send_header("Content-Length", str(len(raw)))
    handler.end_headers()
    handler.wfile.write(raw)


def _decision(result):
    status = {"published": 201, "pending": 202, "blocked": 422}
    return result, status.get(result.get("state"), 200), ()


def _login(c, body):
    return accounts.login(c, body), 200, ()


def _register(c, body):
    return accounts.register(c, body), 201, ()


def _post_detail(c, uid, match, body, params):
    return topics.detail(c, uid, int(match[1])), 200, ()


def _post_edit(c, uid, match, body, params):
    return _decision(topics.edit_post(c, uid, int(match[1]), body))


def _post_delete(c, uid, match, body, params):
    return topics.delete_post(c, uid, int(match[1])), 200, ()


def _post_write(c, uid, match, body, params):
    pid, action = int(match[1]), match[2]
    if action == "comments":
        return _decision(topics.create_comment(c, uid, pid, body))
    return getattr(topics, action)(c, uid, pid, body), 200, ()


def _helped(c, uid, match, body, params):
    return search.helped(c, uid, int(match[1]), body), 200, ()


def _comment_edit(c, uid, match, body, params):
    return _decision(topics.edit_comment(c, uid, int(match[1]), body))


def _comment_delete(c, uid, match, body, params):
    return topics.delete_comment(c, uid, int(match[1])), 200, ()


def _comment_like(c, uid, match, body, params):
    return topics.like_comment(c, uid, int(match[1]), body), 200, ()


def _moderation_decide(c, uid, match, body, params):
    return moderation.decide(c, uid, int(match[1]), body), 200, ()


def _appeal(c, uid, match, body, params):
    return moderation.appeal(c, uid, int(match[1])), 200, ()


ROUTES = [
    (
        "GET",
        "/api/session",
        lambda c, u, m, b, p: ({"user": accounts.user(c, u)}, 200, ()),
    ),
    ("POST", "/api/login", lambda c, u, m, b, p: _login(c, b)),
    ("POST", "/api/register", lambda c, u, m, b, p: _register(c, b)),
    ("POST", "/api/logout", lambda c, u, m, b, p: ({}, 200, ())),
    ("GET", "/api/sidebar", lambda c, u, m, b, p: (topics.sidebar(c, u), 200, ())),
    ("GET", "/api/posts", lambda c, u, m, b, p: (topics.list_posts(c, u, p), 200, ())),
    (
        "POST",
        "/api/posts",
        lambda c, u, m, b, p: _decision(topics.create_post(c, u, b)),
    ),
    (
        "GET",
        "/api/suggestions",
        lambda c, u, m, b, p: (topics.suggestions(c, u, p.get("q", "")), 200, ()),
    ),
    ("GET", r"/api/posts/(\d+)", _post_detail),
    ("PATCH", r"/api/posts/(\d+)", _post_edit),
    ("DELETE", r"/api/posts/(\d+)", _post_delete),
    ("PUT", r"/api/posts/(\d+)/(vote|save|solution)", _post_write),
    ("POST", r"/api/posts/(\d+)/(comments)", _post_write),
    ("POST", r"/api/posts/(\d+)/helped", _helped),
    ("PATCH", r"/api/comments/(\d+)", _comment_edit),
    ("DELETE", r"/api/comments/(\d+)", _comment_delete),
    ("PUT", r"/api/comments/(\d+)/like", _comment_like),
    (
        "GET",
        r"/api/users/([a-z0-9_-]{3,24})",
        lambda c, u, m, b, p: (accounts.profile(c, m[1], u), 200, ()),
    ),
    (
        "GET",
        "/api/notifications",
        lambda c, u, m, b, p: (live.notifications(c, u), 200, ()),
    ),
    (
        "PUT",
        "/api/notifications/read",
        lambda c, u, m, b, p: (live.read(c, u), 200, ()),
    ),
    (
        "POST",
        "/api/reports",
        lambda c, u, m, b, p: (moderation.report(c, u, b), 200, ()),
    ),
    (
        "GET",
        "/api/moderation",
        lambda c, u, m, b, p: (moderation.desk(c, u), 200, ()),
    ),
    ("PUT", r"/api/moderation/(\d+)", _moderation_decide),
    ("POST", r"/api/moderation/(\d+)/appeal", _appeal),
    (
        "GET",
        "/api/lab",
        lambda c, u, m, b, p: (search.lab(c, p.get("q", "")), 200, ()),
    ),
    (
        "GET",
        "/api/lab/results",
        lambda c, u, m, b, p: (search.results(c), 200, ()),
    ),
]


def _route(method, path, c, uid, params, body, handler):
    for verb, pattern, callback in ROUTES:
        match = re.fullmatch(pattern, path)
        if not match:
            continue
        if verb != method:
            continue
        if method != "GET" and path not in (
            "/api/login",
            "/api/register",
            "/api/logout",
        ):
            _require(uid)
        result = callback(c, uid, match, body, params)
        if path == "/api/logout":
            cookie = SimpleCookie()
            cookie.load(handler.headers.get("Cookie", ""))
            accounts.logout(
                c, cookie["forum_session"].value if "forum_session" in cookie else ""
            )
            expired = "forum_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0"
            return result[0], result[1], (("Set-Cookie", expired),)
        if path in ("/api/login", "/api/register"):
            payload, status, _ = result
            token = payload.pop("token")
            cookie = f"forum_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=604800"
            return payload, status, (("Set-Cookie", cookie),)
        return result
    if path.startswith("/api/"):
        if any(re.fullmatch(pattern, path) for _, pattern, _ in ROUTES):
            raise ApiError(405, "Yöntem desteklenmiyor")
        raise ApiError(404, "Bulunamadı")
    raise ApiError(404, "Bulunamadı")


def _require(uid):
    if uid is None:
        raise ApiError(401, "Giriş gerekli")


class Handler(BaseHTTPRequestHandler):
    def _handle(self):
        split = urlsplit(self.path)
        path = split.path
        if path in ("/api/live", "/live") and self.command == "GET":
            return self._live()
        if not path.startswith("/api/"):
            try:
                return _static(self, path)
            except ApiError as exc:
                return _json(self, exc.body, exc.status)
        c = db.connect()
        live.reset()
        try:
            uid = _identity(self, c)
            body = _body(self) if self.command in ("POST", "PUT", "PATCH") else {}
            result, status, headers = _route(
                self.command, path, c, uid, _params(split.query), body, self
            )
            c.commit()
            live.flush()
            _json(self, result, status, headers)
        except ApiError as exc:
            c.rollback()
            _json(self, exc.body, exc.status)
        except Exception:
            c.rollback()
            _json(self, {"detail": "Sunucu hatası"}, 500)
        finally:
            live.reset()
            c.close()

    def end_headers(self):
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        super().end_headers()

    def _live(self):
        split = urlsplit(self.path)
        c = db.connect()
        try:
            uid = _identity(self, c)
            user = accounts.user(c, uid) if uid else None
            post_id = (
                int(_params(split.query)["post_id"])
                if _params(split.query).get("post_id", "").isdigit()
                else None
            )
        finally:
            c.close()
        live.stream(self, uid, user, post_id)

    def do_GET(self):
        self._handle()

    def do_POST(self):
        self._handle()

    def do_PUT(self):
        self._handle()

    def do_PATCH(self):
        self._handle()

    def do_DELETE(self):
        self._handle()

    def log_message(self, *args):
        pass
