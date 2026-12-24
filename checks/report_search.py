"""Run written-before-search cases on a fresh, 120-topic offline demo."""
import csv
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checks.verify import Client, server

CASES = ROOT / "checks" / "data" / "search_cases_c_120.tsv"
METHODS = ("november", "word", "part")


def main():
    with CASES.open(encoding="utf-8", newline="") as src:
        cases = list(csv.DictReader(src, delimiter="\t"))
    rows = []
    with server(wide_demo=True) as port:
        client = Client(port)
        total = client.get("posts")["total"]
        assert total == 120
        for case in cases:
            query = case["query"]
            targets = [int(x) for x in (case["targets"] or "").split(",") if x.strip()]
            methods = client.get("lab", q=query)["methods"]
            assert tuple(m["key"] for m in methods[:3]) == METHODS
            assert "ids" not in methods[3]
            top3 = {m["key"]: m["ids"][:3] for m in methods[:3]}
            feed = [p["id"] for p in client.get("posts", q=query, sort="relevance")["items"][:3]]
            assert feed == top3["part"], (case["id"], feed, top3["part"])
            suggestions = [p["id"] for p in client.get("suggestions", q=query)]
            rows.append({"id": case["id"], "query": query, "targets": targets,
                         "top3": top3, "suggestions": suggestions})
    positives = [row for row in rows if row["targets"]]
    negatives = [row for row in rows if not row["targets"]]
    assert len(positives) == 18 and len(negatives) == 4
    summary = {}
    for method in METHODS:
        summary[method] = {
            f"hit_at_{k}": sum(bool(set(r["targets"]) & set(r["top3"][method][:k]))
                              for r in positives)
            for k in (1, 3)
        }
    result = {"topic_count": total, "cases_sha256": hashlib.sha256(CASES.read_bytes()).hexdigest(),
              "positive_count": len(positives), "negative_count": len(negatives),
              "summary": summary,
              "empty_suggestion_count": sum(not r["suggestions"] for r in negatives),
              "rows": rows}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
