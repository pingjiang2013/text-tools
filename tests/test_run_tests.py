# -*- coding: utf-8 -*-
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import Mock, patch

import run_tests


class RunTestsTests(unittest.TestCase):
    def test_discover_test_files_filters_non_tests_and_sorts_names(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            test_z = root / "test_z.py"
            test_a = root / "test_a.py"
            helper = root / "helper.py"
            test_directory = root / "test_directory.py"
            for path in (test_z, test_a, helper):
                path.write_text("", encoding="utf-8")
            test_directory.mkdir()

            with patch.object(
                run_tests,
                "list_candidate_files",
                return_value=[
                    str(test_z),
                    str(test_directory),
                    str(helper),
                    str(test_a),
                ],
            ) as list_files:
                result = run_tests.discover_test_files(root)

        self.assertEqual(result, [test_a, test_z])
        list_files.assert_called_once_with(str(root), extensions=(".py",))

    def test_resolve_test_modules_accepts_file_or_module_names_and_deduplicates(self):
        test_files = [Path("test_a.py"), Path("test_b.py")]

        self.assertEqual(
            run_tests.resolve_test_modules(
                ["test_b.py", "test_a", "test_b"],
                test_files,
            ),
            ["test_b", "test_a"],
        )

        with self.assertRaisesRegex(ValueError, "找不到测试文件"):
            run_tests.resolve_test_modules(["test_missing.py"], test_files)

    def test_print_test_list_shows_file_names_and_case_counts(self):
        first_suite = Mock()
        first_suite.countTestCases.return_value = 3
        second_suite = Mock()
        second_suite.countTestCases.return_value = 0

        with patch.object(
            run_tests,
            "build_suite",
            side_effect=[first_suite, second_suite],
        ) as build_suite, redirect_stdout(io.StringIO()) as stdout:
            run_tests._print_test_list(
                [Path("test_a.py"), Path("test_b.py")]
            )

        output = stdout.getvalue()
        self.assertIn("发现 2 个单元测试文件", output)
        self.assertIn("test_a.py (3 项)", output)
        self.assertIn("test_b.py (0 项)", output)
        build_suite.assert_any_call(["test_a"])
        build_suite.assert_any_call(["test_b"])

    def test_main_list_mode_only_lists_tests(self):
        test_files = [Path("test_a.py"), Path("test_b.py")]

        with patch.object(run_tests, "discover_test_files", return_value=test_files), \
                patch.object(run_tests, "_print_test_list") as print_list, \
                patch.object(run_tests, "run_modules") as run_modules:
            result = run_tests.main(["--list"])

        self.assertEqual(result, 0)
        print_list.assert_called_once_with(test_files)
        run_modules.assert_not_called()

    def test_main_all_mode_runs_every_discovered_module_and_passes_verbose(self):
        test_files = [Path("test_a.py"), Path("test_b.py")]

        with patch.object(run_tests, "discover_test_files", return_value=test_files), \
                patch.object(run_tests, "run_modules", return_value=1) as run_modules:
            result = run_tests.main(["--all", "--verbose"])

        self.assertEqual(result, 1)
        run_modules.assert_called_once_with(
            ["test_a", "test_b"],
            verbose=True,
        )

    def test_main_interactive_mode_runs_selected_modules(self):
        test_files = [Path("test_a.py"), Path("test_b.py")]

        with patch.object(run_tests, "discover_test_files", return_value=test_files), \
                patch.object(
                    run_tests,
                    "pick_files",
                    return_value=[test_files[1]],
                ) as pick_files, \
                patch.object(run_tests, "run_modules", return_value=0) as run_modules:
            result = run_tests.main([])

        self.assertEqual(result, 0)
        pick_files.assert_called_once_with(
            [str(path) for path in test_files],
            "请选择要运行的单元测试",
            default_all=True,
        )
        run_modules.assert_called_once_with(["test_b"], verbose=False)

    def test_interactive_mode_uses_all_as_default_for_blank_input(self):
        test_files = [Path("test_a.py"), Path("test_b.py")]

        with patch("builtins.input", return_value=""):
            result = run_tests._interactive_modules(test_files)

        self.assertEqual(result, ["test_a", "test_b"])

    def test_main_interactive_cancel_returns_success_without_running_tests(self):
        test_files = [Path("test_a.py")]
        stdout = io.StringIO()

        with patch.object(run_tests, "discover_test_files", return_value=test_files), \
                patch.object(run_tests, "pick_files", return_value=[]), \
                patch.object(run_tests, "run_modules") as run_modules, \
                redirect_stdout(stdout):
            result = run_tests.main([])

        self.assertEqual(result, 0)
        run_modules.assert_not_called()
        self.assertIn("已取消测试运行", stdout.getvalue())

    def test_parse_args_rejects_conflicting_modes(self):
        for argv in (("--all", "test_a.py"), ("--list", "--all")):
            with self.subTest(argv=argv), redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    run_tests.parse_args(list(argv))
            self.assertEqual(raised.exception.code, 2)

    def test_main_returns_argument_error_for_unknown_test(self):
        stderr = io.StringIO()
        with patch.object(
            run_tests,
            "discover_test_files",
            return_value=[Path("test_a.py")],
        ), redirect_stderr(stderr):
            result = run_tests.main(["test_missing.py"])

        self.assertEqual(result, 2)
        self.assertIn("找不到测试文件", stderr.getvalue())

    def test_print_run_summary_reports_counts_and_failure_details(self):
        failed_test = Mock()
        failed_test.id.return_value = (
            "test_alpha.AlphaTests.test_assertion_failure"
        )
        error_test = Mock()
        error_test.id.return_value = "test_beta.BetaTests.test_runtime_error"
        result = Mock()
        result.testsRun = 5
        result.failures = [
            (
                failed_test,
                "Traceback (most recent call last):\n"
                "AssertionError: expected value",
            )
        ]
        result.errors = [
            (
                error_test,
                "Traceback (most recent call last):\n"
                "RuntimeError: service unavailable",
            )
        ]
        result.skipped = [(Mock(), "not supported")]

        with redirect_stdout(io.StringIO()) as stdout:
            run_tests._print_run_summary(["test_alpha", "test_beta"], result)

        output = stdout.getvalue()
        self.assertIn("测试文件: 2", output)
        self.assertIn("测试用例: 5", output)
        self.assertIn("成功: 2", output)
        self.assertIn("断言失败: 1", output)
        self.assertIn("运行错误: 1", output)
        self.assertIn("失败总数: 2", output)
        self.assertIn("跳过: 1", output)
        self.assertIn(
            "[断言失败] test_alpha.AlphaTests.test_assertion_failure: "
            "AssertionError: expected value",
            output,
        )
        self.assertIn(
            "[运行错误] test_beta.BetaTests.test_runtime_error: "
            "RuntimeError: service unavailable",
            output,
        )

    def test_print_run_summary_reports_no_failed_tests(self):
        result = Mock()
        result.testsRun = 2
        result.failures = []
        result.errors = []
        result.skipped = []

        with redirect_stdout(io.StringIO()) as stdout:
            run_tests._print_run_summary(["test_clean"], result)

        output = stdout.getvalue()
        self.assertIn("成功: 2", output)
        self.assertIn("失败总数: 0", output)
        self.assertIn("失败用例：\n  无", output)

    def test_run_modules_maps_unittest_success_to_zero_and_failure_to_one(self):
        for successful, expected_code in ((True, 0), (False, 1)):
            with self.subTest(successful=successful):
                suite = object()
                result = Mock()
                result.testsRun = 1
                result.failures = [] if successful else [(Mock(), "AssertionError: failed")]
                result.errors = []
                result.skipped = []
                result.wasSuccessful.return_value = successful
                runner = Mock()
                runner.run.return_value = result

                with redirect_stdout(io.StringIO()), patch.object(
                    run_tests,
                    "build_suite",
                    return_value=suite,
                ) as build_suite, patch.object(
                    run_tests.unittest,
                    "TextTestRunner",
                    return_value=runner,
                ) as runner_class:
                    exit_code = run_tests.run_modules(["test_a"], verbose=True)

                self.assertEqual(exit_code, expected_code)
                build_suite.assert_called_once_with(["test_a"])
                runner_class.assert_called_once_with(verbosity=2)
                runner.run.assert_called_once_with(suite)


if __name__ == "__main__":
    unittest.main()
