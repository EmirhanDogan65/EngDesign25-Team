"""Tur 3 çevrimdışı kabul testleri; her HTTP senaryosu geçici DB kullanır."""

import http.client
import os
import threading
import unittest
from unittest.mock import patch

from checks.browser_launch import launch
from checks.verify import Client, server
from forum import gemini, moderation


class FinalChecks(unittest.TestCase):
    def setUp(self):
        runner = server()
        self.port = runner.__enter__()
        self.addCleanup(runner.__exit__, None, None, None)
        self.author = Client(self.port)
        self.author.login("defne")

    def post(self, title, content):
        return self.author.call(
            "POST",
            "posts",
            {"title": title, "content": content, "category_id": 1, "tags": ["test"]},
            201,
        )

    def test_two_simultaneous_writers_keep_both_records(self):
        barrier = threading.Barrier(2)
        results, errors = [], []

        def write(index):
            try:
                client = Client(self.port)
                client.login("defne" if index == 0 else "selin")
                barrier.wait(timeout=3)
                results.append(
                    client.call(
                        "POST",
                        "posts",
                        {
                            "title": f"Concurrent title {index}",
                            "content": f"Concurrent body {index}",
                            "category_id": 1,
                            "tags": ["parallel"],
                        },
                        201,
                    )["id"]
                )
            except Exception as exc:  # noqa: BLE001 - report only exception type.
                errors.append(type(exc).__name__)

        threads = [threading.Thread(target=write, args=(i,)) for i in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=8)
        self.assertFalse(errors, errors)
        self.assertEqual(len(set(results)), 2)
        titles = {
            row["title"]
            for row in self.author.get("posts", q="Concurrent title")["items"]
        }
        self.assertEqual(titles, {"Concurrent title 0", "Concurrent title 1"})

    def test_sse_disconnect_and_reconnect_receives_other_writer(self):
        def connect():
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=3)
            conn.request("GET", "/api/live?post_id=7")
            response = conn.getresponse()
            self.assertEqual(response.status, 200)
            self.assertEqual(
                response.getheader("Content-Type").split(";", 1)[0], "text/event-stream"
            )
            self.assertTrue(response.readline().startswith(b":"))
            return conn, response

        first, first_response = connect()
        first_response.close()
        first.close()
        second, response = connect()
        try:
            writer = Client(self.port)
            writer.login("selin")
            writer.call(
                "POST",
                "posts/7/comments",
                {
                    "content": "SSE reconnect event from another account",
                    "parent_id": None,
                },
                201,
            )
            lines = []
            for _ in range(12):
                line = response.readline()
                lines.append(line)
                if b"reply.created" in line:
                    break
            self.assertTrue(any(b"reply.created" in line for line in lines), lines)
            self.assertTrue(any(b"selin" in line for line in lines), lines)
        finally:
            response.close()
            second.close()

    def test_quota_429_uses_local_moderation_fallback(self):
        import urllib.error

        def quota(*_args, **_kwargs):
            raise urllib.error.HTTPError("https://invalid", 429, "quota", {}, None)

        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "test-only-key"}),
            patch.object(gemini, "BACKOFF", 0),
            patch.object(gemini, "_request", side_effect=quota) as request,
        ):
            clean = moderation.assess_ex("Bu algoritma berbat sonuç veriyor.")
            abusive = moderation.assess_ex("Sen aptalsın.")
        self.assertEqual((clean["decision"], clean["method"]), ("publish", "local"))
        self.assertEqual((abusive["decision"], abusive["method"]), ("block", "local"))
        self.assertEqual(abusive["cause"], "http_error:429")
        # Each message gets one retry on 429.
        self.assertEqual(request.call_count, 4)

    def test_tied_likes_sort_is_stable_and_solution_can_change_or_clear(self):
        first = self.post("Tie order first", "Same like count.")
        second = self.post("Tie order second", "Same like count.")
        once = [
            row["id"]
            for row in self.author.get("posts", q="Tie order", sort="likes")["items"]
        ]
        twice = [
            row["id"]
            for row in self.author.get("posts", q="Tie order", sort="likes")["items"]
        ]
        self.assertEqual(once, twice)
        self.assertLess(once.index(second["id"]), once.index(first["id"]))

        post_id = first["id"]
        one = self.author.call(
            "POST",
            f"posts/{post_id}/comments",
            {"content": "Answer one", "parent_id": None},
            201,
        )["id"]
        two = self.author.call(
            "POST",
            f"posts/{post_id}/comments",
            {"content": "Answer two", "parent_id": None},
            201,
        )["id"]
        self.author.call("PUT", f"posts/{post_id}/solution", {"comment_id": one})
        self.assertEqual(self.author.get(f"posts/{post_id}")["solution_id"], one)
        self.author.call("PUT", f"posts/{post_id}/solution", {"comment_id": two})
        self.assertEqual(self.author.get(f"posts/{post_id}")["solution_id"], two)
        self.author.call("PUT", f"posts/{post_id}/solution", {"comment_id": None})
        self.assertIsNone(self.author.get(f"posts/{post_id}")["solution_id"])

    def test_comment_words_do_not_enter_search_index(self):
        created = self.post("Unique subject cobalt", "Body contains ordinary text.")
        post_id = created["id"]
        self.author.call(
            "POST",
            f"posts/{post_id}/comments",
            {"content": "Needleword only in comment", "parent_id": None},
            201,
        )
        result = self.author.get("posts", q="Needleword")
        self.assertNotIn(post_id, [row["id"] for row in result["items"]])

    def test_code_block_is_rendered_as_text_in_browser(self):
        try:
            from playwright.sync_api import expect, sync_playwright
        except ImportError:
            self.skipTest("Playwright kurulu değil")
        created = self.post(
            "Code block safety check",
            "```html\n<script>window.pwned=1</script>\n```\n\n`<img src=x onerror=alert(1)>`",
        )
        with sync_playwright() as playwright:
            browser = launch(playwright)
            page = browser.new_page()
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(f"http://127.0.0.1:{self.port}/#/konu/{created['id']}")
            expect(page.locator(".question script")).to_have_count(0)
            expect(page.locator(".question .rich")).to_contain_text("window.pwned=1")
            self.assertEqual(page.evaluate("window.pwned || 0"), 0)
            self.assertFalse(errors)
            browser.close()


if __name__ == "__main__":
    unittest.main()
