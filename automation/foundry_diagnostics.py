"""Sanitized provider diagnostics; live mode sends exactly one tiny request."""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

MAX_OUTPUT_TOKENS = 32
MAX_RESPONSE_BYTES = 100_000
ERROR_CODES = frozenset({
    "429", "RateLimitExceeded", "RateLimitReached", "TooManyRequests",
    "rate_limit_exceeded", "rate_limit_error", "insufficient_quota", "quota_exceeded",
    "credit_balance_exhausted", "organization_spend_limit_exceeded", "project_spend_limit_exceeded",
    "DeploymentNotFound", "Unauthorized", "InvalidApiKey", "Forbidden", "BadRequest",
    "invalid_request_error", "unsupported_parameter", "content_filter", "ServiceUnavailable",
})
NUMERIC_HEADERS = (
    "x-ratelimit-limit-requests", "x-ratelimit-limit-tokens",
    "x-ratelimit-remaining-requests", "x-ratelimit-remaining-tokens",
    "retry-after-ms", "retry-after",
)
RESET_HEADERS = ("x-ratelimit-reset-requests", "x-ratelimit-reset-tokens")


def number(value):
    if isinstance(value, bool) or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", str(value)):
        return None
    result = float(value)
    return result if math.isfinite(result) and 0 <= result <= 10**12 else None


def safe_headers(headers):
    """Export numeric rate limits only; never export arbitrary response headers."""
    lower = {str(k).lower(): v for k, v in headers.items()}
    result = {}
    for key in NUMERIC_HEADERS:
        value = number(lower.get(key))
        if value is not None:
            result[key] = value
    for key in RESET_HEADERS:
        value = str(lower.get(key, ""))
        if len(value) <= 40 and re.fullmatch(r"(?:[0-9]+(?:\.[0-9]+)?(?:ms|s|m|h)?)+", value):
            result[key] = value
    return result


def safe_usage(payload):
    usage = payload.get("usage", {}) if isinstance(payload, dict) else {}
    if not isinstance(usage, dict):
        return {}
    result = {}
    for field in ("input_tokens", "output_tokens", "total_tokens", "cached_input_tokens"):
        value = usage.get(field)
        if type(value) is int and 0 <= value <= 10**12:
            result[field] = value
    for parent, child, target in (("input_tokens_details", "cached_tokens", "cached_input_tokens"),
                                  ("output_tokens_details", "reasoning_tokens", "reasoning_tokens")):
        details = usage.get(parent)
        value = details.get(child) if isinstance(details, dict) else None
        if type(value) is int and 0 <= value <= 10**12:
            result[target] = value
    return result


def provider_summary(status, headers, payload):
    """Messages are used for classification in memory, never returned verbatim."""
    limits = safe_headers(headers)
    error = payload.get("error", {}) if isinstance(payload, dict) else {}
    error = error if isinstance(error, dict) else {}
    code = str(error.get("code", ""))
    message = str(error.get("message", "")).lower()
    category = "unknown"
    if status == 429:
        if code in {"insufficient_quota", "quota_exceeded", "credit_balance_exhausted",
                    "organization_spend_limit_exceeded", "project_spend_limit_exceeded"} or any(
                s in message for s in ("check your plan and billing", "credit balance", "spend limit")):
            category = "quota_or_billing"
        elif any(s in message for s in ("temporarily unable", "high demand", "insufficient capacity",
                                        "capacity constraint", "server is overloaded")):
            category = "service_capacity"
        elif any(s in message for s in ("token rate limit", "tokens per minute", "token limit", "tpm")):
            category = "token_rate_limit"
        elif any(s in message for s in ("request rate limit", "requests per minute", "rpm")):
            category = "request_rate_limit"
        elif limits.get("x-ratelimit-remaining-tokens") == 0:
            category = "token_rate_limit"
        elif limits.get("x-ratelimit-remaining-requests") == 0:
            category = "request_rate_limit"
        else:
            category = "throttling_unspecified"
    elif status == 401:
        category = "authentication_failed"
    elif status == 403:
        category = "access_denied"
    elif status == 404:
        category = "resource_or_deployment_not_found"
    elif status == 400:
        category = "invalid_request"
    elif status is not None and status >= 500:
        category = "service_error"
    elif status == 200:
        category = "none"
    return {"http_status": status, "category": category,
            "provider_code": code if code in ERROR_CODES else "unrecognized",
            "rate_limits": limits, "usage": safe_usage(payload)}


