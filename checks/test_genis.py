import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import genis_demo
from forum import db as forum_db


class GenisDemo(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.old_path = forum_db.DB_PATH
        forum_db.DB_PATH = Path(self.temp.name) / "temporary.db"
        forum_db.init_db()

    def tearDown(self):
        forum_db.DB_PATH = self.old_path
        self.temp.cleanup()

    def connection(self):
        return forum_db.connect()

    def test_seed_is_40_total_and_repeatable_without_reviving_deletions(self):
        c = self.connection()
        genis_demo._ensure_extras(c)
        self.assertEqual(c.execute("SELECT count(*) FROM posts").fetchone()[0], 40)
        extra_ids = [
            r[0] for r in c.execute("SELECT id FROM posts ORDER BY id DESC LIMIT 16")
        ]
        c.execute("DELETE FROM posts WHERE id=?", (extra_ids[0],))
        c.commit()
        genis_demo._ensure_extras(c)
        self.assertEqual(c.execute("SELECT count(*) FROM posts").fetchone()[0], 39)
        self.assertEqual(
            c.execute("SELECT count(*) FROM demo_seed_marker").fetchone()[0], 1
        )
        c.close()

    def test_content_spans_categories_tags_replies_and_solutions(self):
        c = self.connection()
        genis_demo._ensure_extras(c)
        self.assertEqual(
            c.execute(
                "SELECT count(DISTINCT category_id) FROM posts WHERE id>24"
            ).fetchone()[0],
            5,
        )
        self.assertGreater(
            c.execute("SELECT count(*) FROM post_tags WHERE post_id>24").fetchone()[0],
            16,
        )
        self.assertGreater(
            c.execute(
                "SELECT count(*) FROM comments WHERE post_id>24 AND parent_id IS NOT NULL"
            ).fetchone()[0],
            0,
        )
        self.assertGreater(
            c.execute("SELECT count(*) FROM solutions WHERE post_id>24").fetchone()[0],
            0,
        )
        self.assertGreater(
            c.execute(
                "SELECT count(*) FROM posts WHERE id>24 AND id NOT IN (SELECT post_id FROM comments)"
            ).fetchone()[0],
            0,
        )
        c.close()

    def test_failed_seed_rolls_back_every_added_row_and_marker(self):
        c = self.connection()
        original = genis_demo.DATA_FILE
        with tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as d:
            bad = Path(d) / "bad.json"
            data = json.loads(original.read_text(encoding="utf-8"))
            data[1]["category_id"] = 9999
            bad.write_text(json.dumps(data), encoding="utf-8")
            with patch.object(genis_demo, "DATA_FILE", bad):
                with self.assertRaises(Exception):
                    genis_demo._ensure_extras(c)
        self.assertEqual(c.execute("SELECT count(*) FROM posts").fetchone()[0], 24)
        self.assertEqual(
            c.execute("SELECT count(*) FROM demo_seed_marker").fetchone()[0], 0
        )
        c.close()


if __name__ == "__main__":
    unittest.main()
