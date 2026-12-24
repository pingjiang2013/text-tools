# -*- coding: utf-8 -*-
import io
import os
import shutil
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import merge_texts


class ExplorerOrderTests(unittest.TestCase):
    def test_list_text_files_uses_explorer_order(self):
        expected = ["（1-2）.txt", "2.10.txt", "2.20.txt", "后续.txt"]
        with tempfile.TemporaryDirectory() as temp_dir:
            for name in expected:
                Path(temp_dir, name).write_text(name, encoding="utf-8")

            files = merge_texts.list_text_files(temp_dir, ".txt")

        self.assertEqual(files, expected)


class SourceRewriteTests(unittest.TestCase):
    """Merging rewrites sources in place, so it must never lose or garble text."""

    ASCII_HEAD = "a line of plain ascii text here\n" * 1200

    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name, "a.txt")
        self.backup = Path(directory.name, "a.txt.bak")

    def assert_left_alone(self, text):
        raw = text.encode("utf-8")
        self.path.write_bytes(raw)

        result = merge_texts._to_utf8(str(self.path))

        self.assertEqual(result, (text, False, 0))
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertFalse(self.backup.exists())

    def assert_rewritten(self, text, encoding):
        raw = text.encode(encoding)
        self.path.write_bytes(raw)

        result = merge_texts._to_utf8(str(self.path))

        self.assertEqual(result, (text, True, 0))
        self.assertEqual(self.path.read_bytes(), text.encode("utf-8"))
        self.assertEqual(self.backup.read_bytes(), raw)

    def test_short_utf8_is_left_alone(self):
        self.assert_left_alone("二\n")

    def test_plain_ascii_is_left_alone(self):
        self.assert_left_alone("hello\n")

    def test_utf8_after_a_long_ascii_start_is_left_alone(self):
        self.assert_left_alone(self.ASCII_HEAD + "中文内容在后面。\n")

    def test_gb18030_after_a_long_ascii_start_is_kept(self):
        self.assert_rewritten(self.ASCII_HEAD + "中文内容在后面。\n", "gb18030")

    def test_characters_outside_gb2312_are_kept(self):
        self.assert_rewritten("这是一段很普通的中文内容，用来测试编码。\n" * 60 + "朱镕基\n", "gb18030")

    def test_bom_is_removed(self):
        text = "正文\n"
        self.path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))

        self.assertEqual(merge_texts._to_utf8(str(self.path)), (text, True, 0))
        self.assertEqual(self.path.read_bytes(), text.encode("utf-8"))

    def test_undecodable_bytes_are_marked_and_counted(self):
        good = ("这是一段很普通的中文内容，用来测试编码。\n" * 60).encode("gb18030")
        self.path.write_bytes(good + b"\xff" + good)

        text, converted, replaced = merge_texts._to_utf8(str(self.path))

        self.assertTrue(converted)
        self.assertEqual(replaced, 1)
        self.assertEqual(text.count("\ufffd"), 1)
        self.assertEqual(text.count("这是一段"), 120)

    def test_undecodable_bytes_in_utf8_are_counted_and_the_file_left_alone(self):
        raw = "正文一。\n".encode("utf-8") + b"\xff\n" + "正文二。\n".encode("utf-8")
        self.path.write_bytes(raw)

        result = merge_texts._to_utf8(str(self.path))

        self.assertEqual(result, ("正文一。\n\ufffd\n正文二。\n", False, 1))
        self.assertEqual(self.path.read_bytes(), raw)
        self.assertFalse(self.backup.exists())


