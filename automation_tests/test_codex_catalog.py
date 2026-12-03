import json
import os
from unittest.mock import Mock, patch
import unittest

from automation.codex_catalog import catalog_for
from automation.story_coder import agent_command
from automation.story_coder import terminate_process_group


class CodexCatalogTests(unittest.TestCase):
    def test_custom_deployment_has_an_explicit_edit_tool_profile(self):
        model = catalog_for("my-foundry-deployment")["models"][0]
        self.assertEqual(model["slug"], "my-foundry-deployment")
        self.assertEqual(model["apply_patch_tool_type"], "freeform")
        self.assertFalse(model["use_responses_lite"])
        self.assertIn("apply_patch", model["model_messages"]["instructions_template"])
        self.assertEqual(catalog_for("another")["models"][0]["slug"], "another")

    def test_bad_deployment_names_are_rejected(self):
        for value in ("", "../model", "name\nkey", "name/other"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                catalog_for(value)

    def test_cli_receives_profile_without_changing_provider_or_sandbox(self):
        env = {"FOUNDRY_CODEX_DEPLOYMENT": "deployment", "STORY_CODEX_CATALOG": "/opt/foundry-codex/model-catalog.json",
               "FOUNDRY_OPENAI_BASE_URL": "https://example.openai.azure.com/openai/v1"}
        with patch.dict(os.environ, env):
            command = agent_command("codex")
        self.assertIn('model_catalog_json=' + json.dumps(env["STORY_CODEX_CATALOG"]), command)
        self.assertIn('model_provider="azure"', command)
        self.assertIn("workspace-write", command)
        self.assertEqual(command[command.index("--model") + 1], "deployment")

    def test_native_cli_cannot_start_without_the_profile(self):
        env = {"FOUNDRY_CODEX_DEPLOYMENT": "deployment", "STORY_CODEX_BIN": "/opt/foundry-codex/node_modules/.bin/codex",
               "STORY_CODEX_CATALOG": "", "FOUNDRY_OPENAI_BASE_URL": "https://example.openai.azure.com/openai/v1"}
        with patch.dict(os.environ, env), self.assertRaises(ValueError):
            agent_command("codex")

    def test_native_cleanup_targets_only_the_launched_process_group(self):
        with patch("automation.story_coder.os.killpg", side_effect=PermissionError), \
             patch("automation.story_coder.subprocess.run", return_value=Mock(returncode=0)) as run:
            terminate_process_group(12345, native_worker=True)
        self.assertEqual(run.call_args.args[0], ["sudo", "-n", "/bin/kill", "-KILL", "--", "-12345"])

    def test_cleanup_race_with_an_already_exited_group_is_harmless(self):
        with patch("automation.story_coder.os.killpg", side_effect=[PermissionError, ProcessLookupError]), \
             patch("automation.story_coder.subprocess.run", return_value=Mock(returncode=1)):
            terminate_process_group(12345, native_worker=True)

    def test_unrelated_cleanup_does_not_elevate(self):
        with patch("automation.story_coder.os.killpg", side_effect=PermissionError), \
             patch("automation.story_coder.subprocess.run") as run, self.assertRaises(PermissionError):
            terminate_process_group(12345)
        run.assert_not_called()
