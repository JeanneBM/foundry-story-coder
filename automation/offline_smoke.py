"""Exercise real containers, bundle validation and apply without model access."""
import json
import os
from pathlib import Path
import shutil
import tempfile

from story_coder import apply_bundle, implement, load_story


def main():
    root = Path(__file__).resolve().parents[1]
    repository = "JeanneBM/foundry-story-coder"
    story = load_story("fixture", "stories/DEMO-1.yaml", root, repository)
    os.environ.update(FOUNDRY_API_KEY="offline-not-a-real-key", FOUNDRY_MODEL="offline",
                      FOUNDRY_RESOURCE="offline", FOUNDRY_OPENAI_BASE_URL="https://offline.openai.azure.com/openai/v1",
                      STORY_AGENT_IMAGE="foundry-story-agent:offline")
    base_sha = os.environ.get("GITHUB_SHA", "local")
    results = []
    for engine in ("claude", "codex"):
        with tempfile.TemporaryDirectory(prefix="story-smoke-") as temporary:
            work = Path(temporary)
            original = (root / "src/shop.py").read_text()
            value = implement(root, work / "output", story, engine)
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
                            "attempts": len(value["attempts"]), "changed_files": len(value["files"])})
    print(json.dumps({"mode": "deterministic-offline-container-smoke", "results": results}, indent=2))


if __name__ == "__main__":
    main()
