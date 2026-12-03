"""The smoke-test negative control must survive an implemented demo story."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from automation.offline_smoke import prepare_fixture


class OfflineSmokeFixtureTests(unittest.TestCase):
    def test_completed_application_does_not_replace_pre_story_fixture(self):
        source = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "repository"
            root.mkdir()
            for name in ("automation_tests/fixtures/baseline", "acceptance/DEMO-1", "stories", "automation"):
                shutil.copytree(source / name, root / name)
            shutil.copyfile(source / "AGENTS.md", root / "AGENTS.md")
            # Simulate the real branch after a model implements DEMO-1.
            (root / "src").mkdir()
            completed = "def total(prices, discount_percent=0):\n    return sum(prices) * (1 - discount_percent / 100)\n"
            (root / "src/shop.py").write_text(completed)
            (root / "tests").mkdir()
            (root / "tests/test_generated.py").write_text("raise RuntimeError('must not enter fixture')\n")
            project = Path(temporary) / "fixture"
            project.mkdir()
            prepare_fixture(root, project)

            self.assertEqual((root / "src/shop.py").read_text(), completed)
            self.assertFalse((project / "tests/test_generated.py").exists())
            baseline = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "tests"],
                cwd=project, capture_output=True, text=True, timeout=15)
            self.assertEqual(baseline.returncode, 0, baseline.stderr)
            self.assertIn("Ran 3 tests", baseline.stderr)
            acceptance = subprocess.run(
                [sys.executable, "-m", "unittest", "discover", "-s", "acceptance/DEMO-1"],
                cwd=project, capture_output=True, text=True, timeout=15)
            self.assertNotEqual(acceptance.returncode, 0)
            self.assertIn("Ran 7 tests", acceptance.stderr)
            self.assertIn("unexpected keyword argument 'discount_percent'", acceptance.stderr)
