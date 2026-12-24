"""Tur 2 • Arama katmanları ve karar kaydı. Testler gerçek servise bağlanmaz."""

import os
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from forum import accounts, db, gemini, live, moderation, search, topics


class Layers(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = patch.object(db, "DB_PATH", Path(tmp.name) / "forum.db")
        path.start()
        self.addCleanup(path.stop)
        db.init_db()
        self.c = db.connect()
        self.addCleanup(self.c.close)
        self.addCleanup(live.reset)
        live.reset()

    def test_legacy_moderator_login_and_profile(self):
        old = {"username": "moderator", "password": accounts.DEMO_PASSWORD}
        login = accounts.login(self.c, old)["user"]
        self.assertEqual((login["username"], login["role"]), ("muhittin", "moderator"))
        self.assertEqual(accounts.profile(self.c, "moderator")["username"], "muhittin")
        # A real legacy account always takes priority, with its own permissions.
        self.c.execute("UPDATE users SET username='moderator' WHERE username='defne'")
        login = accounts.login(self.c, old)["user"]
        self.assertEqual((login["username"], login["role"]), ("moderator", "member"))

    def test_stable_similarity_at_calibration_boundary(self):
        self.assertEqual(search.similarity([1., 1e-17, -1.], [1., 1., 1.]), 1e-17)
        with patch.dict(os.environ, GEMINI_API_KEY="mock"), patch.object(
            gemini, "embed", side_effect=AssertionError("unexpected API request")
        ):
            search.initialize_embeddings()
            self.assertFalse(search.rank(self.c, "kayıp cüzdan", suggest=True))

    @patch.dict(os.environ, GEMINI_API_KEY="")
    def test_filter_and_offline(self):
        c = self.c
        with patch.object(gemini.urllib.request, "urlopen") as api:
            self.assertEqual(
                search.rank(c, "veritabanı kilitlenmesi", suggest=True)[0], 7
            )
            self.assertFalse(search.rank(c, "hava durumu", suggest=True))
            self.assertIn(5, search.rank(c, "robo"))
            self.assertTrue(search.by_word(c, "robo zzzyyyxxxxqw"))
            self.assertFalse(search.rank(c, "robo zzzyyyxxxxqw", suggest=True))
            self.assertTrue(search.rank(c, "robo zzzyyyxxxxqw"))
            self.assertEqual(search.merge([1, 2], [2, 1]), [2, 1])
            self.assertIsNone(search.lab(c, "robo zzzyyyxxxxqw")["target"])
            api.assert_not_called()

    @patch.dict(os.environ, GEMINI_API_KEY="mock")
    def test_cache_and_stale_vectors(self):
        c = self.c
        query = "qzxqzxqzxqzx"
        search.initialize_embeddings()
        self.assertEqual(c.execute("SELECT count(*) FROM embeddings").fetchone()[0], 24)
        title, body, tags = search._post_text(c, 7)
        v = search._demo_vector(f"title: {title} | text: {tags} {body}")
        with patch.object(gemini, "embed", side_effect=[None, v]) as embed:
            self.assertFalse(search.rank(c, query, suggest=True))
            self.assertEqual(search.rank(c, query, suggest=True)[0], 7)
            self.assertEqual(search.rank(c, query, suggest=True)[0], 7)
            self.assertEqual(embed.call_count, 2)
            self.assertEqual(
                embed.call_args.args[0], "task: search result | query: " + query
            )
            c.execute("UPDATE posts SET content='Yeni sürüm' WHERE id=7")
            self.assertNotIn(7, search.rank(c, query, suggest=True))
            c.rollback()
        with patch.dict(os.environ, GEMINI_API_KEY=""):
            self.assertFalse(search.rank(c, query, suggest=True))

    @patch.dict(os.environ, GEMINI_API_KEY="mock")
    def test_control_queries_and_lab_consistency(self):
        search.initialize_embeddings()
        controls = json.loads(
            Path(__file__).with_name("semantic_threshold.json").read_text(encoding="utf-8")
        )
        incorrect = []
        with patch.object(gemini, "embed", return_value=None) as outbound:
            for row in controls["controls"]:
                q = row["query"]
                listed = search.rank(self.c, q)
                methods = search.lab(self.c, q)["methods"]
                self.assertEqual(len(methods), 4)
                self.assertEqual(methods[-1]["ids"], listed, q)
                if search.rank(self.c, q, suggest=True):
                    incorrect.append(q)
            outbound.assert_not_called()
        self.assertEqual(len(incorrect), controls["false_suggestions"], incorrect)
        self.assertLessEqual(len(incorrect), 1)

    @patch.dict(os.environ, GEMINI_API_KEY="mock")
    def test_no_network_for_results(self):
        with patch.object(gemini, "embed", return_value=None) as send:
            report = search.results(self.c)
            send.assert_not_called()
            self.assertIsNone(report["sets"][0]["scores"][-1]["hits"])

    @patch.dict(os.environ, GEMINI_API_KEY="")
    def test_closed_payload_and_rollback(self):
        c = self.c
        author = c.execute("SELECT id FROM users WHERE username='defne'").fetchone()[0]
        mod = c.execute("SELECT id FROM users WHERE role='moderator'").fetchone()[0]
        form = dict(
            title="Onay izleme", content="Z" * 125, category_id=1, tags=["kontrol"]
        )
        answer = dict(
            decision="review", reason="Sınırda", cause=None, attempts=1, ms=1
        )
        with patch.object(gemini, "decide_ex", return_value=answer):
            with c:
                self.assertEqual(
                    topics.create_post(c, author, form)["state"], "pending"
                )
        item = moderation.desk(c, mod)["items"][0]
        with patch.object(live, "_publish") as publish:
            live.reset()
            moderation.decide(c, mod, item["id"], dict(decision="publish"))
            publish.assert_not_called()
            c.rollback()
            live.reset()
            live.flush()
            publish.assert_not_called()
        self.assertEqual(len(moderation.desk(c, mod)["items"]), 1)
        self.assertEqual(c.execute("SELECT count(*) FROM posts").fetchone()[0], 24)
        with c:
            moderation.decide(c, mod, item["id"], dict(decision="publish"))
        closed = c.execute(
            "SELECT state,payload,decided_by,decided_at FROM moderation_items WHERE id=?",
            (item["id"],),
        ).fetchone()
        self.assertEqual(tuple(closed)[:3], ("closed", None, mod))
        self.assertTrue(closed["decided_at"])
        self.assertLessEqual(
            c.execute("SELECT max(length(excerpt)) FROM moderation_log").fetchone()[0],
            40,
        )