class MergeTextsTests(unittest.TestCase):
    def test_runtime_directory_uses_source_script_parent(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            script_path = Path(temp_dir, "merge_texts.py")
            with patch.object(merge_texts.sys, "frozen", False, create=True), \
                    patch.object(merge_texts, "__file__", str(script_path)):
                runtime_directory = merge_texts._runtime_directory()

        self.assertEqual(runtime_directory, str(script_path.parent))

    def test_runtime_directory_uses_executable_parent_when_frozen(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            executable_path = Path(temp_dir, "dist", "merge_texts.exe")
            bundled_script = Path(temp_dir, "_MEI306722", "merge_texts.py")
            with patch.object(merge_texts.sys, "frozen", True, create=True), \
                    patch.object(merge_texts.sys, "executable", str(executable_path)), \
                    patch.object(merge_texts, "__file__", str(bundled_script)):
                runtime_directory = merge_texts._runtime_directory()

        self.assertEqual(runtime_directory, str(executable_path.parent))
        self.assertNotIn("_MEI306722", runtime_directory)

    def test_parse_args_preserves_existing_options(self):
        args = merge_texts.parse_args([
            "--dir", "texts", "--out", "all.txt", "--ext", "srt",
            "--order", "2 1", "-y", "--no-backup",
        ])

        self.assertEqual(args.dir, "texts")
        self.assertEqual(args.out, "all.txt")
        self.assertEqual(args.ext, "srt")
        self.assertEqual(args.order, "2 1")
        self.assertTrue(args.yes)
        self.assertTrue(args.no_backup)

    def test_list_text_files_naturally_sorts_and_excludes_output(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            for name in ("10.txt", "2.txt", "merged.txt"):
                Path(temp_dir, name).write_text(name, encoding="utf-8")

            files = merge_texts.list_text_files(
                temp_dir, ".txt", os.path.join(temp_dir, "merged.txt")
            )

        self.assertEqual(files, ["2.txt", "10.txt"])

    def test_the_output_is_left_out_however_its_path_is_spelled(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            for name in ("1.txt", "merged.txt"):
                Path(temp_dir, name).write_text(name, encoding="utf-8")
            spellings = [os.path.join(temp_dir, ".", "merged.txt")]
            if Path(temp_dir, "MERGED.TXT").exists():  # A disk that ignores case.
                spellings.append(os.path.join(temp_dir, "MERGED.TXT"))

            for output in spellings:
                with self.subTest(output):
                    self.assertEqual(
                        merge_texts.list_text_files(temp_dir, ".txt", output), ["1.txt"]
                    )

    def test_an_unusable_output_is_refused_before_any_source_is_changed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "1.txt")
            source.write_bytes("正文\n".encode("gb18030"))
            for output, message in (
                (temp_dir, "输出路径是文件夹"),
                (os.path.join(temp_dir, "missing", "out.txt"), "输出文件夹不存在"),
                (str(source), "不能是要合并的文件"),
            ):
                with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                    merge_texts.merge(temp_dir, ["1.txt"], output)

            self.assertEqual(source.read_bytes(), "正文\n".encode("gb18030"))
            self.assertEqual(os.listdir(temp_dir), ["1.txt"])

    def test_merge_inserts_a_blank_line_between_files(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "1.txt").write_text("first", encoding="utf-8")
            Path(temp_dir, "2.txt").write_text("second\n", encoding="utf-8")
            output = os.path.join(temp_dir, "merged.txt")

            merge_texts.merge(temp_dir, ["1.txt", "2.txt"], output)

            self.assertEqual(
                Path(output).read_text(encoding="utf-8"), "first\n\nsecond\n"
            )

    def test_merge_writes_the_most_common_line_ending_throughout(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "1.txt").write_bytes("一\r\n二\r\n三".encode("utf-8"))
            Path(temp_dir, "2.txt").write_bytes("四\n五\n".encode("utf-8"))
            Path(temp_dir, "3.txt").write_bytes("六\r七\r\n".encode("utf-8"))
            output = os.path.join(temp_dir, "merged.txt")

            with redirect_stdout(io.StringIO()) as out:
                merge_texts.merge(temp_dir, ["1.txt", "2.txt", "3.txt"], output)

            self.assertEqual(
                Path(output).read_bytes().decode("utf-8"),
                "一\r\n二\r\n三\r\n\r\n四\r\n五\r\n\r\n六\r\n七\r\n",
            )
            self.assertIn("CRLF", out.getvalue())
            # The sources keep their own line endings.
            self.assertEqual(Path(temp_dir, "2.txt").read_bytes(), "四\n五\n".encode("utf-8"))

    def test_merge_of_crlf_files_puts_crlf_between_them(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "1.txt").write_bytes(b"first\r\n")
            Path(temp_dir, "2.txt").write_bytes(b"second")
            output = os.path.join(temp_dir, "merged.txt")

            with redirect_stdout(io.StringIO()):
                merge_texts.merge(temp_dir, ["1.txt", "2.txt"], output)

            self.assertEqual(Path(output).read_bytes(), b"first\r\n\r\nsecond\r\n")

    def test_dominant_line_ending(self):
        cases = [
            ([], "\n"),
            (["no breaks"], "\n"),
            (["a\r\nb\r\n", "c\nd\ne\n"], "\n"),
            (["a\r\nb\r\nc\r\n", "d\ne\n"], "\r\n"),
            (["a\rb\r", "c\n"], "\r"),
            # Ties go to the style that appears first.
            (["a\r\n", "b\n"], "\r\n"),
            (["a\nb\r\n"], "\n"),
            (["x", "a\rb\n"], "\r"),
            # The CR and LF of a CRLF are neither.
            (["a\r\nb\nc\nd\re\r"], "\n"),
        ]
        for texts, expected in cases:
            with self.subTest(texts=texts):
                self.assertEqual(merge_texts.dominant_line_ending(texts), expected)

    def test_merge_reports_how_many_files_it_converted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "1.txt").write_text("正文\n", encoding="utf-8")
            Path(temp_dir, "2.txt").write_bytes("\ufeff正文\n".encode("utf-8"))

            converted = merge_texts.merge(
                temp_dir, ["1.txt", "2.txt"], os.path.join(temp_dir, "merged.txt")
            )

        self.assertEqual(converted, merge_texts.MergeResult(1, 0))

    def test_file_stats_counts_lines_and_bytes(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir, "1.txt")
            path.write_bytes(b"a\nb\n")

            self.assertEqual(merge_texts.file_stats(str(path)), (3, 4))
            self.assertEqual(
                merge_texts.file_stats(os.path.join(temp_dir, "missing.txt")), (-1, -1)
            )

    def test_interactive_mode_uses_shared_input_helpers(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            Path(temp_dir, "source.txt").write_text("text", encoding="utf-8")
            output = os.path.join(temp_dir, "result.txt")
            with (
                patch("merge_texts.ask_dir", return_value=temp_dir) as ask_dir,
                patch("merge_texts.ask_text", side_effect=["txt", output]) as ask_text,
                patch("merge_texts.ask_yes_no", return_value=False) as ask_yes_no,
                patch("merge_texts.reorder_loop", return_value=["source.txt"]),
            ):
                result = merge_texts._interactive()

        self.assertEqual(result, (temp_dir, ["source.txt"], output, False))
        ask_dir.assert_called_once_with("请选择要合并的文本目录", default=".")
        self.assertEqual(ask_text.call_count, 2)
        ask_yes_no.assert_called_once_with(
            "非 UTF-8 文件转换前备份为 *.bak？", default="y"
        )

    def test_interactive_mode_leaves_out_an_earlier_output_and_protects_the_sources(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            for name in ("1.txt", "merged.txt"):
                Path(temp_dir, name).write_text(name, encoding="utf-8")
            source = os.path.join(temp_dir, "1.txt")
            answers = [temp_dir, "", "", source, "", ""]

            with redirect_stdout(io.StringIO()) as out, \
                    patch("builtins.input", side_effect=answers):
                result = merge_texts._interactive()

        self.assertEqual(
            result, (temp_dir, ["1.txt"], os.path.join(temp_dir, "merged.txt"), True)
        )
        self.assertIn("输出文件不能是要合并的文件", out.getvalue())

    def test_order_with_a_digit_that_is_no_number_is_refused(self):
        self.assertIsNone(merge_texts._parse_order("²", ["a.txt", "b.txt"])[0])

    def test_confirmation_can_enter_reorder_loop(self):
        with (
            patch("merge_texts.ask_text", return_value="e"),
            patch("merge_texts.reorder_loop", return_value=["2.txt", "1.txt"]) as reorder,
        ):
            result = merge_texts.confirm_or_reorder("texts", ["1.txt", "2.txt"])

        self.assertEqual(result, ["2.txt", "1.txt"])
        reorder.assert_called_once_with("texts", ["1.txt", "2.txt"])

    def test_command_line_yes_merges_without_interaction(self):
        with redirect_stdout(io.StringIO()), patch("merge_texts.os.chdir"), \
                patch("merge_texts.os.path.isdir", return_value=True), \
                patch("merge_texts.list_text_files", return_value=["1.txt"]), \
                patch("merge_texts.preview"), \
                patch("merge_texts.merge") as merge:
            exit_code = merge_texts.main(
                ["--dir", "texts", "-y", "--no-backup"]
            )

        self.assertEqual(exit_code, 0)
        merge.assert_called_once_with(
            "texts", ["1.txt"], os.path.join("texts", "merged.txt"), backup=False
        )


class CommandLineTests(unittest.TestCase):
    """Runs the command line in a folder of the user's, away from the script."""

    def setUp(self):
        self.directory = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.directory)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.directory)
        Path("parts").mkdir()
        for name in ("1.txt", "2.txt"):
            Path("parts", name).write_text(name + "\n", encoding="utf-8")

    def run_main(self, *argv):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()) as err:
            code = merge_texts.main(list(argv))
        return code, err.getvalue()

    def test_relative_paths_are_the_users(self):
        self.assertEqual(self.run_main("--dir", "parts", "--out", "all.txt", "-y"), (0, ""))

        self.assertEqual(Path("all.txt").read_text(encoding="utf-8"), "1.txt\n\n2.txt\n")

    def test_errors_are_reported_without_a_traceback(self):
        for argv, message in (
            (["--dir", "none", "-y"], "目录不存在: none"),
            (["--dir", "parts", "--out", "none/all.txt", "-y"], "处理失败: 输出文件夹不存在"),
        ):
            with self.subTest(argv):
                code, error = self.run_main(*argv)
                self.assertEqual(code, 1)
                self.assertIn(message, error)

    def test_cancelling_the_wizard_or_the_question_is_no_error(self):
        for argv in (["--dir", "parts"], []):  # The wizard moves to the script's folder.
            with self.subTest(argv), patch("builtins.input", side_effect=EOFError):
                self.assertEqual(self.run_main(*argv), (1, "\n已取消。\n"))


if __name__ == "__main__":
    unittest.main()
