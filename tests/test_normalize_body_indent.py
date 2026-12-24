# -*- coding: utf-8 -*-
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

from normalize_body_indent import indent_body, main
from text_title_helpers import PARAGRAPH_INDENT


class NormalizeBodyIndentTests(unittest.TestCase):
    def test_keeps_pattern_and_structural_titles_unindented(self):
        lines = [
            "第一章 开始\n",
            "# Markdown 标题\n",
            "作者：张三\n",
            "***\n",
            "\n",
            "书名\n",
            "\n",
            "这是正文。\n",
        ]

        result = indent_body(lines)

        self.assertEqual(
            result.lines,
            [
                "第一章　开始\n",
                "# Markdown 标题\n",
                "作者：张三\n",
                "***\n",
                "\n",
                "书名\n",
                "\n",
                PARAGRAPH_INDENT + "这是正文。\n",
            ],
        )
        self.assertEqual((result.body, result.titles_changed), (1, 1))
        self.assertEqual([number for number, _ in result.titles], [1, 2, 3, 4, 6])
        self.assertEqual(result.titles[0], (1, "第一章 开始\n"))  # As it was.

    def test_headings_are_spaced_as_the_line_break_fixer_writes_them(self):
        lines = [
            "第一章  初见 \r\n",
            "　　正文。\r\n",
            "  第二章 离别 他走了。\n",
            "1. 前言\n",
            "正文。\n",
            "斗破苍穹 第三章 陨落的天才\n",
            "正文。\n",
            "Chapter 4: The Journey\n",
            "第一卷 风起 第五章 云涌",
        ]

        result = indent_body(lines)

        self.assertEqual(
            result.lines,
            [
                "第一章　初见\r\n",
                "　　正文。\r\n",
                "  第二章　离别　他走了。\n",  # Indent and body stay on the line.
                "1.　前言\n",
                "　　正文。\n",
                "斗破苍穹　第三章　陨落的天才\n",
                "　　正文。\n",
                "Chapter 4: The Journey\n",  # English keeps its spaces.
                "第一卷　风起　第五章　云涌",
            ],
        )
        self.assertEqual((result.titles_changed, result.changed), (5, 2))
        self.assertEqual(indent_body(result.lines).lines, result.lines)

    def test_a_name_on_the_next_line_stays_on_its_own(self):
        lines = ["第一章 \n", "风起 云涌\n", "　　她推开门。\n"]

        result = indent_body(lines)

        self.assertEqual(result.lines, ["第一章\n", "风起 云涌\n", "　　她推开门。\n"])
        self.assertEqual(result.titles_changed, 1)

    def test_rejected_pattern_candidate_is_indented_as_body(self):
        lines = ["\n", "第一回合开始\n", "\n"]

        result = indent_body(lines)

        self.assertEqual(result.lines, ["\n", PARAGRAPH_INDENT + "第一回合开始\n", "\n"])
        self.assertEqual((result.body, result.titles), (1, []))

    def test_chapter_name_on_the_next_line_stays_a_title(self):
        lines = ["第一章\n", "初见\n", "　　她推开门。\n"]

        result = indent_body(lines)

        self.assertEqual(result.lines, ["第一章\n", "初见\n", "　　她推开门。\n"])
        self.assertEqual(result.titles, [(1, "第一章\n"), (2, "初见\n")])
        self.assertEqual((result.body, result.changed), (1, 0))

    def test_chapter_out_of_sequence_is_indented_as_body(self):
        lines = ["第一章\n", "正文。\n", "第九章\n", "正文。\n", "第二章\n", "正文。\n"]

        result = indent_body(lines)

        self.assertEqual(result.lines[2], PARAGRAPH_INDENT + "第九章\n")
        self.assertEqual(len(result.titles), 2)
        self.assertEqual(result.out_of_sequence, [(3, "第九章\n")])

    def test_short_first_line_of_a_wrapped_paragraph_is_body(self):
        # Beside a blank line, but the paragraph it starts is cut by hard wrapping.
        lines = [
            "\n",
            "　　桌上摊着书\n",
            "那一页字迹已经模糊。\n",
        ]

        result = indent_body(lines)

        self.assertEqual(result.lines[1], PARAGRAPH_INDENT + "桌上摊着书\n")
        self.assertEqual(result.titles, [])

    def test_every_indent_becomes_two_full_width_spaces_and_endings_stay(self):
        lines = [
            "第一章\r\n",
            "　　已经对了。\r\n",
            "  半角空格开头的一行。\r",
            "\t制表符开头的一行。\n",
            "　\n",
            "　　　缩进太多的一行。\n",
            "没有缩进的最后一行。",
        ]

        result = indent_body(lines)

        self.assertEqual(
            result.lines,
            [
                "第一章\r\n",
                "　　已经对了。\r\n",
                "　　半角空格开头的一行。\r",
                "　　制表符开头的一行。\n",
                "　\n",  # Only spaces: a blank line, left as it is.
                "　　缩进太多的一行。\n",
                "　　没有缩进的最后一行。",
            ],
        )
        self.assertEqual((result.body, result.changed), (5, 4))


class CommandLineTests(unittest.TestCase):
    def test_writes_utf8_keeps_line_endings_and_notes_numbers_out_of_sequence(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "书.txt")
            with open(source, "wb") as f:
                f.write("第一章\r\n正文。\r\n第九章\r\n第二章 离别\r\n　　正文。\r\n".encode("gb18030"))
            stdout, stderr = io.StringIO(), io.StringIO()

            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = main([source])

            with open(os.path.join(folder, "书_indented.txt"), "rb") as f:
                written = f.read()
        self.assertEqual(code, 0)
        self.assertEqual(
            written,
            "第一章\r\n　　正文。\r\n　　第九章\r\n第二章　离别\r\n　　正文。\r\n".encode("utf-8"),
        )
        self.assertIn("第 3 行“第九章”章节号不按顺序，当作正文", stderr.getvalue())
        self.assertIn("已规范正文 3 行（改动 2 行）；保留标题 2 行，其中 1 行调整了空格，以及空行。", stdout.getvalue())

    def test_named_encoding_is_used(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "书.txt")
            with open(source, "wb") as f:
                f.write("內文。\n".encode("big5"))

            with redirect_stdout(io.StringIO()):
                code = main([source, "--encoding", "big5"])

            with open(os.path.join(folder, "书_indented.txt"), encoding="utf-8") as f:
                self.assertEqual((code, f.read()), (0, "　　內文。\n"))

    def test_refuses_to_overwrite_the_input(self):
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "书.txt")
            with open(source, "w", encoding="utf-8") as f:
                f.write("正文。\n")
            stderr = io.StringIO()

            with redirect_stdout(io.StringIO()), redirect_stderr(stderr):
                code = main([source, "-o", source])

            with open(source, encoding="utf-8") as f:
                self.assertEqual(f.read(), "正文。\n")
        self.assertEqual(code, 1)
        self.assertIn("输出路径不能与输入文件相同", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
