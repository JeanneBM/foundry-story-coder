"""Regression coverage for Docker stdout/stderr test-marker interleaving."""
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
import unittest
from unittest.mock import patch

from automation import test_runner
from automation.story_coder import completed_test_count


class TestRunnerStreamTests(unittest.TestCase):
    def test_verbose_progress_and_success_marker_share_stdout(self):
        suite = unittest.TestSuite([unittest.FunctionTestCase(lambda: None)])
        output, errors = StringIO(), StringIO()
        with patch.object(unittest.TestLoader, "discover", return_value=suite), \
             redirect_stdout(output), redirect_stderr(errors):
            count = test_runner.run_suite(Path("unused"), "STORY_TESTS_PASSED")
        self.assertEqual(count, 1)
        self.assertEqual(errors.getvalue(), "")
        self.assertIn("Ran 1 test", output.getvalue())
        self.assertEqual(completed_test_count(output.getvalue()), 1)

    def test_acceptance_marker_starts_a_line_after_unterminated_output(self):
        suite = unittest.TestSuite([unittest.FunctionTestCase(lambda: None)])
        result = unittest.TestResult()
        result.testsRun = 7
        def partial_output(_suite):
            print("test progress without newline", end="")
            return result
        output = StringIO()
        with patch.object(unittest.TestLoader, "discover", return_value=suite), \
             patch.object(unittest, "TextTestRunner") as runner, redirect_stdout(output):
            runner.return_value.run.side_effect = partial_output
            test_runner.run_suite(Path("unused"), "STORY_ACCEPTANCE_PASSED")
        self.assertEqual(completed_test_count(output.getvalue(), "STORY_ACCEPTANCE_PASSED"), 7)
