# -*- coding: utf-8 -*-
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

import title_indent as core

FW = "　"  # A full-width space.


def lines_of(text):
    return io.StringIO(text, newline="").readlines()


class IndentHelperTests(unittest.TestCase):
    def test_describe_indent(self):
        self.assertEqual(core.describe_indent(""), "无缩进")
        self.assertEqual(core.describe_indent(FW * 2), "2 个全角空格")
        self.assertEqual(core.describe_indent("    "), "4 个半角空格")
        self.assertEqual(core.describe_indent("\t"), "1 个制表符")
        self.assertEqual(core.describe_indent(" " + FW), "1 个半角空格、1 个全角空格")

    def test_most_common_indent_breaks_ties_by_first_seen(self):
        self.assertEqual(core.most_common_indent([]), "")
        self.assertEqual(core.most_common_indent(["", FW * 2, FW * 2]), FW * 2)
        self.assertEqual(core.most_common_indent([FW * 2, "", "", FW * 2]), FW * 2)
        self.assertEqual(core.most_common_indent(["", FW * 2]), "")


class StandardizeTests(unittest.TestCase):
    def test_titles_take_the_most_common_indent(self):
        lines = lines_of(
            "　　第一章\r\n　　正文一。\r\n"
            "第二章\r\n　　正文二。\r\n"
            "　　　　　　第三章\r\n　　正文三。\r\n"
            "　　第四章\r\n　　正文四。\r\n"
        )

        result = core.standardize_title_indent(lines)

        self.assertEqual(
            "".join(result.lines),
            "　　第一章\r\n　　正文一。\r\n"
            "　　第二章\r\n　　正文二。\r\n"
            "　　第三章\r\n　　正文三。\r\n"
            "　　第四章\r\n　　正文四。\r\n",
        )
        self.assertEqual(result.indent, FW * 2)
        self.assertEqual((result.changed, result.uses), (2, 2))
        self.assertEqual([number for number, _ in result.titles], [1, 3, 5, 7])
        # The titles keep their original lines, for listing the old indents.
        self.assertEqual(result.titles[1], (3, "第二章\r\n"))
        self.assertEqual(
            result.changed_titles, [(3, "第二章\r\n"), (5, "　　　　　　第三章\r\n")]
        )

    def test_no_indent_can_be_the_convention(self):
        lines = lines_of("第一章\n正文。\n　　第二章\n正文。\n第三章\n正文。\n")

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.indent, "")
        self.assertEqual(
            "".join(result.lines), "第一章\n正文。\n第二章\n正文。\n第三章\n正文。\n"
        )
        self.assertEqual(result.changed, 1)

    def test_half_and_full_width_indents_are_different_conventions(self):
        lines = lines_of("  第一章\n正文。\n　　第二章\n正文。\n  第三章\n正文。\n")

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.indent, "  ")
        self.assertEqual(result.lines[2], "  第二章\n")

    def test_body_lines_are_never_touched(self):
        lines = lines_of("第一章\n　　正文。\n  正文。\n第二章\n正文。\n")

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.lines, lines)
        self.assertEqual(result.changed, 0)

    def test_a_chapter_name_on_the_next_line_gets_the_indent_too(self):
        lines = lines_of(
            "　　第一章 初见\n\n　　正文一。\n\n"
            "　　第二章 再见\n\n　　正文二。\n\n"
            "第三章\n别离\n\n　　正文三。\n"
        )

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.lines[8:10], ["　　第三章\n", "　　别离\n"])
        self.assertEqual(result.changed, 1)
        self.assertEqual([number for number, _ in result.titles], [1, 5, 9])

    def test_a_title_whose_name_alone_changes_is_listed_by_its_name(self):
        lines = lines_of(
            "第一章 初见\n\n　　她推开门，屋里没有人。\n\n"
            "第二章\n　　再见\n\n　　他走了，再也没有回来。\n\n"
            "第三章 别离\n\n　　天亮了，雨也停了。\n"
        )

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.lines[4:6], ["第二章\n", "再见\n"])
        self.assertEqual((result.changed, result.changed_titles), (1, [(6, "　　再见\n")]))

    def test_chapter_numbers_out_of_sequence_stay_body_text(self):
        lines = lines_of(
            "　　第一章\n正文。\n第九章\n　　第二章\n正文。\n　　第三章\n正文。\n"
        )

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.lines[2], "第九章\n")
        self.assertEqual(result.out_of_sequence, [(3, "第九章\n")])
        self.assertEqual(result.changed, 0)

    def test_numbered_headings_count_only_when_asked(self):
        lines = lines_of("正文。\n  2024 前言\n正文。\n2025 方法\n正文。\n2026 结果\n正文。\n")

        self.assertEqual(core.standardize_title_indent(lines).titles, [])

        result = core.standardize_title_indent(lines, numbered=True)
        self.assertEqual(result.indent, "")
        self.assertEqual(result.lines[1], "2024 前言\n")

    def test_text_without_titles_is_unchanged(self):
        lines = lines_of("正文一。\n正文二。")

        result = core.standardize_title_indent(lines)

        self.assertEqual((result.lines, result.titles, result.changed), (lines, [], 0))

    def test_trailing_text_and_line_endings_are_kept(self):
        lines = lines_of("　　第一章 初见\r\n正文。\r\n第二章 再见 \r正文。\r　　第三章 别离\n正文。")

        result = core.standardize_title_indent(lines)

        self.assertEqual(result.lines[2], "　　第二章 再见 \r")
        self.assertEqual(result.lines[5], "正文。")


