"""Exercise the real pinned CLI against a local deterministic Responses server."""
import json
import os
from pathlib import Path
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from story_coder import AgentFailure, agent_command, run_agent


PATCH = "*** Begin Patch\n*** Add File: src/probe.py\n+VALUE = 42\n*** End Patch\n"


def tool_names(value):
    result = set()
    if isinstance(value, dict):
        if isinstance(value.get("name"), str):
            result.add(value["name"])
        for child in value.values():
            result.update(tool_names(child))
    elif isinstance(value, list):
        for child in value:
            result.update(tool_names(child))
    return result


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"data":[]}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
        self.server.requests.append((self.server.phase, body))
        names = tool_names(body.get("tools", []))
        has_patch = "apply_patch" in names
        self.server.advertised_patch[self.server.phase] = has_patch
        events = [{"type": "response.created", "response": {"id": "resp-offline-tools"}}]
        returned_patch = any(item.get("type") == "custom_tool_call_output" for item in body.get("input", []))
        if self.server.phase == "profile" and has_patch and not returned_patch:
            item = {"type": "custom_tool_call", "name": "apply_patch", "call_id": "call_offline_patch", "input": PATCH}
        else:
            outcome, reason = ("implemented", "none") if has_patch else ("needs_clarification", "requirements")
            item = {"type": "message", "role": "assistant", "id": "msg-offline-result", "content": [
                {"type": "output_text", "text": json.dumps({"outcome": outcome, "reason": reason}), "annotations": []}]}
        events += [{"type": "response.output_item.done", "item": item},
                   {"type": "response.completed", "response": {"id": "resp-offline-tools", "usage": {
                       "input_tokens": 0, "output_tokens": 0, "total_tokens": 0}}}]
        data = "".join("event: " + event["type"] + "\ndata: " + json.dumps(event) + "\n\n" for event in events).encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


def main():
    # The worker account and catalog are installed by setup-codex-runtime.sh.
    profile = os.environ["STORY_CODEX_CATALOG"]
    deployment = json.loads(Path(profile).read_text())["models"][0]["slug"]
    os.environ.update(FOUNDRY_CODEX_DEPLOYMENT=deployment, FOUNDRY_CODEX_API_KEY="offline-wire-only",
                      FOUNDRY_OPENAI_BASE_URL="https://offline.invalid/openai/v1")
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.requests = []
    server.advertised_patch = {}
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    # Override only the URL produced for this offline test. The production
    # command continues to require HTTPS and sends no traffic to this server.
    import story_coder
    original_command = agent_command
    def offline_command(engine):
        command = original_command(engine)
        if server.phase == "fallback":
            # Reproduce the old missing-profile request deliberately; the live
            # command now rejects a missing native catalog before model access.
            at = next(i for i, part in enumerate(command) if part.startswith("model_catalog_json="))
            del command[at - 1:at + 1]
        return [f'model_providers.azure.base_url="http://127.0.0.1:{server.server_port}/openai/v1"'
                if part.startswith("model_providers.azure.base_url=") else part for part in command]
    story_coder.agent_command = offline_command
    try:
        with tempfile.TemporaryDirectory(prefix="story-tools-") as temporary:
            candidate = Path(temporary)
            candidate.chmod(0o755)
            (candidate / "src").mkdir()
            (candidate / "AGENTS.md").write_text("Use apply_patch for edits. Shell inspection is read-only.\n")
            server.phase = "fallback"
            try:
                run_agent("codex", candidate, "Use apply_patch to add src/probe.py with VALUE = 42. Finish with the required JSON.")
            except AgentFailure as error:
                assert error.code == "requirements", error.code
            else:
                raise AssertionError("Fallback metadata unexpectedly provided the patch tool")
            assert server.advertised_patch["fallback"] is False
            assert not (candidate / "src/probe.py").exists()
            server.phase = "profile"
            os.environ["STORY_CODEX_CATALOG"] = profile
            result = run_agent("codex", candidate, "Use apply_patch to add src/probe.py with VALUE = 42. Finish with the required JSON.")
            assert result["outcome"] == "implemented"
            assert server.advertised_patch["profile"] is True
            assert (candidate / "src/probe.py").read_text() == "VALUE = 42\n"
            assert len(server.requests) == 3, "Expected one fallback request and two patch-tool requests"
            print(json.dumps({"real_cli": True, "fallback_has_patch_tool": False, "profile_has_patch_tool": True,
                              "native_patch_applied": True, "local_requests": len(server.requests), "model_calls": 0}))
    finally:
        story_coder.agent_command = original_command
        os.environ["STORY_CODEX_CATALOG"] = profile
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


if __name__ == "__main__":
    main()
