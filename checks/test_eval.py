"""Etiket dosyaları, değerlendirme betikleri ve kayıtlı ham çıktıların tutarlılığı."""

import json
import unittest
from pathlib import Path

from checks import additional_search as search_eval
from checks import moderation_eval as ev

DATA = Path(__file__).resolve().parent / "data"
RESULTS = Path(__file__).resolve().parent / "results"


class Labels(unittest.TestCase):
    def test_test_set_is_balanced_and_separate_from_dev(self):
        labels = json.loads((DATA / "moderation_labels.json").read_text(encoding="utf-8"))["labels"]
        dev = json.loads((DATA / "moderation_dev.json").read_text(encoding="utf-8"))["items"]
        self.assertGreaterEqual(len(labels), 60)
        counts = {c: sum(x["label"] == c for x in labels) for c in ev.CLASSES}
        self.assertEqual(len(set(counts.values())), 1, counts)
        self.assertEqual(len({x["id"] for x in labels}), len(labels))
        self.assertFalse({x["text"] for x in labels} & {x["text"] for x in dev})

    def test_search_judgments_cover_every_query(self):
        set_a, set_b, judged = search_eval.load_sets()
        self.assertGreaterEqual(len(set_b), 40)
        self.assertEqual(set(judged["relevant"]), {q["id"] for q in set_b})
        topics = {t for ids in judged["relevant"].values() for t in ids}
        self.assertTrue(topics <= set(range(1, 25)))


class Arithmetic(unittest.TestCase):
    def row(self, label, local, gem=None, cause="timeout"):
        return {
            "id": "x", "label": label, "local_decision": local, "local_ms": 0.1,
            "gemini_decision": gem, "gemini_cause": None if gem else cause,
            "gemini_attempts": 1, "gemini_ms": 100, "probe_decision": gem,
            "probe_cause": None if gem else cause, "probe_ms": 100,
            "combined_decision": gem or local,
            "combined_method": "gemini" if gem else "local", "combined_ms": 100,
        }

    def test_matrix_precision_recall_and_unanswered(self):
        rows = [
            self.row("block", "block", "block"),
            self.row("block", "review", None),
            self.row("publish", "publish", "block"),
            self.row("review", "publish", "review"),
        ]
        s = ev.summarize(rows, True)
        self.assertEqual(s["gemini"]["matrix"]["block"]["none"], 1)
        self.assertEqual(s["gemini"]["scores"]["block_precision"], 0.5)
        self.assertEqual(s["gemini"]["scores"]["block_recall"], 0.5)
        self.assertEqual(s["gemini"]["scores"]["block_recall_answered_only"], 1.0)
        self.assertEqual(s["gemini"]["unanswered_causes"], {"timeout": 1})
        self.assertEqual(s["combined"]["matrix"]["block"]["review"], 1)
        self.assertEqual(s["combined"]["served_by_local"], 1)

    def test_skipped_without_gemini(self):
        s = ev.summarize([self.row("block", "block")], False)
        self.assertEqual((s["gemini"], s["combined"]), ("SKIPPED", "SKIPPED"))

    def test_search_score(self):
        row = lambda rid, rel, ranks: {  # noqa: E731
            "id": rid, "relevant": rel,
            "top5": {m: [1] for m in search_eval.METHODS},
            "n_results": {m: 1 for m in search_eval.METHODS},
            "rank": {m: ranks for m in search_eval.METHODS},
        }
        rows = [row("a", [1], 1), row("b", [1], 3), row("c", [1], None), row("d", [], None)]
        s = search_eval.score(rows, "word")
        self.assertEqual((s["n"], s["hit1"], s["hit3"], s["mrr"]), (3, 1, 2, 0.444))
        self.assertEqual(s["no_answer_nonempty"], 1)


class StoredOutputs(unittest.TestCase):
    """Rapora giren her sayı, kayıtlı ham satırlardan yeniden üretilebilmeli."""

    def test_moderation_summary_matches_rows(self):
        files = sorted(RESULTS.glob("moderation_*.json"))
        self.assertTrue(files)
        for path in files:
            data = json.loads(path.read_text(encoding="utf-8"))
            ran = data["gemini"]["status"] == "RAN"
            rows = [{k: v for k, v in r.items() if k != "text"} for r in data["rows"]]
            self.assertEqual(ev.summarize(rows, ran), data["summary"], path.name)
            self.assertFalse(data["labels"]["uncommitted_changes"], path.name)

    def test_search_summary_matches_rows(self):
        for path in sorted(RESULTS.glob("search_20*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            for name in ("A", "B"):
                rows = data["rows"][name]
                for m in search_eval.METHODS:
                    self.assertEqual(search_eval.score(rows, m), data["summary"][name][m], path.name)


if __name__ == "__main__":
    unittest.main()
