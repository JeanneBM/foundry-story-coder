import copy
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from automation import story_coder as sc


def story():
    return {"key": "APP-123", "repository": "JeanneBM/example", "title": "Discount",
            "description": "Add discounts", "acceptance_criteria": ["10 percent discount works"]}


def bundle():
    before = {"src/app.py": "old\n", "tests/test_old.py": "original\n"}
    after = {**before, "src/app.py": "new\n", "tests/test_new.py": "new test\n"}
    return {"version": 1, "base_sha": "abc", "story": story(), "engine": "claude",
            "attempts": [{"attempt": 1, "tests_passed": True}],
            "files": sc.bundle_changes(before, after)}


class StoryTests(unittest.TestCase):
    def test_story_is_normalized_and_metadata_removed(self):
        self.assertEqual(sc.normalize_story({**story(), "arbitrary": "ignored"}, "JeanneBM/example"), story())

    def test_wrong_repository_is_rejected(self):
        with self.assertRaises(ValueError):
            sc.normalize_story(story(), "JeanneBM/other")

    def test_missing_criteria_and_bad_key_are_rejected(self):
        for update in ({"acceptance_criteria": []}, {"key": "$(cat secret)"}, {"title": ""}):
            with self.subTest(update=update), self.assertRaises(ValueError):
                sc.normalize_story({**story(), **update}, "JeanneBM/example")

    def test_adf_paragraphs_and_lists(self):
        node = {"type": "doc", "content": [{"type": "paragraph", "content": [
            {"type": "text", "text": "one"}, {"type": "hardBreak"}, {"type": "text", "text": "two"}]}]}
        self.assertEqual(sc.adf_text(node), "one\ntwo\n")

    def test_fixture(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "stories").mkdir()
            (root / "stories/APP-123.yaml").write_text(json.dumps(story()))
            self.assertEqual(sc.load_story("fixture", "stories/APP-123.yaml", root, "JeanneBM/example"), story())
            for name in ("../secret.yaml", "/etc/passwd", "stories/../secret.yaml"):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    sc.load_story("fixture", name, root, "JeanneBM/example")

    def test_endpoint_validation(self):
        for url in ("http://example.org", "https://user:secret@example.org", "https://example.org?q=x"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                sc.https_url(url)
        self.assertEqual(sc.https_url("https://x.openai.azure.com/openai/v1/", "/openai/v1"),
                         "https://x.openai.azure.com/openai/v1")

    def test_jira_cloud_adapter(self):
        payload = {"fields": {"summary": "Discount", "description": "Add discounts",
                              "customfield_10": "JeanneBM/example", "customfield_11": "10 percent discount works"}}
        class Response:
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False
            def read(self, size):
                return json.dumps(payload).encode()
        class Opener:
            def open(self, request, timeout):
                self.request = request
                return Response()
        opener = Opener()
        env = {"JIRA_BASE_URL": "https://example.atlassian.net", "JIRA_REPOSITORY_FIELD": "customfield_10",
               "JIRA_ACCEPTANCE_FIELD": "customfield_11", "JIRA_EMAIL": "user@example.org", "JIRA_API_TOKEN": "fake"}
        with patch.dict(os.environ, env), patch("urllib.request.build_opener", return_value=opener):
            self.assertEqual(sc.jira_story("APP-123", "JeanneBM/example"), story())
            self.assertIn("/rest/api/3/issue/APP-123?fields=", opener.request.full_url)


class ChangeTests(unittest.TestCase):
    def test_path_escape_and_control_files_are_rejected(self):
        for name in ("../src/a.py", "src/../../a.py", "/src/a.py", "src\\a.py", "src/.env",
                     "src/.hidden/a.py", ".github/workflows/ci.yml", "automation/story_coder.py", "src/a.js"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                sc.checked_path(name)

    def test_deletion_and_old_test_edits_are_rejected(self):
        with self.assertRaises(ValueError):
            sc.bundle_changes({"src/a.py": "a"}, {})
        with self.assertRaises(ValueError):
            sc.bundle_changes({"tests/test_a.py": "a"}, {"tests/test_a.py": "b"})

    def test_new_tests_are_required(self):
        with self.assertRaises(ValueError):
            sc.bundle_changes({"src/a.py": "a"}, {"src/a.py": "b"})

    def test_snapshot_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as temp:
            (Path(temp) / "link").symlink_to("/etc/passwd")
            with self.assertRaises(ValueError):
                sc.snapshot(Path(temp))

    def test_valid_bundle_applies(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").mkdir()
            (root / "src/app.py").write_text("old\n")
            sc.apply_bundle(root, bundle(), "JeanneBM/example", "abc")
            self.assertEqual((root / "src/app.py").read_text(), "new\n")
            self.assertTrue((root / "tests/test_new.py").exists())

    def test_conflict_prevents_all_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            value = bundle()
            value["files"].reverse()  # new test is first; validation must still be atomic
            (root / "src").mkdir()
            (root / "src/app.py").write_text("someone else's update\n")
            with self.assertRaises(ValueError):
                sc.apply_bundle(root, value, "JeanneBM/example", "abc")
            self.assertFalse((root / "tests/test_new.py").exists())

    def test_invalid_bundle_metadata_and_paths(self):
        for mutate in (lambda b: b.update(base_sha="other"),
                       lambda b: b["attempts"][-1].update(tests_passed=False),
                       lambda b: b["files"][0].update(path=".github/workflows/ci.yml"),
                       lambda b: b["files"].append(copy.deepcopy(b["files"][0]))):
            with tempfile.TemporaryDirectory() as temp:
                value = bundle()
                mutate(value)
                with self.assertRaises(ValueError):
                    sc.apply_bundle(Path(temp), value, "JeanneBM/example", "abc")

    def test_symlink_parent_is_rejected_on_publish(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "src").symlink_to("/tmp")
            with self.assertRaises(ValueError):
                sc.apply_bundle(root, bundle(), "JeanneBM/example", "abc")


class EngineTests(unittest.TestCase):
    env = {"FOUNDRY_MODEL": "deployed-model", "FOUNDRY_API_KEY": "fake-foundry",
           "FOUNDRY_RESOURCE": "resource", "FOUNDRY_OPENAI_BASE_URL": "https://resource.openai.azure.com/openai/v1",
           "GH_TOKEN": "must-not-leak", "JIRA_API_TOKEN": "must-not-leak"}

    def test_claude_uses_foundry_and_has_no_shell_tools(self):
        with patch.dict(os.environ, self.env):
            command = sc.agent_command("claude")
            environment = sc.agent_environment("claude")
        self.assertEqual(environment["CLAUDE_CODE_USE_FOUNDRY"], "1")
        self.assertEqual(environment["ANTHROPIC_FOUNDRY_API_KEY"], "fake-foundry")
        self.assertNotIn("Bash", command[command.index("--tools") + 1])
        self.assertNotIn("GH_TOKEN", environment)
        self.assertNotIn("JIRA_API_TOKEN", environment)

    def test_codex_uses_azure_responses_and_sandbox(self):
        with patch.dict(os.environ, self.env):
            command = sc.agent_command("codex")
            environment = sc.agent_environment("codex")
        self.assertIn('model_provider="azure"', command)
        self.assertIn('model_providers.azure.wire_api="responses"', command)
        self.assertIn("workspace-write", command)
        self.assertNotIn("ANTHROPIC_FOUNDRY_API_KEY", environment)
        self.assertNotIn("GH_TOKEN", environment)

    def test_engine_deployments_do_not_fall_back_to_each_other(self):
        with patch.dict(os.environ, {**self.env, "FOUNDRY_CODEX_DEPLOYMENT": "", "FOUNDRY_CLAUDE_DEPLOYMENT": "claude-live"}):
            self.assertEqual(sc.deployment_name("claude"), "claude-live")
            with self.assertRaises(ValueError):
                sc.deployment_name("codex")

    def test_engine_specific_key_is_used(self):
        with patch.dict(os.environ, {**self.env, "FOUNDRY_CODEX_API_KEY": "dedicated"}):
            self.assertEqual(sc.agent_environment("codex")["FOUNDRY_API_KEY"], "dedicated")

    def test_empty_or_ambiguous_test_result_is_rejected(self):
        self.assertEqual(sc.completed_test_count("exit zero but no tests"), 0)
        self.assertEqual(sc.completed_test_count("STORY_TESTS_PASSED count=3\n"), 3)
        self.assertEqual(sc.completed_test_count("STORY_TESTS_PASSED count=3\nSTORY_TESTS_PASSED count=4\n"), 0)

    def test_claude_error_result_cannot_be_success(self):
        with patch.dict(os.environ, self.env), patch.object(sc, "process", return_value=(0, '{"subtype":"error_max_turns","is_error":true}')), \
             patch.object(sc.subprocess, "run"):
            with self.assertRaises(RuntimeError):
                sc.run_agent("claude", Path("/tmp"), "implement")

    def test_process_timeout(self):
        with self.assertRaises(TimeoutError):
            sc.process(["python", "-c", "import time; time.sleep(2)"], Path.cwd(), timeout=0.05)

    def test_cli_warnings_do_not_corrupt_structured_stdout(self):
        code, output = sc.process(["python", "-c", 'import sys; print("warning", file=sys.stderr); print("{}")'],
                                  Path.cwd(), separate_stderr=True)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(output), {})

    def test_codex_prompt_allows_read_only_shell_inspection(self):
        text = sc.prompt_for(story(), "baseline passed", "codex")
        self.assertIn("read-only inspection", text)
        self.assertNotIn("do not run shell commands", text.lower())
        self.assertIn("Do not run shell commands", sc.prompt_for(story(), "passed", "claude"))

    def test_terminal_status_ignores_progress_mentions_of_clarification(self):
        events = [
            {"type": "item.completed", "item": {"type": "agent_message", "text": "No NEEDS_CLARIFICATION is required."}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": '{"outcome":"implemented","reason":"none"}'}}
        ]
        self.assertEqual(sc.parse_agent_result("codex", "\n".join(json.dumps(e) for e in events))["outcome"], "implemented")

    def test_real_clarification_and_workspace_block_are_distinct(self):
        for outcome, reason in (("needs_clarification", "requirements"), ("blocked", "workspace_access")):
            event = {"type": "item.completed", "item": {"type": "agent_message", "text": json.dumps({"outcome": outcome, "reason": reason})}}
            with self.subTest(reason=reason), self.assertRaises(sc.AgentFailure) as result:
                sc.parse_agent_result("codex", json.dumps(event))
            self.assertEqual(result.exception.code, reason)

    def test_missing_result_is_not_reported_as_unclear_requirements(self):
        with self.assertRaises(sc.AgentFailure) as result:
            sc.parse_agent_result("codex", '{"type":"thread.started"}')
        self.assertEqual(result.exception.code, "missing_terminal_result")

    def test_diagnostics_use_fixed_labels_and_do_not_return_credentials(self):
        text = "bwrap: creating new namespace failed: secret-value"
        category = sc.failure_category(text)
        self.assertEqual(category, "sandbox_unavailable")
        self.assertNotIn("secret-value", category)

    def test_native_codex_uses_separate_account_and_workspace_only_acls(self):
        env = {"STORY_CODEX_BIN": "/opt/foundry-codex/node_modules/.bin/codex",
               "STORY_CODEX_USER": "foundry-coder"}
        with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ, env), \
             patch.object(sc.subprocess, "run") as commands:
            candidate = Path(temp)
            (candidate / "src").mkdir()
            prefix = sc.native_codex_prefix(candidate)
            self.assertEqual(prefix[-3:], ["-u", "foundry-coder", env["STORY_CODEX_BIN"]])
            self.assertIn("--preserve-env=PATH,CI,LANG,FOUNDRY_API_KEY", prefix)
            for call in commands.call_args_list:
                self.assertEqual(call.args[0][0], "setfacl")
                self.assertTrue(Path(call.args[0][-1]).is_relative_to(candidate))
        with patch.dict(os.environ, {**env, "STORY_CODEX_USER": "runner"}), \
             patch.object(sc.subprocess, "run") as commands:
            with self.assertRaises(ValueError):
                sc.native_codex_prefix(Path("/tmp"))
            commands.assert_not_called()

    def test_native_sandbox_probe_has_no_model_credentials(self):
        with patch.dict(os.environ, self.env), patch.object(sc, "native_codex_prefix", return_value=["codex"]), \
             patch.object(sc, "process", return_value=(0, "")) as process:
            sc.probe_codex_runtime(Path("/tmp/work"))
        command, candidate, environment = process.call_args.args
        self.assertIn("sandbox", command)
        self.assertNotIn("linux", command)
        self.assertEqual(command[command.index("--") + 1], "sh")
        self.assertNotIn("FOUNDRY_API_KEY", environment)
        self.assertNotIn("GH_TOKEN", environment)
        self.assertNotIn("JIRA_API_TOKEN", environment)
        self.assertIn("outside-workspace-probe", command[-1])

    def test_codex_container_keeps_filesystem_and_capability_boundaries(self):
        command = sc.agent_container(Path("/tmp/work"), "probe", "codex")
        self.assertIn("--read-only", command)
        self.assertEqual(command[command.index("--cap-drop") + 1], "ALL")
        self.assertIn("no-new-privileges", command)
        self.assertNotIn("--privileged", command)
        self.assertNotIn("--cap-add", command)
        self.assertNotIn("SYS_ADMIN", command)
        self.assertNotIn("seccomp=unconfined", sc.agent_container(Path("/tmp/work"), "probe", "claude"))


class LoopTests(unittest.TestCase):
    def setUp(self):
        self.provider = patch.dict(os.environ, {**EngineTests.env, "STORY_RUN_KIND": "offline"})
        self.provider.start()
        self.addCleanup(self.provider.stop)

    def run_loop(self, results):
        root_context = tempfile.TemporaryDirectory()
        self.addCleanup(root_context.cleanup)
        root = Path(root_context.name)
        (root / "src").mkdir()
        (root / "tests").mkdir()
        (root / "src/app.py").write_text("old\n")
        (root / "tests/test_old.py").write_text("original\n")
        def coder(engine, candidate, prompt):
            (candidate / "src/app.py").write_text("new\n")
            (candidate / "tests/test_new.py").write_text("new test\n")
            return "Changed the app and added criterion tests"
        return root, coder, iter(results)

    def test_repair_loop_uses_feedback_and_stops_on_pass(self):
        root, coder, results = self.run_loop([(True, "STORY_TESTS_PASSED count=3\n"), (False, "assertion failure"),
                                            (True, "STORY_TESTS_PASSED count=5\n")])
        prompts = []
        def recording_coder(engine, candidate, prompt):
            prompts.append(prompt)
            coder(engine, candidate, prompt)
            return {"diagnostics": {"usage": {"input_tokens": 10, "output_tokens": 5}}}
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent", side_effect=recording_coder), \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)):
            value = sc.implement(root, root / "out", story(), "claude")
        self.assertEqual(len(value["attempts"]), 2)
        self.assertIn("assertion failure", prompts[1])
        self.assertTrue((root / "out/changes.json").exists())
        self.assertEqual((root / "src/app.py").read_text(), "old\n")
        run = json.loads((root / "out/run.json").read_text())
        self.assertEqual(run["reported_model_usage"], {"input_tokens": 20, "output_tokens": 10})

    def test_failed_provider_details_are_recorded_without_transcripts(self):
        root, coder, results = self.run_loop([(True, "STORY_TESTS_PASSED count=3\n")])
        failure = sc.cli_summary(json.dumps({"type": "turn.failed", "error": {
            "message": "unexpected status 429: token rate limit reached; private-secret"}}))
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent", side_effect=sc.AgentFailure(
                "rate_limited", failure)), patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)):
            with self.assertRaises(sc.AgentFailure):
                sc.implement(root, root / "out", story(), "codex")
        run = json.loads((root / "out/run.json").read_text())
        self.assertEqual(run["error_details"]["provider"]["http_status"], 429)
        self.assertEqual(run["error_details"]["provider"]["category"], "token_rate_limit")
        self.assertNotIn("private-secret", json.dumps(run))

    def test_failed_tests_do_not_create_publishable_artifact(self):
        root, coder, results = self.run_loop([(True, "STORY_TESTS_PASSED count=3\n")] + [(False, "failure")] * 3)
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent", side_effect=coder), \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)):
            with self.assertRaises(ValueError):
                sc.implement(root, root / "out", story(), "codex")
        self.assertFalse((root / "out/changes.json").exists())

    def test_baseline_failure_prevents_model_call(self):
        root, coder, results = self.run_loop([(False, "baseline broken")])
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent") as agent, \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)):
            with self.assertRaises(ValueError):
                sc.implement(root, root / "out", story(), "claude")
        agent.assert_not_called()

    def test_api_adapter_uses_the_same_verification_and_publication_gates(self):
        from automation import codex_api
        root, coder, results = self.run_loop([(True, "STORY_TESTS_PASSED count=3\n"),
                                            (True, "STORY_TESTS_PASSED count=4\n")])
        generated = {"files": [{"path": "src/app.py", "content": "new\n"},
                              {"path": "tests/test_new.py", "content": "new test\n"}],
                     "diagnostics": {"usage": {"input_tokens": 30, "output_tokens": 10}}}
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent") as cli, \
             patch.object(codex_api, "request_changes", return_value=generated) as api, \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)):
            value = sc.implement(root, root / "out", story(), "codex-api")
        cli.assert_not_called()
        api.assert_called_once()
        self.assertEqual(value["engine"], "codex-api")
        self.assertEqual((root / "src/app.py").read_text(), "old\n")
        run = json.loads((root / "out/run.json").read_text())
        self.assertEqual(run["status"], "verified")
        self.assertEqual(run["model_limits"]["max_output_tokens_per_request"], 4096)
        self.assertEqual(run["reported_model_usage"]["output_tokens"], 10)

    def test_failed_api_baseline_still_prevents_inference(self):
        from automation import codex_api
        root, coder, results = self.run_loop([(False, "baseline failed")])
        with patch.object(sc.subprocess, "run"), patch.object(codex_api, "request_changes") as api, \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)), self.assertRaises(ValueError):
            sc.implement(root, root / "out", story(), "codex-api")
        api.assert_not_called()

    def test_missing_foundry_configuration_prevents_docker_access(self):
        root, coder, results = self.run_loop([])
        with patch.dict(os.environ, {"FOUNDRY_API_KEY": ""}), patch.object(sc.subprocess, "run") as docker:
            with self.assertRaises(ValueError):
                sc.implement(root, root / "out", story(), "claude")
        docker.assert_not_called()
        run = json.loads((root / "out/run.json").read_text())
        self.assertEqual(run["status"], "failed")
        self.assertEqual(run["failure_stage"], "preflight")
        self.assertNotIn("fake-foundry", json.dumps(run))

    def test_new_file_without_discovered_tests_does_not_pass(self):
        root, coder, results = self.run_loop([(True, "STORY_TESTS_PASSED count=3\n")] * 4)
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent", side_effect=coder), \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)):
            with self.assertRaises(ValueError):
                sc.implement(root, root / "out", story(), "claude")
        self.assertFalse((root / "out/changes.json").exists())

    def test_failed_acceptance_suite_blocks_publication(self):
        root, coder, results = self.run_loop([(True, "STORY_TESTS_PASSED count=3\n")] + [(False, "acceptance failed")] * 3)
        suite = root / "acceptance/APP-123"
        suite.mkdir(parents=True)
        (suite / "test_acceptance.py").write_text("# Trusted acceptance test\n")
        with patch.object(sc.subprocess, "run"), patch.object(sc, "run_agent", side_effect=coder), \
             patch.object(sc, "test_candidate", side_effect=lambda *a: next(results)) as tests:
            with self.assertRaises(ValueError):
                sc.implement(root, root / "out", story(), "claude")
        self.assertEqual(tests.call_args.args[3], suite.resolve())
        self.assertFalse((root / "out/changes.json").exists())
        self.assertEqual(json.loads((root / "out/run.json").read_text())["status"], "failed")


class AcceptanceTests(unittest.TestCase):
    def test_trusted_acceptance_path_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "acceptance").mkdir()
            (root / "acceptance/APP-123").symlink_to("/tmp")
            with self.assertRaises(ValueError):
                sc.acceptance_suite(root, "APP-123")

    def test_missing_acceptance_suite_is_explicit(self):
        with tempfile.TemporaryDirectory() as temporary:
            self.assertIsNone(sc.acceptance_suite(Path(temporary), "APP-123"))

    def test_live_publication_rejects_offline_bundles(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "changes.json").write_text(json.dumps({**bundle(), "execution_kind": "offline"}))
            with patch.dict(os.environ, {"GITHUB_REPOSITORY": "JeanneBM/example"}), \
                 patch("sys.argv", ["story_coder", "apply", "--output", str(path), "--require-live"]):
                with self.assertRaisesRegex(ValueError, "live coding run"):
                    sc.main()


if __name__ == "__main__":
    unittest.main()
