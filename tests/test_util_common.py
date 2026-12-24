# -*- coding: utf-8 -*-
import argparse
import io
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import util_common


class UtilCommonTests(unittest.TestCase):
    def test_file_picker_lists_only_requested_extensions(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            (root / "one.txt").write_text("", encoding="utf-8")
            (root / "two.py").write_text("", encoding="utf-8")

            result = util_common.list_candidate_files(
                root,
                extensions=(".txt",),
            )

        self.assertEqual(result, [str(root / "one.txt")])

    def test_pick_files_supports_ranges_and_deduplicates_indexes(self):
        files = ["one.py", "two.py", "three.py", "four.py"]

        with patch("builtins.input", return_value="1, 3-4, 3"):
            result = util_common.pick_files(files, "选择文件")

        self.assertEqual(result, ["one.py", "three.py", "four.py"])

    def test_pick_files_supports_select_all_and_returns_a_copy(self):
        files = ["one.py", "two.py"]

        with patch("builtins.input", return_value="all"):
            result = util_common.pick_files(files, "选择文件")

        self.assertEqual(result, files)
        self.assertIsNot(result, files)

    def test_pick_files_can_treat_empty_input_as_select_all(self):
        files = ["one.py", "two.py"]

        with patch("builtins.input", return_value=""):
            result = util_common.pick_files(
                files,
                "选择文件",
                default_all=True,
            )

        self.assertEqual(result, files)
        self.assertIsNot(result, files)

    def test_pick_files_can_return_marked_default_indexes(self):
        files = ["one.py", "two.py", "three.py"]

        with patch("builtins.input", return_value="") as input_mock, patch(
            "builtins.print"
        ) as printer:
            result = util_common.pick_files(
                files,
                "选择文件",
                default_indexes=(3, 1, 3),
            )

        self.assertEqual(result, ["one.py", "three.py"])
        printed = "\n".join(
            " ".join(str(value) for value in call.args)
            for call in printer.call_args_list
        )
        self.assertIn("[1] one.py（默认）", printed)
        self.assertIn("[3] three.py（默认）", printed)
        self.assertIn("回车=1,3", input_mock.call_args.args[0])

    def test_pick_files_all_overrides_default_indexes(self):
        files = ["one.py", "two.py"]

        with patch("builtins.input", return_value="all"):
            result = util_common.pick_files(
                files,
                "选择文件",
                default_indexes=(2,),
            )

        self.assertEqual(result, files)

    def test_pick_files_rejects_conflicting_or_invalid_defaults(self):
        with self.assertRaisesRegex(ValueError, "不能同时"):
            util_common.pick_files(
                ["one.py"],
                "选择文件",
                default_all=True,
                default_indexes=(1,),
            )
        with self.assertRaisesRegex(ValueError, "超出"):
            util_common.pick_files(
                ["one.py"],
                "选择文件",
                default_indexes=(2,),
            )
        with self.assertRaisesRegex(ValueError, "整数序列"):
            util_common.pick_files(
                ["one.py"],
                "选择文件",
                default_indexes=("1",),
            )

    def test_pick_files_returns_empty_for_cancel(self):
        with patch("builtins.input", return_value="q"):
            result = util_common.pick_files(["one.py"], "选择文件")

        self.assertEqual(result, [])

    def test_pick_files_retries_after_invalid_input(self):
        with patch(
            "builtins.input",
            side_effect=["0, 2", "2"],
        ) as input_mock:
            result = util_common.pick_files(
                ["one.py", "two.py", "three.py"],
                "选择文件",
            )

        self.assertEqual(result, ["two.py"])
        self.assertEqual(input_mock.call_count, 2)

    def test_digits_that_are_no_numbers_are_asked_for_again(self):
        files = ["one.txt", "two.txt"]
        for digit in ("²", "❷"):
            with self.subTest(digit), redirect_stdout(io.StringIO()):
                with patch("builtins.input", side_effect=[digit, "2"]):
                    self.assertEqual(util_common.pick_file(files, "选择文件"), "two.txt")
                with patch("builtins.input", side_effect=[digit, "2"]):
                    self.assertEqual(util_common.pick_files(files, "选择文件"), ["two.txt"])

    def test_ask_dir_takes_a_number_or_a_path(self):
        with tempfile.TemporaryDirectory() as temp_dir, redirect_stdout(io.StringIO()) as out:
            folder = Path(temp_dir, "书")
            folder.mkdir()

            with patch("builtins.input", side_effect=["²", "1", ""]):
                self.assertEqual(util_common.ask_dir("选择目录", temp_dir), str(folder))
            with patch("builtins.input", side_effect=[f'"{folder}"']):
                self.assertEqual(util_common.ask_dir("选择目录"), str(folder))

        self.assertIn("找不到目录: ²", out.getvalue())


class SameFileTests(unittest.TestCase):
    def test_same_spelling_counts_even_when_missing(self):
        self.assertTrue(util_common.same_file("missing/a.txt", "missing/./a.txt"))

    def test_different_files_do_not_count(self):
        with tempfile.TemporaryDirectory() as folder:
            first = Path(folder, "a.txt")
            second = Path(folder, "b.txt")
            first.write_text("a", encoding="utf-8")
            second.write_text("b", encoding="utf-8")
            self.assertFalse(util_common.same_file(first, second))
            self.assertFalse(util_common.same_file(first, Path(folder, "missing.txt")))

    def test_a_link_to_the_file_counts(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder, "a.txt")
            target.write_text("a", encoding="utf-8")
            link = Path(folder, "link.txt")
            try:
                link.symlink_to(target)
            except OSError:
                self.skipTest("symbolic links are not available")
            self.assertTrue(util_common.same_file(target, link))

    def test_an_output_over_the_input_is_refused(self):
        with self.assertRaisesRegex(ValueError, "不能与输入文件相同"):
            util_common.check_output_path("书.txt", "./书.txt")
        util_common.check_output_path("书.txt", "书_fixed.txt")


class RunFileToolTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name, "书.txt")
        self.path.write_text("正文\n", encoding="utf-8")

    def run_tool(self, path, work):
        with redirect_stderr(io.StringIO()) as stderr:
            code = util_common.run_file_tool(path, work)
        return code, stderr.getvalue()

    def test_the_work_gets_the_path_and_may_choose_the_exit_code(self):
        seen = []

        self.assertEqual(self.run_tool(str(self.path), seen.append), (0, ""))
        self.assertEqual(self.run_tool(str(self.path), lambda path: 3), (3, ""))
        self.assertEqual(seen, [str(self.path)])

    def test_without_a_path_the_user_picks_one(self):
        for picked, called in ((str(self.path), [str(self.path)]), (None, [])):
            seen = []
            with self.subTest(picked), patch("util_common.pick_txt_file", return_value=picked):
                self.assertEqual(self.run_tool(None, seen.append)[0], 0 if picked else 1)
            self.assertEqual(seen, called)

    def test_a_missing_file_is_reported(self):
        code, error = self.run_tool(str(self.path) + "x", self.fail)

        self.assertEqual((code, error), (1, f"找不到文件: {self.path}x\n"))

    def test_errors_are_reported_without_a_traceback(self):
        for error in (OSError("磁盘已满"), ValueError("坏了")):
            def work(_path):
                raise error

            with self.subTest(error):
                self.assertEqual(self.run_tool(str(self.path), work), (1, f"处理失败: {error}\n"))

    def test_cancelling_is_no_error(self):
        for stop in (KeyboardInterrupt, EOFError):
            with self.subTest(stop), patch("util_common.pick_txt_file", side_effect=stop):
                self.assertEqual(self.run_tool(None, self.fail), (1, "\n已取消。\n"))


