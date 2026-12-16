"""Tur 1 sözleşmesi. Geçici dosya ve gerçek HTTP, dış servis yok."""

import http.client
import unittest
from concurrent.futures import ThreadPoolExecutor

from checks.verify import Client, deep_chain, ranking, server


class Tur1(unittest.TestCase):
    def setUp(self):
        running = server()
        port = running.__enter__()
        self.addCleanup(running.__exit__, None, None, None)
        self.owner, self.other = Client(port), Client(port)
        self.assertIsNone(self.owner.get("session")["user"])
        self.assertEqual(self.owner.login("moderator")["role"], "moderator")
        self.assertEqual(self.other.login("defne")["role"], "member")
        self.body = dict(
            title="Örnek sıralama",
            content="Bu yöntem berbat sonuç veriyor",
            category_id=1,
            tags=["dizi", "python"],
        )

    def create(self):
        post = self.owner.call("POST", "posts", self.body, 201)
        self.assertEqual(post["state"], "published")
        return "posts/" + str(post["id"])

    def test_demo_and_ranking(self):
        a = self.owner
        first = a.get("posts")
        self.assertEqual(first["total"], 24)
        self.assertEqual(len(first["items"]), 12)
        self.assertEqual(
            len({x["id"] for x in first["items"] + a.get("posts", offset=12)["items"]}),
            24,
        )
        self.assertEqual(sum(i["count"] for i in a.get("sidebar")["categories"]), 24)
        self.assertTrue(any(x["depth"] > 2 for x in a.get("posts/7")["comments"]))
        self.assertEqual(a.get("posts", q="mutex")["total"], 1)
        self.assertIn(5, [x["id"] for x in a.get("posts", q="robo")["items"]])
        sidebar = a.get("sidebar")
        self.assertTrue(sidebar["helpers"] and sidebar["activity"])
        sample = a.get("suggestions", q="SQLite kilitli")
        self.assertLessEqual(len(sample), 4)
        self.assertEqual(sample[0]["id"], 7)
        post_keys = set(
            "id title content category_id category_name tags author_name author_username created_at edited_at likes_count dislikes_count comments_count my_vote saved is_owner solution_id last_reply_name last_reply_username last_reply_at".split()
        )
        for row in [*sample, *first["items"]]:
            self.assertFalse(post_keys - set(row))
        self.assertTrue(
            all(
                not row["solution_id"] for row in a.get("posts", status="open")["items"]
            )
        )
        popular = a.get("posts", sort="likes")["items"]
        self.assertEqual(
            [p["likes_count"] for p in popular],
            sorted([p["likes_count"] for p in popular], reverse=True),
        )
        self.assertEqual(a.get("notifications"), [])
        self.assertEqual(
            a.get("moderation"),
            dict(counts=dict(published=0, pending=0, blocked=0), items=[], log=[]),
        )
        methods = a.get("lab", q="SQLite")["methods"]
        self.assertEqual(
            [m["name"] for m in methods],
            ["Kasım", "Kelime", "+ Harf parçası", "+ Anlam"],
        )
        ranking(a)

    def test_validation(self):
        for fields in [
            dict(title=None),
            dict(tags=[1]),
            dict(category_id=999),
            dict(content="   "),
            dict(title="x"),
        ]:
            with self.subTest(fields=fields):
                result = self.owner.call(
                    "POST", "posts", dict(self.body, **fields), 422
                )
                self.assertNotIn("state", result)
        blocked = self.owner.call(
            "POST", "posts", dict(self.body, title="Sen aptalsın"), 422
        )
        self.assertEqual(blocked["state"], "blocked")
        self.assertTrue(blocked["item_id"])
        self.assertEqual(self.owner.get("posts")["total"], 24)

    def test_credentials_and_sessions(self):
        a, b = self.owner, self.other
        b.call("POST", "register", dict(username=None, password="123456789"), 422)
        b.login("moderator")
        b.call("POST", "logout", {})
        self.assertEqual(a.get("session")["user"]["username"], "moderator")
        bad = dict(username="selin", password="geçersiz")
        other = b.call("POST", "login", dict(bad, username="yok"), 401)
        for _ in range(5):
            self.assertEqual(b.call("POST", "login", bad, 401), other)
        b.call("POST", "login", bad, 429)

    def test_transport(self):
        for path, status in [
            ("/", 200),
            ("/js/api.js", 200),
            ("/../.env", 404),
            ("/.env", 404),
            ("/%2e%2e/.env", 404),
            ("/api/live", 200),
        ]:
            conn = http.client.HTTPConnection("127.0.0.1", self.owner.port, timeout=3)
            try:
                conn.request("GET", path)
                response = conn.getresponse()
                self.assertEqual(response.status, status, path)
                self.assertEqual(
                    response.getheader("X-Content-Type-Options"), "nosniff"
                )
                self.assertEqual(
                    response.getheader("Content-Security-Policy"),
                    "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
                )
                if path == "/api/live":
                    self.assertTrue(
                        response.getheader("Content-Type").startswith(
                            "text/event-stream"
                        )
                    )
                    self.assertEqual(response.readline(), b": ping\n")
                    self.assertEqual(response.readline(), b"\n")
            finally:
                conn.close()
        self.owner.call("POST", "login", None, (400, 415))
        self.owner.call(
            "POST", "posts", dict(self.body, content="X" * 30000), (400, 413)
        )

    def test_reply_limit(self):
        path = self.create()
        for _ in range(199):
            self.owner.call("POST", path + "/comments", dict(content="Deneme"), 201)

        def finish(client):
            return client.call(
                "POST", path + "/comments", dict(content="Son yanıt"), (201, 422)
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(finish, (self.owner, self.other)))
        self.assertEqual(sum(x.get("state") == "published" for x in results), 1)
        self.assertEqual(self.owner.get(path)["comments_count"], 200)

    def test_invalid_changes(self):
        a, b = self.owner, self.other
        path = self.create()
        cid = b.call("POST", path + "/comments", dict(content="Yanıt"), 201)["id"]
        cpath = f"comments/{cid}"
        b.call("PUT", cpath, {}, (404, 405))
        self.assertEqual(a.get(path)["comments_count"], 1)
        for val in [False, 0, "1", []]:
            a.call(
                "POST", path + "/comments", dict(parent_id=val, content="Yanıt"), 422
            )
        b.call("PUT", path + "/vote", dict(value=True), 422)
        a.call("PUT", path + "/save", dict(on="false"), 422)
        a.call("PUT", cpath + "/like", dict(on=1), 422)
        a.call("GET", "posts", None, 422, offset="geçersiz")
        a.call("POST", path + "/comments", dict(content="Yanıt", parent_id=cid), 201)
        b.call("DELETE", cpath)
        a.call("PUT", path + "/solution", dict(comment_id=cid), 422)
        a.call("PUT", cpath + "/like", dict(on=True), 422)

    def test_account(self):
        visitor = Client(self.owner.port)
        visitor.call("POST", "posts", self.body, 401)
        visitor.call("POST", "register", dict(username="abc", password="123"), 422)
        user = dict(username="demo-user", password="testuserpass")
        self.assertEqual(
            visitor.call("POST", "register", user, (200, 201))["user"]["role"], "member"
        )
        self.assertEqual(visitor.get("session")["user"]["username"], "demo-user")
        old = visitor.cookie
        visitor.call("POST", "logout", {})
        visitor.cookie = old
        self.assertIsNone(visitor.get("session")["user"])
        self.assertEqual(
            visitor.call("POST", "login", user)["user"]["username"], "demo-user"
        )

    def test_authorization_edit_and_moderation(self):
        a, b = self.owner, self.other
        path = self.create()
        original = a.get(path)
        self.assertEqual(original["content"], self.body["content"])
        self.assertEqual(sorted(original["tags"]), ["dizi", "python"])
        self.assertTrue(original["is_owner"])
        self.assertFalse(b.get(path)["is_owner"])
        b.call("PATCH", path, self.body, 403)
        b.call("DELETE", path, None, 403)
        result = a.call("PATCH", path, dict(self.body, content="Sen aptalsın"), 422)
        self.assertEqual(result["state"], "blocked")
        self.assertEqual(a.get(path)["content"], self.body["content"])
        self.assertEqual(
            a.call("POST", path + "/comments", dict(content="Sen aptalsın"), 422)[
                "state"
            ],
            "blocked",
        )
        self.assertFalse(a.get(path)["comments"])
        a.call(
            "PATCH",
            path,
            dict(self.body, title="Zxqindeksdenemesi", tags=["sakiz"]),
            201,
        )
        self.assertTrue(a.get(path)["edited_at"])
        self.assertEqual(
            a.get("posts", q="Zxqindeksdenemesi", category_id=1, tag="sakiz")["total"],
            1,
        )
        self.assertEqual(a.get("posts", q="Zxqindeksdenemesi", tag="dizi")["total"], 0)
        a.call("DELETE", path)
        self.assertEqual(a.get("posts", q="Zxqindeksdenemesi")["total"], 0)

    def test_membership_and_profile(self):
        a, b = self.owner, self.other
        path = self.create()
        a.call("PUT", path + "/vote", dict(value=1), 403)
        for direction in [1, 1, -1, 0]:
            b.call("PUT", path + "/vote", dict(value=direction))
            post = b.get(path)
            self.assertEqual(
                (post["my_vote"], post["likes_count"], post["dislikes_count"]),
                (direction, int(direction == 1), int(direction == -1)),
            )
        for _ in range(2):
            b.call("PUT", path + "/save", dict(on=True))
        self.assertTrue(b.get(path)["saved"])
        self.assertNotIn("saved", a.get("users/defne"))
        self.assertEqual(len(b.get("users/defne")["saved"]), 1)
        b.call("PUT", path + "/save", dict(on=False))
        self.assertFalse(b.get(path)["saved"])
        before = b.get("users/defne")["solutions"]
        cid = b.call("POST", path + "/comments", dict(content="Örnek yanıt"), 201)["id"]
        cpath = f"comments/{cid}"
        a.call("PATCH", cpath, dict(content="değişiklik"), 403)
        a.call("DELETE", cpath, None, 403)
        b.call("PATCH", cpath, dict(content="Yeni yanıt"), 201)
        b.call("PUT", cpath + "/like", dict(on=True), 403)
        a.call("PUT", cpath + "/like", dict(on=True))
        a.call("PUT", cpath + "/like", dict(on=True))
        row = a.get(path)["comments"][0]
        self.assertEqual(row["likes_count"], 1)
        self.assertEqual(row["content"], "Yeni yanıt")
        self.assertTrue(row["edited_at"])
        b.call("PUT", path + "/solution", dict(comment_id=cid), 403)
        a.call("PUT", path + "/solution", dict(comment_id=cid))
        self.assertEqual(b.get("users/defne")["solutions"], before + 1)
        self.assertEqual(
            b.get("users/defne")["top_category"], a.get(path)["category_name"]
        )
        self.assertEqual(
            {badge["icon"] for badge in b.get("users/defne")["badges"]},
            {"orange", "reply", "check", "up"},
        )
        a.call("POST", "posts/1/comments", dict(content="Çapraz", parent_id=cid), 422)
        extra = self.create()
        a.call("PUT", extra + "/solution", dict(comment_id=cid), 422)
        reply = a.call(
            "POST", path + "/comments", dict(content="Teşekkürler", parent_id=cid), 201
        )["id"]
        b.call("DELETE", cpath)
        post = a.get(path)
        self.assertTrue(post["comments"][0]["deleted"])
        self.assertNotIn("Yeni yanıt", post["comments"][0]["content"])
        self.assertIsNone(post["solution_id"])
        count = a.get("users/moderator")["solutions"]
        a.call("PUT", path + "/solution", dict(comment_id=reply))
        self.assertEqual(a.get("users/moderator")["solutions"], count)
        a.call("DELETE", f"comments/{reply}")
        self.assertNotIn(reply, [x["id"] for x in a.get(path)["comments"]])

    def test_depth_50_and_active_order(self):
        pid, leaf = deep_chain(self.owner)
        path = f"posts/{pid}"
        self.assertEqual(self.owner.get(path)["comments"][-1]["id"], leaf)
        self.other.call("POST", "posts/1/comments", dict(content="Son yanıt"), 201)
        self.assertEqual(self.owner.get("posts", sort="active")["items"][0]["id"], 1)
        self.assertEqual(self.owner.get("posts", sort="new")["items"][0]["id"], pid)
        self.other.call("PUT", path + "/save", dict(on=True))
        self.other.call("PUT", f"comments/{leaf}/like", dict(on=True))
        self.owner.call("PUT", path + "/solution", dict(comment_id=leaf))
        self.owner.call("DELETE", path)
        self.other.call("GET", path, None, 404)
        self.assertEqual(self.other.get("users/defne")["saved"], [])


if __name__ == "__main__":
    unittest.main()
