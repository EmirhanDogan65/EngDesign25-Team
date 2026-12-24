"""Check the Gemini response contract and moderator queue without network calls."""
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from checks.verify import Client, server
from forum import gemini, moderation

REVIEW_TEXT = "İncelemeÖrneği: Bu ifadeyi bir alıntı olarak paylaşıyorum."


def assess_from_model_response(response=None, error=None):
    with patch.dict(os.environ, {"GEMINI_API_KEY": "local-test-key"}):
        with patch.object(gemini, "_request", return_value=response, side_effect=error):
            return moderation.assess("Örnek bir Türkçe yorum.")[:3]


def run():
    cases = []
    for expected in ("publish", "block", "review"):
        response = {"candidates": [{"content": {"parts": [
            {"text": json.dumps({"decision": expected, "reason": "Kontrollü örnek."})}
        ]}}]}
        result, _, method = assess_from_model_response(response)
        assert (result, method) == (expected, "gemini")
        cases.append({"case": f"valid_{expected}", "decision": result, "method": method})
    for name, result in (
        ("malformed_response", assess_from_model_response({"unexpected": []})),
        ("unavailable_service", assess_from_model_response(error=TimeoutError("simulated"))),
    ):
        decision, _, method = result
        assert (decision, method) == ("publish", "local")
        cases.append({"case": name, "decision": decision, "method": method})
    with patch.dict(os.environ, {"GEMINI_API_KEY": ""}), patch.object(gemini, "_request") as request:
        decision, _, method, _ = moderation.assess("Sen aptalsın.")
        assert (decision, method) == ("block", "local")
        request.assert_not_called()
    cases.append({"case": "no_key", "decision": decision, "method": method})

    with server(simulated_review=True, wide_demo=True) as port:
        student, moderator = Client(port), Client(port)
        assert student.get("posts")["total"] == 120
        student.login("defne")
        moderator.login("moderator")
        result = student.call("POST", "posts/7/comments", {"content": REVIEW_TEXT}, 202)
        assert result["state"] == "pending"
        assert not any(c["content"] == REVIEW_TEXT for c in student.get("posts/7")["comments"])
        items = moderator.get("moderation")["items"]
        item = next(x for x in items if x["content"] == REVIEW_TEXT and x["source"] == "model")
        moderator.call("PUT", f"moderation/{item['id']}", {"decision": "publish"})
        assert any(c["content"] == REVIEW_TEXT for c in student.get("posts/7")["comments"])
        assert all(x["id"] != item["id"] for x in moderator.get("moderation")["items"])
    return {"model_calls": "simulated", "contract_cases": cases,
            "review_flow": "pending, hidden before moderator approval, visible after approval"}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, indent=2))
