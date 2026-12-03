from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from automation import codex_api as api
from automation import story_coder as sc


def result(files=None, **values):
    return {"outcome": "proposed", "blocker": "none", "files": files or [
        {"path": "src/app.py", "content": "VALUE = 2\n"},
        {"path": "tests/test_new.py", "content": "import unittest\n"}], **values}


def response(value=None, **values):
    return {"status": "completed", "usage": {"input_tokens": 100, "output_tokens": 20},
            "output": [{"type": "reasoning", "summary": [], "encrypted_content": "do-not-export"},
                       {"type": "message", "role": "assistant", "content": [
                           {"type": "output_text", "text": json.dumps(value or result())}]}], **values}


class Response(BytesIO):
    code = 200
    headers = {"x-ratelimit-limit-tokens": "100000"}


class CodexApiTests(unittest.TestCase):
    base = "https://example.cognitiveservices.azure.com/openai/v1"

    def call(self):
        return api.request_changes(self.base, "deployment", "private-key", {"key": "DEMO-1"},
                                   {"src/app.py": "VALUE = 1\n"}, ["tests/test_old.py"], "baseline passed")

    def test_request_contains_sources_strict_schema_and_fixed_output_limit(self):
        opener = Mock()
        opener.open.return_value = Response(json.dumps(response()).encode())
        with patch.object(api, "build_opener", return_value=opener):
            value = self.call()
        opener.open.assert_called_once()
        request = opener.open.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["max_output_tokens"], 4096)
        self.assertFalse(body["store"])
        self.assertFalse(body["stream"])
        self.assertNotIn("tools", body)
        self.assertTrue(body["text"]["format"]["strict"])
        self.assertEqual(json.loads(body["input"])["files"]["src/app.py"], "VALUE = 1\n")
        self.assertNotIn("private-key", request.data.decode())
        self.assertEqual(value["diagnostics"]["usage"], {"input_tokens": 100, "output_tokens": 20})
        self.assertNotIn("do-not-export", json.dumps(value))

    def test_large_input_stops_before_network_access(self):
        with patch.object(api, "build_opener") as opener, self.assertRaises(api.ApiFailure) as error:
            api.request_changes(self.base, "deployment", "key", {}, {"src/a.py": "x" * 32000}, [], "")
        self.assertEqual(error.exception.code, "input_limit")
        opener.assert_not_called()

    def test_http_failure_does_not_retry_or_export_raw_error(self):
        opener = Mock()
        opener.open.side_effect = HTTPError(self.base, 429, "private-error", {"retry-after-ms": "2000"},
            BytesIO(b'{"error":{"code":"429","message":"Token rate limit: private-key"}}'))
        with patch.object(api, "build_opener", return_value=opener), self.assertRaises(api.ApiFailure) as error:
            self.call()
        opener.open.assert_called_once()
        self.assertEqual(error.exception.code, "rate_limited")
        self.assertEqual(error.exception.details["category"], "token_rate_limit")
        self.assertNotIn("private-key", json.dumps(error.exception.details))

    def test_output_limit_and_refusal_do_not_produce_changes(self):
        cases = [(response(status="incomplete", incomplete_details={"reason": "max_output_tokens"}), "output_limit"),
                 (response(output=[{"type": "message", "role": "assistant", "content": [
                     {"type": "refusal", "refusal": "private-text"}]}]), "invalid_terminal_result")]
        for payload, expected in cases:
            opener = Mock()
            opener.open.return_value = Response(json.dumps(payload).encode())
            with self.subTest(expected=expected), patch.object(api, "build_opener", return_value=opener), \
                 self.assertRaises(api.ApiFailure) as error:
                self.call()
            self.assertEqual(error.exception.code, expected)
            self.assertNotIn("private-text", json.dumps(error.exception.details))

    def test_essential_missing_context_is_reported_as_a_fixed_blocker(self):
        opener = Mock()
        opener.open.return_value = Response(json.dumps(response(result(outcome="needs_clarification",
            blocker="missing_context"))).encode())
        with patch.object(api, "build_opener", return_value=opener), self.assertRaises(api.ApiFailure) as error:
            self.call()
        self.assertEqual(error.exception.code, "requirements")
        self.assertEqual(error.exception.details["blocker"], "missing_context")

    def test_invalid_destinations_and_old_test_edits_prevent_all_writes(self):
        bad_files = [
            [{"path": "src/app.py", "content": "new"}, {"path": "../secret.py", "content": "bad"}],
            [{"path": "src/app.py", "content": "new"}, {"path": "tests/test_old.py", "content": "changed"}],
            [{"path": "src/app.py", "content": "new"}, {"path": "src/app.py", "content": "duplicate"}],
            [{"path": "src/new.py", "content": "new"}, {"path": "src/new.py/child.py", "content": "bad"}],
            [{"path": ".github/workflows/evil.py", "content": "bad"}],
        ]
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            (root / "tests").mkdir()
            (root / "src/app.py").write_text("old")
            before = {"src/app.py": "old", "tests/test_old.py": "original"}
            for files in bad_files:
                with self.subTest(files=files), self.assertRaises(ValueError):
                    sc.apply_api_files(root, before, files)
                self.assertEqual((root / "src/app.py").read_text(), "old")
            self.assertFalse((root / "src/new.py").exists())

    def test_new_tests_can_be_repaired_while_original_tests_are_immutable(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests/test_original.py").write_text("original")
            (root / "tests/test_generated.py").write_text("first attempt")
            before = {"tests/test_original.py": "original"}
            sc.apply_api_files(root, before, [{"path": "tests/test_generated.py", "content": "repaired"},
                {"path": "tests/test_original.py", "content": "original"}])
            self.assertEqual((root / "tests/test_generated.py").read_text(), "repaired")
            self.assertEqual((root / "tests/test_original.py").read_text(), "original")
