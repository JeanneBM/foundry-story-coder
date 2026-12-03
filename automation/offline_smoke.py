"""Exercise real containers, bundle validation and apply without model access."""
import json
import os
from pathlib import Path
import shutil
import tempfile

import story_coder

from story_coder import acceptance_suite, apply_bundle, implement, load_story, test_candidate


def main():
    root = Path(__file__).resolve().parents[1]
    repository = "JeanneBM/foundry-story-coder"
    story = load_story("fixture", "stories/DEMO-1.yaml", root, repository)
    os.environ.update(FOUNDRY_API_KEY="offline-not-a-real-key", FOUNDRY_MODEL="offline",
                      FOUNDRY_RESOURCE="offline", FOUNDRY_OPENAI_BASE_URL="https://offline.openai.azure.com/openai/v1",
                      STORY_AGENT_IMAGE="foundry-story-agent:offline", STORY_RUN_KIND="offline")
    base_sha = os.environ.get("GITHUB_SHA", "local")
    accepted, _ = test_candidate(root, root / "automation/test_runner.py", "python:3.12-slim",
                                 acceptance_suite(root, story["key"]))
    assert not accepted, "The unchanged application must fail the story acceptance suite"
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
    for engine in ("claude", "codex"):
        with tempfile.TemporaryDirectory(prefix="story-smoke-") as temporary:
            work = Path(temporary)
            original = (root / "src/shop.py").read_text()
            value = implement(root, work / "output", story, engine)
            run = json.loads((work / "output/run.json").read_text())
            assert run["status"] == "verified"
            assert value["execution_kind"] == "offline"
            assert value["verification"]["acceptance_tests"] == 7
            assert (root / "src/shop.py").read_text() == original
            target = work / "publication"
            target.mkdir()
            for name in ("src", "tests"):
                shutil.copytree(root / name, target / name)
            apply_bundle(target, value, repository, base_sha)
            assert "discount_percent" in (target / "src/shop.py").read_text()
            assert (target / "tests/test_discount.py").is_file()
            assert (target / "tests/test_shop.py").read_text() == (root / "tests/test_shop.py").read_text()
            results.append({"engine": engine, "container_flow_passed": True, "model_calls": 0,
                            "trusted_acceptance_tests": value["verification"]["acceptance_tests"],
                            "attempts": len(value["attempts"]), "changed_files": len(value["files"])})
    print(json.dumps({"mode": "deterministic-offline-container-smoke",
                      "unchanged_application_rejected": True, "results": results}, indent=2))


if __name__ == "__main__":
    main()