def cli_summary(output):
    """Read failure events and counters, excluding progress and tool output."""
    summary = {"error_observed": False, "completed_turns": 0, "usage": {}}
    for line in output.splitlines():
        try:
            event = json.loads(line)
        except (ValueError, TypeError):
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "turn.completed":
            summary["completed_turns"] += 1
            for key, value in safe_usage(event).items():
                summary["usage"][key] = summary["usage"].get(key, 0) + value
        if event.get("type") not in {"error", "turn.failed"}:
            continue
        error = event.get("error", {})
        error = error if isinstance(error, dict) else {}
        message = str(error.get("message", event.get("message", "")))
        match = re.search(r"\b(?:HTTP|status(?:\s+code)?)\s*[:=]?\s*([45][0-9]{2})\b", message, re.I)
        status = int(match[1]) if match else None
        explicit = event.get("http_status", error.get("http_status"))
        if type(explicit) is int and 400 <= explicit <= 599:
            status = explicit
        headers = {}
        for key in (*NUMERIC_HEADERS, *RESET_HEADERS):
            match = re.search(re.escape(key) + r'''["']?\s*[:=]\s*["']?([0-9][0-9.msh]*)''', message, re.I)
            if match:
                headers[key] = match[1]
        failure = provider_summary(status, headers, {"error": {"code": error.get("code", ""),
                                                               "message": message}})
        summary.update(error_observed=True, provider=failure)
    return summary


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def probe(base_url, deployment, key):
    """One fixed request, no tools, redirects, retries, repository data or CLI."""
    parsed = urlparse(base_url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password
            or parsed.query or parsed.fragment or parsed.path.rstrip("/") != "/openai/v1"):
        raise ValueError("An HTTPS Foundry /openai/v1 endpoint is required")
    if not deployment.strip() or not key.strip():
        raise ValueError("Deployment and API key are required")
    body = {"model": deployment, "input": "Reply with OK.", "store": False, "stream": False,
            "max_output_tokens": MAX_OUTPUT_TOKENS, "reasoning": {"effort": "low"}}
    request = Request(base_url.rstrip("/") + "/responses", data=json.dumps(body).encode(),
                      headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    report = {"mode": "live", "requests_sent": 1, "max_output_tokens": MAX_OUTPUT_TOKENS}
    try:
        response = build_opener(NoRedirect).open(request, timeout=30)
    except HTTPError as error:
        response = error
    except (URLError, TimeoutError, OSError):
        return {**report, "category": "connection_failed", "http_status": None}
    with response:
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            return {**report, "category": "response_too_large", "http_status": response.code}
        try:
            payload = json.loads(raw)
        except (ValueError, UnicodeError):
            payload = {}
        report.update(provider_summary(response.code, response.headers, payload))
        status = payload.get("status") if isinstance(payload, dict) else None
        report["response_status"] = status if status in {"completed", "incomplete", "failed"} else "unknown"
        if response.code == 200 and status not in {"completed", "incomplete"}:
            report["category"] = "response_failed" if status == "failed" else "invalid_response"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Send one billable request, capped at 32 output tokens")
    parser.add_argument("--output", type=Path, help="Write the sanitized JSON report")
    args = parser.parse_args(argv)
    if args.live:
        try:
            report = probe(os.environ.get("FOUNDRY_OPENAI_BASE_URL", ""),
                           os.environ.get("FOUNDRY_CODEX_DEPLOYMENT", ""),
                           os.environ.get("FOUNDRY_CODEX_API_KEY") or os.environ.get("FOUNDRY_API_KEY", ""))
        except ValueError:
            report = {"mode": "live", "requests_sent": 0, "category": "configuration_error"}
    else:
        report = {"mode": "preview", "requests_sent": 0, "max_output_tokens": MAX_OUTPUT_TOKENS,
                  "automatic_retries": 0, "input": "Reply with OK."}
    rendered = json.dumps(report, indent=2)
    if args.output:
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered)
    return 0 if not args.live or report.get("category") == "none" else 1


if __name__ == "__main__":
    raise SystemExit(main())
