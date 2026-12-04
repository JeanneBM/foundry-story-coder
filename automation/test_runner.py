"""Trusted runner for regression tests and separately mounted acceptance tests."""
from pathlib import Path
import sys
import unittest


def run_suite(directory, marker):
    suite = unittest.TestLoader().discover(str(directory), pattern="test_*.py")
    if suite.countTestCases() == 0:
        raise SystemExit("No tests discovered")
    # Docker transports stdout/stderr separately. Keep runner output and the
    # machine-readable marker ordered on stdout so a marker cannot be spliced
    # into a verbose stderr progress line when the streams are combined.
    result = unittest.TextTestRunner(stream=sys.stdout, verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or result.expectedFailures:
        raise SystemExit(1)
    print(f"\n{marker} count={result.testsRun}", flush=True)
    return result.testsRun


def main():
    sys.path.insert(0, "/work")
    run_suite(Path("/work/tests"), "STORY_TESTS_PASSED")
    acceptance = Path("/acceptance")
    if acceptance.is_dir():
        run_suite(acceptance, "STORY_ACCEPTANCE_PASSED")


if __name__ == "__main__":
    main()
