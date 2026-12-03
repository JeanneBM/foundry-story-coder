"""Exercise real containers, bundle validation and apply without model access."""
import ast
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import tempfile
from unittest.mock import patch

if __package__:
    from . import codex_api, story_coder
else:
    import codex_api
    import story_coder

acceptance_suite = story_coder.acceptance_suite
apply_bundle = story_coder.apply_bundle
implement = story_coder.implement
load_story = story_coder.load_story
test_candidate = story_coder.test_candidate


def prepare_fixture(root, project):
    """Use a frozen pre-story application, independent of production changes."""
    baseline = root / "automation_tests/fixtures/baseline"
    for directory in ("src", "tests"):
        shutil.copytree(baseline / directory, project / directory,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    for directory in ("automation", "acceptance", "stories"):
        (project / directory).mkdir()
    shutil.copyfile(root / "automation/test_runner.py", project / "automation/test_runner.py")
    shutil.copytree(root / "acceptance/DEMO-1", project / "acceptance/DEMO-1")
    shutil.copyfile(root / "stories/DEMO-1.yaml", project / "stories/DEMO-1.yaml")
    shutil.copyfile(root / "AGENTS.md", project / "AGENTS.md")


def api_stand_in(root):
    # Reuse the fixed CLI fixture's literal file contents without executing it.
    tree = ast.parse((root / "automation_tests/fixtures/fake_agent.py").read_text())
    files = []
    for node in tree.body:
        call = node.value if isinstance(node, ast.Expr) else None
        if (isinstance(call, ast.Call) and isinstance(call.func, ast.Attribute)
                and call.func.attr == "write_text" and isinstance(call.func.value, ast.Call)):
            files.append({"path": ast.literal_eval(call.func.value.args[0]), "content": ast.literal_eval(call.args[0])})
    assert len(files) == 2
    payload = {"status": "completed", "usage": {"input_tokens": 0, "output_tokens": 0}, "output": [
        {"type": "message", "role": "assistant", "content": [{"type": "output_text", "text": json.dumps({
            "outcome": "proposed", "blocker": "none", "files": files})}]}]}
    class Response(BytesIO):
        code = 200
        headers = {}
    class Opener:
        def open(self, request, timeout):
            body = json.loads(request.data)
            assert body["max_output_tokens"] == 4096
            assert "tools" not in body
            assert "src/shop.py" in json.loads(body["input"])["files"]
            return Response(json.dumps(payload).encode())
    return Opener()


def main():
    root = Path(__file__).resolve().parents[1]
    with tempfile.TemporaryDirectory(prefix="story-smoke-project-") as temporary:
        project = Path(temporary)
        project.chmod(0o755)
        prepare_fixture(root, project)
        run_smoke(root, project)


def run_smoke(root, project):
    repository = "JeanneBM/foundry-story-coder"
    story = load_story("fixture", "stories/DEMO-1.yaml", project, repository)
    os.environ.update(FOUNDRY_API_KEY="offline-not-a-real-key", FOUNDRY_MODEL="offline",
                      FOUNDRY_RESOURCE="offline", FOUNDRY_OPENAI_BASE_URL="https://offline.openai.azure.com/openai/v1",
                      STORY_AGENT_IMAGE="foundry-story-agent:offline", STORY_RUN_KIND="offline")
    base_sha = os.environ.get("GITHUB_SHA", "local")
    accepted, _ = test_candidate(project, project / "automation/test_runner.py", "python:3.12-slim",
                                 acceptance_suite(project, story["key"]))
    assert not accepted, "The frozen pre-story fixture must fail the story acceptance suite"
    # This job uses fixed fixture code and synthetic keys only. Display fixture
    # failures here; production model and test output is never published.
    original_test_candidate = story_coder.test_candidate
    def fixture_test_candidate(*args):
        passed, log = original_test_candidate(*args)
        if not passed:
            print("Deterministic fixture container failed:\n" + log, flush=True)
        return passed, log
    story_coder.test_candidate = fixture_test_candidate
    results = []
    for engine in ("claude", "codex", "codex-api"):
        with tempfile.TemporaryDirectory(prefix="story-smoke-") as temporary, \
             patch.object(codex_api, "build_opener", return_value=api_stand_in(root)):
            work = Path(temporary)
            original = (project / "src/shop.py").read_text()
            value = implement(project, work / "output", story, engine)
            run = json.loads((work / "output/run.json").read_text())
            assert run["status"] == "verified"
            assert value["execution_kind"] == "offline"
            assert value["verification"]["acceptance_tests"] == 7
            assert (project / "src/shop.py").read_text() == original
            target = work / "publication"
            target.mkdir()
            for name in ("src", "tests"):
                shutil.copytree(project / name, target / name)
            apply_bundle(target, value, repository, base_sha)
            assert "discount_percent" in (target / "src/shop.py").read_text()
            assert (target / "tests/test_discount.py").is_file()
            assert (target / "tests/test_shop.py").read_text() == (project / "tests/test_shop.py").read_text()
            results.append({"engine": engine, "container_flow_passed": True, "model_calls": 0,
                            "trusted_acceptance_tests": value["verification"]["acceptance_tests"],
                            "attempts": len(value["attempts"]), "changed_files": len(value["files"])})
    print(json.dumps({"mode": "deterministic-offline-container-smoke",
                      "unchanged_application_rejected": True, "results": results}, indent=2))


if __name__ == "__main__":
    main()