class CommandLineTests(unittest.TestCase):
    def run_main(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = core.main(argv)
        return code, out.getvalue(), err.getvalue()

    def test_default_output_path(self):
        self.assertEqual(core.default_output_path("书.txt"), "书_title_indent.txt")
        self.assertEqual(core.default_output_path("书"), "书_title_indent.txt")

    def test_writes_the_result_next_to_the_input(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "书.txt")
            original = "　　第一章\r\n正文。\r\n第二章\r\n正文。\r\n　　第三章\r\n正文。\r\n"
            source.write_bytes(original.encode("gb18030"))

            code, out, _ = self.run_main([str(source)])

            output = Path(temp_dir, "书_title_indent.txt")
            self.assertEqual(code, 0)
            self.assertEqual(
                output.read_bytes().decode("utf-8"),
                "　　第一章\r\n正文。\r\n　　第二章\r\n正文。\r\n　　第三章\r\n正文。\r\n",
            )
            self.assertEqual(source.read_bytes(), original.encode("gb18030"))
            self.assertIn("最常用的缩进：2 个全角空格（2 个），已统一 1 个标题", out)

    def test_consistent_titles_write_nothing(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "书.txt")
            source.write_text("第一章\n正文。\n第二章\n正文。\n", encoding="utf-8")
            target = os.path.join(temp_dir, "out.txt")

            code, out, _ = self.run_main([str(source), "-o", target])

            self.assertEqual(code, 0)
            self.assertIn("标题缩进已一致", out)
            self.assertFalse(os.path.exists(target))

    def test_the_input_is_never_written_over(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "书.txt")
            source.write_text("第一章\n正文。\n　　第二章\n正文。\n", encoding="utf-8")
            before = source.read_bytes()

            code, _, err = self.run_main([str(source), "-o", str(source)])

            self.assertEqual((code, source.read_bytes()), (1, before))
            self.assertIn("输出路径不能与输入文件相同", err)

    def test_named_encoding_is_used(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "书.txt")
            source.write_bytes("第一章\n內文。\n　　第二章\n內文。\n".encode("big5"))

            code, _, _ = self.run_main([str(source), "--encoding", "big5"])

            self.assertEqual(code, 0)
            self.assertEqual(
                Path(temp_dir, "书_title_indent.txt").read_text(encoding="utf-8"),
                "第一章\n內文。\n第二章\n內文。\n",
            )

    def test_missing_file_is_reported(self):
        code, _, err = self.run_main(["missing.txt"])

        self.assertEqual(code, 1)
        self.assertIn("找不到文件", err)

    def test_no_titles_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "书.txt")
            source.write_text("正文。\n", encoding="utf-8")

            code, out, _ = self.run_main([str(source)])

            self.assertEqual(code, 1)
            self.assertIn("没有找到章节标题", out)

    def test_out_of_sequence_numbers_are_noted(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir, "书.txt")
            source.write_text(
                "第一章\n正文。\n第九章\n　　第二章\n正文。\n第三章\n正文。\n", encoding="utf-8"
            )

            _, _, err = self.run_main([str(source)])

            self.assertIn("第 3 行“第九章”章节号不按顺序", err)


if __name__ == "__main__":
    unittest.main()
