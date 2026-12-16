import os
from http.server import ThreadingHTTPServer
from pathlib import Path


def load_env():
    path = Path(__file__).with_name(".env")
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, value = text.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def main():
    load_env()
    from forum.db import init_db
    from forum.search import initialize_embeddings
    from forum.server import Handler

    init_db()
    initialize_embeddings()
    server = ThreadingHTTPServer(
        ("127.0.0.1", int(os.environ.get("PORT", "8000"))), Handler
    )
    print(
        f"Forum: http://{server.server_address[0]}:{server.server_address[1]}",
        flush=True,
    )
    server.serve_forever()


if __name__ == "__main__":
    main()
