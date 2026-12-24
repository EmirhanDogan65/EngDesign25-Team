"""Tur 4 sözleşme testleri: gerçek HTTP, geçici veri, anahtarsız sunucu (yerel filtre).

Kesin durum kodları denetlenir; (403, 409) gibi gevşek kabuller kullanılmaz.
"""

import unittest

from checks.verify import Client, server

BLOCKED = "Sen aptalsın"
QUOTED = "'Salak' kelimesi neden yasak?"  # yerel filtre: review


class Contract(unittest.TestCase):
    def setUp(self):
        runner = server()
        self.port = runner.__enter__()
        self.addCleanup(runner.__exit__, None, None, None)
        self.mod, self.author, self.reader = [Client(self.port) for _ in range(3)]
        self.mod.login("muhittin")
        self.author.login("defne")
        self.reader.login("selin")
        self.body = dict(
            title="Sözleşme konusu",
            content="Gecikme süresini nerede ölçmeliyim?",
            tags=["zamanlama"],
            category_id=1,
        )

    def post(self, client=None, **fields):
        client = client or self.author
        return "posts/" + str(
            client.call("POST", "posts", dict(self.body, **fields), 201)["id"]
        )

    # --- moderasyon karar sözleşmesi ---------------------------------------

    def test_three_outcomes_over_http(self):
        path = self.post()
        ok = self.reader.call("POST", path + "/comments", dict(content="Berbat ama düzeltilir"), 201)
        self.assertEqual(ok["state"], "published")
        review = self.reader.call("POST", path + "/comments", dict(content=QUOTED), 202)
        self.assertEqual(review["state"], "pending")
        blocked = self.reader.call("POST", path + "/comments", dict(content=BLOCKED), 422)
        self.assertEqual(blocked["state"], "blocked")
        self.assertIn("item_id", blocked)
        # Yalnız yayımlanan görünür; bekleyen moderatör masasındadır.
        self.assertEqual(len(self.reader.get(path)["comments"]), 1)
        self.assertEqual(len(self.mod.get("moderation")["items"]), 1)

    def test_log_records_why_gemini_was_not_used(self):
        path = self.post()
        self.reader.call("POST", path + "/comments", dict(content=BLOCKED), 422)
        log = self.mod.get("moderation")["log"]
        self.assertEqual(log[0]["method"], "local")
        self.assertEqual(log[0]["cause"], "no_key")

    # --- itiraz akışı --------------------------------------------------------

    def blocked_item(self):
        path = self.post()
        blocked = self.reader.call("POST", path + "/comments", dict(content=BLOCKED), 422)
        return path, f"moderation/{blocked['item_id']}/appeal"

    def test_appeal_of_someone_elses_post_is_403(self):
        _, appeal = self.blocked_item()
        self.author.call("POST", appeal, {}, 403)
        self.mod.call("POST", appeal, {}, 403)
        self.assertFalse(self.mod.get("moderation")["items"])

    def test_double_appeal_is_409(self):
        _, appeal = self.blocked_item()
        self.reader.call("POST", appeal, {}, 200)
        self.assertEqual(len(self.mod.get("moderation")["items"]), 1)
        self.reader.call("POST", appeal, {}, 409)
        item = self.mod.get("moderation")["items"][0]
        self.mod.call("PUT", f"moderation/{item['id']}", dict(decision="remove"), 200)
        self.reader.call("POST", appeal, {}, 409)  # karardan sonra da tek hak

    def test_appeal_of_unknown_item_is_404(self):
        self.reader.call("POST", "moderation/99999/appeal", {}, 404)

    # --- kabul edilen yanıt ----------------------------------------------------

    def test_accepted_answer_rules(self):
        first, second = self.post(), self.post(title="Başka konu")
        reply = self.reader.call("POST", first + "/comments", dict(content="Çözüm"), 201)["id"]
        other = self.reader.call("POST", second + "/comments", dict(content="Başka"), 201)["id"]
        self.author.call("PUT", first + "/solution", dict(comment_id=other), 422)  # başka konunun yanıtı
        self.reader.call("PUT", first + "/solution", dict(comment_id=reply), 403)  # konu sahibi değil
        self.author.call("PUT", first + "/solution", dict(comment_id=99999), 422)
        self.author.call("PUT", first + "/solution", dict(comment_id=reply), 200)
        self.assertEqual(self.reader.get(first)["solution_id"], reply)

    # --- sınırlar --------------------------------------------------------------

    def test_200_reply_limit(self):
        path = self.post()
        for n in range(200):
            self.reader.call("POST", path + "/comments", dict(content=f"Yanıt {n}"), 201)
        self.reader.call("POST", path + "/comments", dict(content="Fazla"), 422)
        self.assertEqual(self.reader.get(path)["comments_count"], 200)

    def test_reply_depth_limit(self):
        path = self.post()
        parent = None
        for depth in range(51):  # derinlik 0..50 serbest
            result = self.reader.call(
                "POST", path + "/comments", dict(parent_id=parent, content=f"Düzey {depth}"), 201
            )
            parent = result["id"]
        self.reader.call("POST", path + "/comments", dict(parent_id=parent, content="Çok derin"), 422)
        self.assertEqual(max(c["depth"] for c in self.reader.get(path)["comments"]), 50)


if __name__ == "__main__":
    unittest.main()
