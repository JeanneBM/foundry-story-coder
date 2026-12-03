import contextlib
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError, URLError

from automation import foundry_diagnostics as fd
from automation import story_coder as sc


class Response(BytesIO):
    code = 200
    headers = {"x-ratelimit-limit-tokens": "100000", "Set-Cookie": "must-not-leak"}


class FoundryDiagnosticsTests(unittest.TestCase):
    base = "https://example.cognitiveservices.azure.com/openai/v1"

    def test_preview_never_opens_connection_even_with_credentials(self):
        with patch.dict(os.environ, {"FOUNDRY_CODEX_API_KEY": "must-not-leak"}), \
             patch.object(fd, "build_opener") as opener, contextlib.redirect_stdout(StringIO()) as out:
            self.assertEqual(fd.main([]), 0)
        opener.assert_not_called()
        self.assertEqual(json.loads(out.getvalue())["requests_sent"], 0)
        self.assertNotIn("must-not-leak", out.getvalue())

    def test_one_fixed_request_exports_usage_without_output_or_credentials(self):
        response = {"status": "completed", "output": [{"text": "must-not-leak"}],
                    "usage": {"input_tokens": 9, "output_tokens": 2, "total_tokens": 11,
                              "input_tokens_details": {"cached_tokens": 0},
                              "output_tokens_details": {"reasoning_tokens": 0}}}
        opener = Mock()
        opener.open.return_value = Response(json.dumps(response).encode())
        with patch.object(fd, "build_opener", return_value=opener):
            report = fd.probe(self.base, "deployment", "private-api-key")
        opener.open.assert_called_once()
        request = opener.open.call_args.args[0]
        body = json.loads(request.data)
        self.assertEqual(body["max_output_tokens"], 32)
        self.assertEqual(body["input"], "Reply with OK.")
        self.assertFalse(body["store"])
        self.assertNotIn("tools", body)
        self.assertEqual(report["http_status"], 200)
        self.assertEqual(report["usage"]["total_tokens"], 11)
        self.assertEqual(report["rate_limits"]["x-ratelimit-limit-tokens"], 100000)
        self.assertNotIn("must-not-leak", json.dumps(report))
        self.assertNotIn("private-api-key", json.dumps(report))

    def test_throttled_request_is_not_retried_and_message_is_not_exported(self):
        body = {"error": {"code": "429", "message": "Token rate limit reached: must-not-leak"}}
        error = HTTPError(self.base, 429, "private error", {"retry-after-ms": "60000"},
                          BytesIO(json.dumps(body).encode()))
        opener = Mock()
        opener.open.side_effect = error
        with patch.object(fd, "build_opener", return_value=opener):
            report = fd.probe(self.base, "deployment", "private-key")
        opener.open.assert_called_once()
        self.assertEqual(report["category"], "token_rate_limit")
        self.assertEqual(report["provider_code"], "429")
        self.assertEqual(report["rate_limits"]["retry-after-ms"], 60000)
        self.assertNotIn("private", json.dumps(report))
        self.assertNotIn("must-not-leak", json.dumps(report))

    def test_capacity_billing_and_unspecified_throttling_remain_distinct(self):
        cases = [("System is experiencing high demand", "429", "service_capacity"),
                 ("Check your plan and billing", "insufficient_quota", "quota_or_billing"),
                 ("Requests per minute limit exceeded", "429", "request_rate_limit"),
                 ("Unknown cause", "429", "throttling_unspecified")]
        for message, code, expected in cases:
            with self.subTest(expected=expected):
                report = fd.provider_summary(429, {}, {"error": {"code": code, "message": message}})
                self.assertEqual(report["category"], expected)

    def test_malformed_headers_and_usage_cannot_export_arbitrary_strings(self):
        headers = {"Authorization": "private-key", "retry-after": "private-key", "retry-after-ms": "NaN",
                   "x-ratelimit-reset-tokens": "1m30s", "x-ratelimit-remaining-tokens": "0",
                   "x-ratelimit-limit-requests": "1e9999"}
        report = fd.provider_summary(429, headers, {"error": {"code": "private-key"},
                                                   "usage": {"input_tokens": "private-key", "output_tokens": True}})
        self.assertEqual(report["provider_code"], "unrecognized")
        self.assertEqual(report["usage"], {})
        self.assertEqual(report["rate_limits"], {"x-ratelimit-remaining-tokens": 0,
                                                "x-ratelimit-reset-tokens": "1m30s"})
        self.assertNotIn("private-key", json.dumps(report))

    def test_redirect_is_blocked_and_invalid_endpoint_sends_nothing(self):
        self.assertIsNone(fd.NoRedirect().redirect_request(None, None, 302, "Found", {}, "https://other.invalid"))
        with patch.object(fd, "build_opener") as opener:
            for url in ("http://example/openai/v1", "https://user:password@example/openai/v1",
                        self.base + "?secret=value", self.base + "/other"):
                with self.subTest(url=url), self.assertRaises(ValueError):
                    fd.probe(url, "deployment", "private-key")
        opener.assert_not_called()

    def test_connection_error_does_not_export_exception_text_or_retry(self):
        opener = Mock()
        opener.open.side_effect = URLError("private-key")
        with patch.object(fd, "build_opener", return_value=opener):
            report = fd.probe(self.base, "deployment", "private-key")
        opener.open.assert_called_once()
        self.assertEqual(report["category"], "connection_failed")
        self.assertNotIn("private-key", json.dumps(report))

    def test_http_success_with_failed_or_invalid_response_is_not_a_pass(self):
        for body, expected in ((b'{}', "invalid_response"), (b'not json', "invalid_response"),
                               (b'{"status":"failed"}', "response_failed")):
            opener = Mock()
            opener.open.return_value = Response(body)
            with self.subTest(body=body), patch.object(fd, "build_opener", return_value=opener):
                self.assertEqual(fd.probe(self.base, "deployment", "key")["category"], expected)

    def test_cli_failure_and_usage_ignore_progress_and_keep_fixed_fields(self):
        events = [{"type": "item.completed", "item": {"type": "agent_message", "text": "HTTP 429 private-key"}},
                  {"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 12}},
                  {"type": "turn.failed", "error": {"message": 'unexpected status 429: token rate limit private-key; retry-after-ms: 1000'}}]
        report = fd.cli_summary("\n".join(json.dumps(e) for e in events))
        self.assertEqual(report["completed_turns"], 1)
        self.assertEqual(report["usage"], {"input_tokens": 100, "output_tokens": 12})
        self.assertEqual(report["provider"]["http_status"], 429)
        self.assertEqual(report["provider"]["category"], "token_rate_limit")
        self.assertNotIn("private-key", json.dumps(report))
        self.assertFalse(fd.cli_summary(json.dumps(events[0]))["error_observed"])

    def test_missing_rate_limit_information_is_not_an_error_itself(self):
        self.assertEqual(sc.failure_category("Warning: rate limit headers unavailable"), "execution_error")

    def test_live_cli_writes_only_sanitized_report_and_returns_failure(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(fd, "probe", return_value={
                "http_status": 429, "category": "service_capacity"}), contextlib.redirect_stdout(StringIO()):
            output = Path(temp) / "report.json"
            self.assertEqual(fd.main(["--live", "--output", str(output)]), 1)
            self.assertEqual(json.loads(output.read_text())["category"], "service_capacity")
