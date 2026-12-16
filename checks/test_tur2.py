"""Tur 2 • gerçek HTTP, geçici veri ve yalnızca test sürecinde sahte review kararı."""

import http.client
import json
import unittest

from checks.verify import Client, server


class Tur2(unittest.TestCase):
    def setUp(self):
        runner = server(simulated_review=True)
        self.port = runner.__enter__()
        self.addCleanup(runner.__exit__, None, None, None)
        self.mod, self.author, self.reader = [Client(self.port) for _ in range(3)]
        self.mod.login("moderator")
        self.author.login("defne")
        self.reader.login("selin")
        self.body = dict(
            title="Zamanlayıcıda sıra",
            content="Gecikme süresini nerede ölçmeliyim?",
            tags=["zamanlama"],
            category_id=1,
        )

    def item(self):
        queue = self.mod.get("moderation")["items"]
        self.assertEqual(len(queue), 1)
        return queue[0]

    def decide(self, record, action="publish"):
        return self.mod.call("PUT", f"moderation/{record['id']}", dict(decision=action))

    def post(self):
        pid = self.author.call("POST", "posts", self.body, 201)["id"]
        return f"posts/{pid}"

    def test_pending_and_edits(self):
        self.reader.call("GET", "moderation", None, 403)
        phrase = "İncelemeÖrneği Benzersizbekleyen"
        draft = dict(self.body, title=phrase)
        self.assertEqual(
            self.author.call("POST", "posts", draft, 202)["state"], "pending"
        )
        self.assertEqual(self.reader.get("posts")["total"], 24)
        self.assertEqual(self.reader.get("posts", q="Benzersizbekleyen")["total"], 0)
        self.assertEqual(self.reader.get("suggestions", q="Benzersizbekleyen"), [])
        self.assertFalse(self.author.get("users/defne")["questions"])
        self.assertNotIn(phrase, str(self.reader.get("sidebar")))
        item = self.item()
        self.assertEqual(item["source"], "model")
        self.assertIn(phrase, item["content"])
        self.assertIn(draft["content"], item["content"])
        url = "moderation/" + str(item["id"])
        self.reader.call("PUT", url, dict(decision="publish"), 403)
        self.mod.call("PUT", url, dict(decision="bad"), 422)
        self.decide(item)
        self.mod.call("PUT", url, dict(decision="publish"), (409, 422))
        rows = self.reader.get("posts", q="Benzersizbekleyen")["items"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["author_username"], "defne")
        path = f"posts/{rows[0]['id']}"
        self.assertTrue(self.author.get(path)["is_owner"])
        self.assertEqual(self.author.get("notifications")[0]["post_id"], rows[0]["id"])
        self.assertFalse(self.reader.get("notifications"))
        edit = dict(draft, title="İncelemeÖrneği Yenitaslak", tags=["taslaketiketi"])
        self.author.call("PATCH", path, edit, 202)
        self.assertEqual(self.reader.get(path)["title"], phrase)
        self.assertEqual(self.reader.get("posts", q="taslaketiketi")["total"], 0)
        self.decide(self.item(), "remove")
        self.assertEqual(self.reader.get(path)["title"], phrase)
        self.author.call("PATCH", path, edit, 202)
        self.decide(self.item())
        self.assertEqual(self.reader.get("posts", q="taslaketiketi")["total"], 1)
        self.assertEqual(self.reader.get("posts", q="Benzersizbekleyen")["total"], 0)
        self.assertFalse(self.mod.get("moderation")["items"])

    def test_reviewed_nested_reply(self):
        path = self.post()
        a, b = self.author, self.reader
        parent = a.call("POST", path + "/comments", dict(content="Bir ayrıntı"), 201)[
            "id"
        ]
        draft = dict(content="İncelemeÖrneği yanıt", parent_id=parent)
        b.call("POST", path + "/comments", draft, 202)
        self.assertEqual(a.get(path)["comments_count"], 1)
        self.assertFalse(a.get("users/selin")["answers"])
        self.assertFalse(a.get("notifications"))
        self.decide(self.item())
        reply = b.get(path)["comments"][-1]
        self.assertTrue(reply["is_mine"])
        self.assertEqual((reply["depth"], reply["parent_id"]), (1, parent))
        self.assertEqual(len(a.get("notifications")), 1)
        b.call(
            "PATCH",
            f"comments/{reply['id']}",
            dict(content="İncelemeÖrneği yeni yanıt"),
            202,
        )
        self.assertEqual(a.get(path)["comments"][-1]["content"], draft["content"])
        self.decide(self.item())
        self.assertEqual(
            a.get(path)["comments"][-1]["content"], "İncelemeÖrneği yeni yanıt"
        )

    def test_block_appeal_and_self_moderation(self):
        path = self.post()
        blocked = self.reader.call(
            "POST", path + "/comments", dict(content="Sen aptalsın"), 422
        )
        self.assertFalse(self.mod.get("moderation")["items"])
        appeal = f"moderation/{blocked['item_id']}/appeal"
        self.author.call("POST", appeal, {}, 403)
        self.reader.call("POST", appeal, {})
        item = self.item()
        self.assertEqual(item["source"], "appeal")
        self.reader.call("POST", appeal, {}, (403, 409, 422))
        self.decide(item, "remove")
        self.reader.call("POST", appeal, {}, (403, 409, 422))
        self.assertFalse(self.author.get(path)["comments"])
        self.assertFalse(self.reader.get("notifications")[0]["read"])
        self.reader.call("PUT", "notifications/read", {})
        self.assertTrue(self.reader.get("notifications")[0]["read"])
        self.mod.call(
            "POST", path + "/comments", dict(content="İncelemeÖrneği yanıt"), 202
        )
        item = self.item()
        self.assertTrue(item["is_mine"])
        self.mod.call("PUT", f"moderation/{item['id']}", dict(decision="remove"), 403)

    def test_report_dedup_and_remove(self):
        path = self.post()
        report = dict(
            kind="post", id=int(path.split("/")[1]), reason="Reklam veya spam"
        )
        self.reader.call("POST", "reports", report)
        self.mod.call("POST", "reports", report, (200, 409))
        item = self.item()
        self.assertEqual(item["source"], "report")
        self.assertEqual(item["author_name"], "Defne")
        self.assertIn(self.body["content"], item["content"])
        self.decide(item, "remove")
        self.reader.call("GET", path, None, 404)
        self.assertTrue(self.author.get("notifications"))
        self.assertFalse(self.reader.get("notifications"))

    def test_helped_and_lab(self):
        query = "veritabanı kilitlenmesi"
        self.assertEqual(self.author.get("suggestions", q=query)[0]["id"], 7)
        self.assertEqual(self.author.get("suggestions", q="hava durumu"), [])
        results = self.reader.get("lab/results")
        self.assertIn("bekliyor", str(results["sets"][1]).lower())
        self.assertEqual(results["prevented"], 0)
        url = "posts/7/helped"
        Client(self.port).call("POST", url, dict(q=query), 401)
        self.author.call("POST", url, dict(q=""), 422)
        self.author.call("POST", self.post() + "/helped", dict(q=query), 422)
        for _ in range(2):
            self.assertTrue(self.author.call("POST", url, dict(q=query))["ok"])
        self.reader.call("POST", url, dict(q=query))
        self.assertEqual(self.mod.get("lab/results")["prevented"], 2)

    def stream(self, viewer, path):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=4)
        self.addCleanup(conn.close)
        conn.request(
            "GET",
            "/api/live?post_id=" + path.split("/")[-1],
            headers={"Cookie": viewer.cookie},
        )
        response = conn.getresponse()
        self.addCleanup(response.close)
        self.assertEqual(response.status, 200)
        self.assertEqual(response.readline(), b": ping\n")
        return response

    def through(self, response, kind):
        events = []
        for _ in range(100):
            line = response.readline()
            if not line:
                break
            if line.startswith(b"data:"):
                event = json.loads(line[5:])
                events.append(event)
                if event["type"] == kind:
                    return events
        self.fail("Eksik canlı olay " + kind)

    def test_stream_audiences_and_commit(self):
        path = self.post()
        author = self.stream(self.author, path)
        observer = self.stream(self.reader, "posts/7")
        mod = self.stream(self.mod, path)
        self.reader.call(
            "POST", path + "/comments", dict(content="İncelemeÖrneği denetim"), 202
        )
        self.assertEqual(self.through(mod, "desk.count")[-1]["count"], 1)
        reply = self.reader.call(
            "POST", path + "/comments", dict(content="Herkese açık"), 201
        )
        seen = self.through(author, "notification")
        self.assertEqual(len(self.author.get(path)["comments"]), 1)
        self.assertNotIn("desk.count", [event["type"] for event in seen])
        self.assertNotIn("İncelemeÖrneği", str(seen))
        self.author.call("PUT", path + "/solution", dict(comment_id=reply["id"]))
        self.assertEqual(
            self.through(author, "post.changed")[-1]["post_id"], int(path.split("/")[1])
        )
        messages = self.through(observer, "notification")
        self.assertNotIn("post.changed", [event["type"] for event in messages])
        self.assertNotIn("desk.count", [event["type"] for event in messages])
        self.assertEqual(
            [
                event["comment_id"]
                for event in messages
                if event["type"] == "reply.created"
            ],
            [reply["id"]],
        )
        self.assertEqual(
            messages[-1]["item"]["id"], self.reader.get("notifications")[0]["id"]
        )
        self.assertNotEqual(messages[-1]["item"]["id"], seen[-1]["item"]["id"])
