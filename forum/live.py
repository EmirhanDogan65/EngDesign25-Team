"""Sınırlı SSE bağlantıları, işlem sonrası olay yayını ve bildirim erişimi."""

import json
import queue
import select
import socket
import threading
import time

MAX_CONNECTIONS = 50
_lock = threading.RLock()
_connections = 0
_subscribers = set()
_watchers = {}
_local = threading.local()
_reindex = set()


def reset():
    _local.events = []
    _local.reindex = set()


def emit(event_dict, user_id=None):
    if not isinstance(event_dict, dict) or not event_dict.get("type"):
        return
    if not hasattr(_local, "events"):
        reset()
    _local.events.append((dict(event_dict), user_id))


def reindex(post_id):
    if not hasattr(_local, "reindex"):
        reset()
    _local.reindex.add(int(post_id))


def flush():
    events = getattr(_local, "events", [])
    indexes = getattr(_local, "reindex", set())
    for event, uid in events:
        _publish(event, uid)
    for pid in indexes:
        from .search import schedule

        schedule(pid)
    reset()


def _publish(event, user_id=None):
    typ = event["type"]
    pid = event.get("post_id")
    with _lock:
        subscribers = list(_subscribers)
    for sub in subscribers:
        uid, watched, q, moderator, closed, name = sub
        if closed.is_set():
            continue
        if typ == "notification":
            allowed = uid == user_id
        elif typ == "desk.count":
            allowed = moderator
        elif typ in {"post.changed", "presence"}:
            allowed = watched == pid
        else:
            allowed = True
        if allowed:
            try:
                q.put_nowait(event)
            except queue.Full:
                closed.set()
                while True:
                    try:
                        q.get_nowait()
                    except queue.Empty:
                        break
                q.put_nowait(None)


def open_stream():
    global _connections
    with _lock:
        if _connections >= MAX_CONNECTIONS:
            return False
        _connections += 1
        return True


def close_stream():
    global _connections
    with _lock:
        _connections = max(0, _connections - 1)


def stream(handler, uid, user, post_id):
    if not open_stream():
        handler.send_response(503)
        handler.send_header("Content-Type", "application/json; charset=utf-8")
        handler.end_headers()
        handler.wfile.write(b'{"detail":"Cok fazla canli baglanti"}')
        return
    q = queue.Queue(maxsize=64)
    closed = threading.Event()
    name = user.get("name") if user else "Misafir"
    sub = (
        uid,
        post_id,
        q,
        bool(user and user.get("role") == "moderator"),
        closed,
        name,
    )
    with _lock:
        _subscribers.add(sub)
    handler.send_response(200)
    handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
    handler.send_header("Cache-Control", "no-cache")
    handler.send_header("Connection", "keep-alive")
    handler.end_headers()
    _presence(post_id)
    try:
        handler.wfile.write(b": ping\n\n")
        handler.wfile.flush()
        last_ping = time.monotonic()
        while True:
            conn = getattr(handler, "connection", None)
            if conn:
                try:
                    readable, _, _ = select.select([conn], [], [], 0)
                    if readable and conn.recv(1, socket.MSG_PEEK) == b"":
                        break
                except (OSError, ValueError):
                    break
            if closed.is_set():
                break
            try:
                event = q.get(timeout=0.5)
            except queue.Empty:
                if time.monotonic() - last_ping >= 15:
                    handler.wfile.write(b": ping\n\n")
                    handler.wfile.flush()
                    last_ping = time.monotonic()
                continue
            if event is None:
                break
            handler.wfile.write(
                ("data: " + json.dumps(event, ensure_ascii=False) + "\n\n").encode()
            )
            handler.wfile.flush()
            last_ping = time.monotonic()
    except (BrokenPipeError, ConnectionResetError, OSError):
        pass
    finally:
        with _lock:
            _subscribers.discard(sub)
        _presence(post_id)
        close_stream()


def _presence(post_id):
    if post_id is None:
        return
    with _lock:
        names = {s[5] for s in _subscribers if s[1] == post_id and s[5]}
        if names:
            _watchers[post_id] = names
        else:
            _watchers.pop(post_id, None)
        names = sorted(names)
        subscribers = [s for s in _subscribers if s[1] == post_id]
    event = {"type": "presence", "post_id": post_id, "names": names}
    for sub in subscribers:
        try:
            sub[2].put_nowait(event)
        except queue.Full:
            sub[4].set()
            while True:
                try:
                    sub[2].get_nowait()
                except queue.Empty:
                    break
            sub[2].put_nowait(None)


def watching(post_id):
    with _lock:
        return sorted(_watchers.get(post_id, set()))


def notify(c, user_id, actor_id, kind, text, post_id=None, comment_id=None):
    if user_id == actor_id:
        return None
    from .db import now

    created = now()
    cur = c.execute(
        "INSERT INTO notifications(user_id,actor_id,kind,text,post_id,comment_id,created_at) VALUES(?,?,?,?,?,?,?)",
        (user_id, actor_id, kind, text, post_id, comment_id, created),
    )
    actor = c.execute("SELECT name FROM users WHERE id=?", (actor_id,)).fetchone()
    item = {
        "id": cur.lastrowid,
        "name": actor[0] if actor else "",
        "text": text,
        "post_id": post_id,
        "at": created,
        "read": False,
    }
    emit({"type": "notification", "item": item}, user_id)
    return item


def notifications(c, uid):
    return [
        dict(id=r[0], name=r[1], text=r[2], post_id=r[3], at=r[4], read=bool(r[5]))
        for r in c.execute(
            "SELECT n.id,u.name,n.text,n.post_id,n.created_at,n.read_at IS NOT NULL FROM notifications n LEFT JOIN users u ON u.id=n.actor_id WHERE n.user_id=? ORDER BY n.id DESC LIMIT 100",
            (uid,),
        )
    ]


def read(c, uid):
    c.execute(
        "UPDATE notifications SET read_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE user_id=? AND read_at IS NULL",
        (uid,),
    )
    return {}