class PickTxtFileTests(unittest.TestCase):
    def test_offers_only_the_txt_files_in_the_folder(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in ("b.txt", "a.txt", "c.md"):
                (root / name).write_text("", encoding="utf-8")
            (root / "folder.txt").mkdir()  # Not a file, so not offered.
            with (
                patch("util_common.ask_dir", return_value=folder),
                patch("util_common.pick_file", side_effect=lambda files, _: files[-1]) as pick,
            ):
                chosen = util_common.pick_txt_file()

        self.assertEqual(pick.call_args.args[0], [str(root / "a.txt"), str(root / "b.txt")])
        self.assertEqual(chosen, str(root / "b.txt"))

    def test_a_folder_without_txt_files_gives_none(self):
        stderr = io.StringIO()
        with tempfile.TemporaryDirectory() as folder:
            with patch("util_common.ask_dir", return_value=folder), redirect_stderr(stderr):
                self.assertIsNone(util_common.pick_txt_file())
        self.assertIn("没有可处理的 .txt 文件", stderr.getvalue())


class PositiveNumberTests(unittest.TestCase):
    def assert_rejected(self, parse, value, message):
        with self.subTest(value):
            with self.assertRaises(argparse.ArgumentTypeError) as caught:
                parse(value)
            self.assertEqual(str(caught.exception), message)

    def test_positive_int(self):
        self.assertEqual(util_common.positive_int(" 3 "), 3)
        for value, message in (
            ("0", "必须大于 0"),
            ("-2", "必须大于 0"),
            ("1.5", "必须是整数"),
            ("", "必须是整数"),
        ):
            self.assert_rejected(util_common.positive_int, value, message)


class ConfigureConsoleTests(unittest.TestCase):
    def test_streams_print_utf8_and_missing_ones_are_skipped(self):
        stdout = io.TextIOWrapper(io.BytesIO(), encoding="gbk", newline="\n")
        # With no console (started by uvw), both streams are None.
        with patch.object(sys, "stdout", stdout), patch.object(sys, "stderr", None):
            util_common.configure_console()
            print("中文😀")
        stdout.flush()

        self.assertEqual((stdout.encoding, stdout.errors), ("utf-8", "replace"))
        self.assertEqual(stdout.buffer.getvalue(), "中文😀\n".encode("utf-8"))


if __name__ == "__main__":
    unittest.main()
