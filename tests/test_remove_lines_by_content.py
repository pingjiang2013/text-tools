# -*- coding: utf-8 -*-
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

import remove_lines_by_content


class RemoveLinesByContentTests(unittest.TestCase):
    def test_remove_matching_lines_returns_filtered_lines_and_count(self):
        result = remove_lines_by_content.remove_matching_lines(
            ["keep\n", "remove this\n", "keep too\n"], "remove"
        )

        self.assertEqual(result, (["keep\n", "keep too\n"], 1))

    def test_process_file_writes_utf8_output_and_reports_counts(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "source.txt"
            output = root / "cleaned.txt"
            source.write_text("保留\n删除此行\n保留\n", encoding="utf-8")

            result = remove_lines_by_content.process_file(source, "删除", output)

            self.assertEqual(result.output_path, output)
            self.assertEqual((result.removed, result.kept), (1, 2))
            self.assertEqual((result.encoding, result.replaced), ("utf-8-sig", 0))
            self.assertEqual(output.read_text(encoding="utf-8"), "保留\n保留\n")

    def test_process_file_rejects_empty_keyword_and_same_output_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            source.write_text("text", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "不能为空"):
                remove_lines_by_content.process_file(source, "")
            with self.assertRaisesRegex(ValueError, "不能与输入文件相同"):
                remove_lines_by_content.process_file(source, "text", source)

    def filter_bytes(self, raw, keyword, encoding=None):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            output = Path(temp_dir) / "out.txt"
            source.write_bytes(raw)

            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                result = remove_lines_by_content.process_file(
                    source, keyword, output, encoding=encoding
                )

            return output.read_bytes(), result

    def test_named_encoding_is_used(self):
        written, result = self.filter_bytes("這是\n刪除\n".encode("big5"), "刪除", "big5")

        self.assertEqual(written, "這是\n".encode("utf-8"))
        self.assertEqual(result.encoding, "big5")

    def test_line_endings_are_kept(self):
        written, result = self.filter_bytes(
            "保留\r\n删除此行\r\n保留\n无换行结尾".encode("utf-8"), "删除"
        )

        self.assertEqual(written, "保留\r\n保留\n无换行结尾".encode("utf-8"))
        self.assertEqual((result.removed, result.kept), (1, 3))

    def test_other_line_separators_stay_inside_their_line(self):
        written, result = self.filter_bytes(
            "甲\x0c删除\n乙\u2028丙\n".encode("utf-8"), "删除"
        )

        self.assertEqual(written, "乙\u2028丙\n".encode("utf-8"))
        self.assertEqual((result.removed, result.kept), (1, 1))

    def test_character_outside_the_guessed_encoding_survives(self):
        # chardet calls this GB2312, which doesn't have 镕, so ignoring errors loses it.
        body = "这是一段用来检测编码的中文内容。\n" * 40
        written, result = self.filter_bytes(
            (body + "朱镕基\n删除\n").encode("gb18030"), "删除"
        )

        self.assertEqual(written.decode("utf-8"), body + "朱镕基\n")
        self.assertEqual(result.replaced, 0)

    def test_undecodable_bytes_are_marked_and_counted(self):
        body = "这是一段用来检测编码的中文内容。\n".encode("gb18030") * 40

        written, result = self.filter_bytes(body + b"\xff\xff\n", "删除")

        self.assertIn("\ufffd", written.decode("utf-8"))
        self.assertGreater(result.replaced, 0)

    def test_find_matching_lines_numbers_from_one(self):
        self.assertEqual(
            remove_lines_by_content.find_matching_lines(["a\n", "bx\n", "x"], "x"),
            [(2, "bx\n"), (3, "x")],
        )

    def test_matching_is_case_sensitive(self):
        self.assertEqual(
            remove_lines_by_content.remove_matching_lines(["Key\n", "key\n"], "key"),
            (["Key\n"], 1),
        )

    def test_ask_keyword_retries_after_empty_input(self):
        with patch("builtins.input", side_effect=["", "keyword"]):
            result = remove_lines_by_content.ask_keyword()

        self.assertEqual(result, "keyword")

    def test_main_returns_one_for_missing_input(self):
        stderr = io.StringIO()

        with redirect_stderr(stderr):
            exit_code = remove_lines_by_content.main(["missing.txt", "-k", "x"])

        self.assertEqual(exit_code, 1)
        self.assertIn("找不到文件", stderr.getvalue())

    def test_main_reports_an_empty_keyword_and_cancelling_the_question(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            source.write_text("text\n", encoding="utf-8")
            for argv, answer, message in (
                (["-k", ""], None, "处理失败: 要匹配的内容不能为空"),
                ([], EOFError, "已取消。"),
            ):
                stderr = io.StringIO()
                with self.subTest(argv), redirect_stderr(stderr), \
                        patch("builtins.input", side_effect=answer):
                    self.assertEqual(remove_lines_by_content.main([str(source), *argv]), 1)
                self.assertIn(message, stderr.getvalue())
            self.assertEqual([path.name for path in Path(temp_dir).iterdir()], ["source.txt"])

    def test_main_takes_an_encoding(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            source.write_bytes("這是\n刪除\n".encode("big5"))

            with redirect_stdout(io.StringIO()):
                code = remove_lines_by_content.main(
                    [str(source), "-k", "刪除", "--encoding", "big5"]
                )

            self.assertEqual(code, 0)
            self.assertEqual(
                (Path(temp_dir) / "source_filtered.txt").read_text(encoding="utf-8"), "這是\n"
            )

    def test_main_uses_default_output_path(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            source.write_text("drop\nkeep\n", encoding="utf-8")
            stdout = io.StringIO()

            with redirect_stdout(stdout):
                exit_code = remove_lines_by_content.main([str(source), "-k", "drop"])

            output = Path(temp_dir) / "source_filtered.txt"
            self.assertEqual(exit_code, 0)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep\n")
            self.assertIn("已删除 1 行", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
