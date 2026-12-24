# -*- coding: utf-8 -*-
import unittest

from text_title_helpers import (
    is_decorative_line,
    is_label_title,
    is_markdown_title,
    is_short_standalone_line,
    is_structural_title_line,
    is_title_line,
    keeps_whole_heading,
    leading_indent,
)


class TextTitleHelpersTests(unittest.TestCase):
    def test_leading_indent(self):
        self.assertEqual(leading_indent("　　第一章\r\n"), "　　")
        self.assertEqual(leading_indent(" \t第一章"), " \t")
        self.assertEqual(leading_indent("第一章\n"), "")
        self.assertEqual(leading_indent("　\n"), "　")
        self.assertEqual(leading_indent("\n"), "")

    def test_markdown_title(self):
        self.assertTrue(is_markdown_title("  ## 第二章  "))
        self.assertFalse(is_markdown_title("##"))

    def test_label_title(self):
        self.assertTrue(is_label_title("作者：张三"))
        self.assertTrue(is_label_title("  内容简介: 一段介绍"))
        self.assertFalse(is_label_title("作者张三"))

    def test_decorative_line(self):
        self.assertTrue(is_decorative_line("* * *"))
        self.assertTrue(is_decorative_line("───"))
        self.assertTrue(is_decorative_line("~~~"))
        self.assertFalse(is_decorative_line("--"))
        self.assertFalse(is_decorative_line("--- 正文"))

    def test_short_standalone_line(self):
        self.assertTrue(is_short_standalone_line("书名"))
        self.assertFalse(is_short_standalone_line("未完，"))
        self.assertFalse(is_short_standalone_line("一句完整的话。"))
        self.assertFalse(is_short_standalone_line("这是一段长度超过二十四个字符的正文，因此不能当作短标题"))

    def test_tilde_terminates_short_standalone_line(self):
        for marker in ("~", "～"):
            with self.subTest(marker=marker):
                self.assertFalse(is_short_standalone_line("短文本" + marker))

    def test_structural_title_requires_blank_context_for_short_line(self):
        self.assertTrue(is_structural_title_line("书名", prev_blank=True))
        self.assertTrue(is_structural_title_line("书名", next_blank=True))
        self.assertFalse(is_structural_title_line("书名"))
        self.assertTrue(is_structural_title_line("# 标题"))


class TitleLineTests(unittest.TestCase):
    def test_chapter_title_counts_anywhere(self):
        self.assertTrue(is_title_line("　　第一章　初见"))
        self.assertTrue(is_title_line("第一章", continues_body=True))

    def test_rejected_chapter_candidate_is_never_a_title(self):
        # The short-line fallback would accept it beside a blank line.
        self.assertFalse(is_title_line("第一回合", prev_blank=True, next_blank=True))

    def test_structural_title_counts_anywhere(self):
        self.assertTrue(is_title_line("# 标题", continues_body=True))

    def test_short_line_counts_only_beside_a_blank_line(self):
        self.assertFalse(is_title_line("书名"))
        self.assertTrue(is_title_line("书名", prev_blank=True))
        self.assertFalse(is_title_line("书名", prev_blank=True, continues_body=True))

    def test_blank_line_is_not_a_title(self):
        self.assertFalse(is_title_line("　　", prev_blank=True))



class KeepsWholeHeadingTests(unittest.TestCase):
    def test_short_name_on_its_own_line(self):
        for next_line in (None, "", "　　她推开门。"):
            with self.subTest(next_line=next_line):
                self.assertTrue(keeps_whole_heading("风起，云涌", next_line))
        self.assertTrue(keeps_whole_heading("你究竟是谁？"))

    def test_name_continued_on_the_next_line(self):
        self.assertFalse(keeps_whole_heading("风起，云涌", "她推开门。"))

    def test_sentence_like_text_is_body(self):
        for text in ("她推开门。", "他说“走吧”", "风起，", "少" * 31, ""):
            with self.subTest(text=text):
                self.assertFalse(keeps_whole_heading(text))


if __name__ == "__main__":
    unittest.main()
