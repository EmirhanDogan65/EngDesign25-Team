"""Run the report checks with a fresh, offline demo database."""
import csv
import http.client
import json
import os
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checks.verify import Client, server
from forum import moderation


def search_results(client):
    rows = []
    with (ROOT / "checks/queries.tsv").open(encoding="utf-8") as file:
        for query, expected_id in csv.reader(file, delimiter="\t"):
            target = int(expected_id)
            result = client.get("lab", q=query)
            assert result["target"]["id"] == target
            methods = result["methods"]
            assert [m["key"] for m in methods] == ["november", "word", "part", "semantic"]
            assert "ids" not in methods[-1]
            rows.append({"query": query, "target": target,
                         "top3": [m["ids"][:3] for m in methods[:3]]})
    assert len(rows) == 20
    return {
        "hits": [sum(r["target"] in r["top3"][i] for r in rows) for i in range(3)],
        "rows": rows,
    }


def moderation_results():
    rows = []
    with (ROOT / "checks/moderation_cases.tsv").open(encoding="utf-8") as file:
        for row in csv.DictReader(file, delimiter="\t"):
            actual, _, method, _ = moderation.assess(row["text"])
            assert method == "local"
            rows.append({key: row[key] for key in ("id", "expected")} | {"actual": actual})
    assert len(rows) == 15
    return rows


def check_workflows(port, client):
    data = client.get("posts")
    total = data["total"]
    items = [item for start in range(0, total, 12)
             for item in client.get("posts", offset=start)["items"]]
    assert len(items) == len({item["id"] for item in items}) == total == 120
    side = client.get("sidebar")
    categories = side["categories"]
    assert len(categories) == 5 and sum(row["count"] for row in categories) == 120
    query = "veritabanı kilitlenmesi"
    suggestion = client.get("suggestions", q=query)[0]
    assert suggestion["id"] == 7 and suggestion["solution_id"]
    example = client.get("posts/7")
    chosen = next(x for x in example["comments"] if x["id"] == example["solution_id"])
    baseline_comments = sum(item["comments_count"] for item in items)
    baseline_solutions = sum(bool(item["solution_id"]) for item in items)
    student, reviewer = Client(port), Client(port)
    student.login("defne")
    reviewer.login("moderator")

    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=6)
    connection.request("GET", "/api/live?post_id=7", headers={"Cookie": reviewer.cookie})
    stream = connection.getresponse()
    try:
        assert stream.status == 200
        marker = "Sunum için bağlantıyı kapatıp sonucu yeniden denedim."
        reply = student.call("POST", "posts/7/comments", {"content": marker}, 201)
        assert reply["state"] == "published"
        while True:
            line = stream.readline()
            assert line, "Live stream ended before the reply event"
            if line.startswith(b"data: "):
                event = json.loads(line[6:])
                if event["type"] == "reply.created":
                    assert event["post_id"] == 7 and event["comment_id"] == reply["id"]
                    break
    finally:
        connection.close()
    block = student.call("POST", "posts/7/comments", {"content": "Sen aptalsın"}, 422)
    assert block["state"] == "blocked"
    item_id = block["item_id"]
    student.call("POST", f"moderation/{item_id}/appeal", {}, 200)
    desk = reviewer.get("moderation")
    if not any(row["id"] == item_id and row["source"] == "appeal" for row in desk["items"]):
        raise AssertionError("Appeal was not in the moderator queue")
    reviewer.call("PUT", f"moderation/{item_id}", {"decision": "remove"})
    assert all(row["id"] != item_id for row in reviewer.get("moderation")["items"])
    return {
        "topics": total, "replies": baseline_comments, "accepted_answers": baseline_solutions,
        "categories": categories, "unanswered": [item["title"] for item in side["unanswered"]],
        "sample_topics": [{"title": item["title"], "category": item["category_name"],
                           "replies": item["comments_count"]} for item in data["items"][:4]],
        "suggestion": {"query": query, "topic": suggestion["title"], "target": 7,
                       "solution": chosen["content"]},
        "live": {"event": event["type"], "topic_id": event["post_id"], "reply": marker},
        "appeal": {"steps": ["Local block", "Author appeal", "Moderator review", "Removed from queue"]},
    }


def main():
    os.environ["GEMINI_API_KEY"] = ""
    with server() as port:
        baseline = search_results(Client(port))
    with server(wide_demo=True) as port:
        client = Client(port)
        demo = search_results(client)
        state = check_workflows(port, client)
    result = {"search_24": baseline, "search_120": demo,
              "moderation": moderation_results(), "demo": state}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
