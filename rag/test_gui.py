import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import gui


def understood(intent="IN_SCOPE", question="Registration rules?"):
    return {"intent": intent, "search_question": question, "topic": "OTHER",
            "facts": {"grade": "", "taken": None, "graduating": None}}


class ValidationTests(unittest.TestCase):
    def test_preview_is_default_and_model_matches_local_install(self):
        result = gui.validate_question({"question": " Registration rules? "}, "qwen3:4b-instruct")
        self.assertEqual(result, ("Registration rules?", "qwen3:4b-instruct", True, 0.6))

    def test_invalid_requests_are_rejected(self):
        for payload in [[], {}, {"question": "x", "preview": "false"},
                        {"question": "x", "threshold": float("nan")},
                        {"question": "x", "threshold": True},
                        {"question": "x", "threshold": 1.2},
                        {"question": "x" * 3001}]:
            with self.subTest(payload=str(payload)[:80]):
                with self.assertRaises(ValueError):
                    gui.validate_question(payload, "qwen3:4b-instruct")


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.server = gui.GuiServer(("127.0.0.1", 0), Path(cls.temp.name), "qwen3:4b-instruct")
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = "http://127.0.0.1:" + str(cls.server.server_address[1])

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls.temp.cleanup()

    def post(self, payload, **headers):
        payload.setdefault("profile", {"programme": "undergraduate", "department": "Computer Engineering"})
        return urlopen(Request(self.url + "/api/ask", data=json.dumps(payload).encode(),
                               headers={"Content-Type": "application/json", **headers}), timeout=5)

    def test_home_serves_the_english_interface(self):
        with urlopen(self.url, timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertIn(b'<html lang="en">', response.read())
            self.assertIn("frame-ancestors 'none'", response.headers["Content-Security-Policy"])

    def test_raw_files_are_not_exposed(self):
        for path in ["/kb/units.jsonl", "/emu_dataset_ready(1).zip", "/../emu_rag.py"]:
            with self.subTest(path=path), self.assertRaises(HTTPError) as error:
                urlopen(self.url + path, timeout=5)
            self.assertEqual(error.exception.code, 404)

    def test_foreign_origin_is_rejected_before_calling_model(self):
        with patch.object(gui.emu_rag, "ask") as ask:
            with self.assertRaises(HTTPError) as error:
                self.post({"question": "Registration rules?"}, Origin="https://example.com")
            self.assertEqual(error.exception.code, 403)
            ask.assert_not_called()

    def test_preview_and_original_quote_are_preserved(self):
        quote = "Original  source\n<img src=x onerror=alert(1)>"
        expected = {"status": "SEARCH_PREVIEW", "results": [{"quote": quote, "source_verified": False}]}
        with patch.object(gui, "understand_message", return_value=understood("IN_SCOPE", "Registration rules?")), patch.object(gui.emu_rag, "ask", return_value=expected) as ask:
            with self.post({"question": "Registration rules?"}) as response:
                self.assertEqual(json.load(response), expected)
            self.assertTrue(ask.call_args.kwargs["preview"])

    def test_verified_mode_is_forwarded_without_bypassing_review(self):
        with patch.object(gui, "understand_message", return_value=understood("IN_SCOPE", "Registration rules?")), patch.object(gui.emu_rag, "ask", return_value=gui.emu_rag.refusal("UNVERIFIED_SOURCES")) as ask:
            with self.post({"question": "Registration rules?", "preview": False}) as response:
                self.assertEqual(json.load(response)["status"], "UNVERIFIED_SOURCES")
            self.assertFalse(ask.call_args.kwargs["preview"])

    def test_busy_server_rejects_concurrent_query(self):
        self.server.query_lock.acquire()
        try:
            with self.assertRaises(HTTPError) as error:
                self.post({"question": "Registration rules?"})
            self.assertEqual(error.exception.code, 429)
        finally:
            self.server.query_lock.release()

    def test_follow_up_and_student_profile_reach_search(self):
        profile = {"programme": "undergraduate", "department": "Computer Engineering", "entry_year": "2023"}
        history = [{"role": "user", "content": "What happens below CGPA 2?"}]
        with patch.object(gui, "understand_message", return_value=understood("FOLLOW_UP", "Undergraduate CGPA below 2")) as resolve:
            with patch.object(gui.emu_rag, "ask", return_value={"status": "NO_EVIDENCE", "citations": []}) as ask:
                with self.post({"question": "undergraduate", "profile": profile, "history": history}):
                    pass
                self.assertEqual(resolve.call_args.args[2:], (profile, history))
                self.assertEqual(ask.call_args.kwargs["retrieval_query"], "undergraduate")
                self.assertEqual(ask.call_args.args[1], "Undergraduate CGPA below 2")
                self.assertEqual(ask.call_args.kwargs["profile"], profile)

    def test_a_new_request_does_not_inherit_another_chat_context(self):
        with patch.object(gui, "understand_message", return_value=understood("FOLLOW_UP")) as resolve:
            with patch.object(gui.emu_rag, "ask", return_value={"status": "NO_EVIDENCE", "citations": []}):
                with self.post({"question": "CGPA rules?", "profile": {"programme": "medicine", "department": "Medicine"},
                                "history": [{"role": "user", "content": "Previous chat only"}]}):
                    pass
                resolve.reset_mock()
                with self.post({"question": "Registration rules?", "profile": {}, "history": []}) as response:
                    self.assertEqual(json.load(response)["status"], "PROFILE_REQUIRED")
                resolve.assert_not_called()

    def test_unrelated_message_is_rejected_before_history_rewriting(self):
        with patch.object(gui, "understand_message", return_value=understood("OUT_OF_SCOPE")) as resolve:
            with patch.object(gui.emu_rag, "ask") as ask:
                with self.post({"question": "What is the capital of France?", "history": [
                    {"role": "user", "content": "CGPA below 2?"}]}) as response:
                    data = json.load(response)
                self.assertEqual(data["status"], "OUT_OF_SCOPE")
                self.assertEqual(data["citations"], [])
                self.assertEqual(resolve.call_count, 1)
                ask.assert_not_called()

    def test_one_model_call_resolves_the_message_before_search(self):
        expected = understood("IN_SCOPE", "Summer semester rules?")
        with patch.object(gui, "understand_message", return_value=expected) as resolve:
            with patch.object(gui.emu_rag, "ask", return_value={"status": "NO_EVIDENCE", "citations": []}) as ask:
                with self.post({"question": "Summer semester rules?", "history": [
                    {"role": "user", "content": "CGPA below 2?"}]}):
                    pass
                self.assertEqual(resolve.call_count, 1)
                self.assertEqual(ask.call_args.args[1], "Summer semester rules?")
                self.assertIs(ask.call_args.kwargs["understanding"], expected)

    def test_social_messages_do_not_retrieve_or_rewrite(self):
        for intent, message in [("GREETING", "hello"), ("INTRODUCTION", "my name is Ahmet"),
                                ("THANKS", "thanks"), ("FAREWELL", "goodbye")]:
            with self.subTest(intent=intent), patch.object(gui, "understand_message", return_value=understood(intent)):
                with patch.object(gui.emu_rag, "ask") as ask:
                    with self.post({"question": message}) as response:
                        data = json.load(response)
                    self.assertEqual(data["status"], "CONVERSATION")
                    self.assertEqual(data["citations"], [])
                    self.assertTrue(data["message"])
                    ask.assert_not_called()

    def test_academic_statement_without_question_mark_reaches_search(self):
        with patch.object(gui, "understand_message", return_value=understood("IN_SCOPE", "Which rules apply to a CGPA of 1.8?")):
            with patch.object(gui.emu_rag, "ask", return_value={"status": "NO_EVIDENCE", "citations": []}) as ask:
                with self.post({"question": "my CGPA is 1.8"}):
                    pass
                self.assertEqual(ask.call_args.args[1], "Which rules apply to a CGPA of 1.8?")

    def test_profile_required_before_any_model_or_social_reply(self):
        for profile in [{}, {"programme": "undergraduate"}, {"department": "Software Engineering"}]:
            with self.subTest(profile=profile), patch.object(gui, "understand_message") as intent:
                with patch.object(gui.emu_rag, "ask") as ask:
                    with self.post({"question": "hello", "profile": profile}) as response:
                        self.assertEqual(json.load(response)["status"], "PROFILE_REQUIRED")
                    intent.assert_not_called()
                    ask.assert_not_called()


class DisconnectTests(unittest.TestCase):
    def test_closed_browser_connection_is_not_answered_twice(self):
        # Reported: WinError 10053 when the page reloaded during a slow 9B answer,
        # followed by a second traceback while trying to send a 503.
        handler = gui.GuiHandler.__new__(gui.GuiHandler)
        handler.path, handler.request_version, handler.requestline = "/api/ask", "HTTP/1.1", "POST /api/ask HTTP/1.1"
        handler.command, handler.close_connection = "POST", False
        handler._headers_buffer = []
        handler.log_message = lambda *args: None
        class Gone:
            def write(self, data):
                raise ConnectionAbortedError(10053, "aborted")
        handler.wfile = Gone()
        handler.respond(200, {"status": "SEARCH_PREVIEW"})  # must not raise
        self.assertTrue(handler.close_connection)


if __name__ == "__main__":
    unittest.main()
