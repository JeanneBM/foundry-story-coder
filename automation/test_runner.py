"""Trusted runner mounted read-only outside the candidate repository."""
import sys
import unittest

sys.path.insert(0, "/work")
suite = unittest.defaultTestLoader.discover("/work/tests", pattern="test_*.py")
if suite.countTestCases() == 0:
    raise SystemExit("No tests discovered")
result = unittest.TextTestRunner(verbosity=2).run(suite)
if not result.wasSuccessful() or result.skipped or result.expectedFailures:
    raise SystemExit(1)
print(f"STORY_TESTS_PASSED count={result.testsRun}", flush=True)
