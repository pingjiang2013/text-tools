# -*- coding: utf-8 -*-
import unittest

import title_spacing


def is_chapter_title(line, numbered=False, next_line=None):
    """Whether title spacing takes line as a title when next_line follows it."""
    lines = [line] if next_line is None else [line, next_line]
    spans, _ = title_spacing.find_chapter_title_spans(lines, numbered)
    return any(first == 0 for first, _ in spans)


class ChapterTitleTests(unittest.TestCase):
    def test_chapter_titles(self):
        for line in (
            "第一章 初见",
            "第一章春天",
            "第3回　风起\r\n",
            "　　第五章　决战\n",
            "卷一 风起",
            "第二卷 第三章 风起",
            "第十二节",
            "第三章 少年英雄初出江湖遇高人",  # A long name.
            "第五章 风起，云涌",
            "序",
            "楔子 往事",
            "后记",
            "（一）概述",
            "（1）初见",
            "01 初见",
            "3 个人去了",
            "02 你是谁？",
            "1. 前言",
            "1.〔前言）",
            "2．〔机械复制〕",
            "一、概述",
            "（一）",  # A bracketed number alone, as fix_text_linebreaks takes it.
        ):
            with self.subTest(line=line):
                self.assertTrue(is_chapter_title(line))

    def test_lines_that_are_not_chapter_titles(self):
        for line in (
            "",
            "　　\n",
            "她推开门。",
            "2024 大事记",  # A numbered heading.
            "2024",  # A bare number.
            "3 个人去了。",
            "01 初见，",
            "01 他说：“走吧”",
            "第一章 初见 她推开门。",  # Body text after the title.
            "第一章 初见 他说：“走吧。”",
            "第一章 初见 这一段正文没有标点但是非常非常长，长得不像是一个章节标题的名字",
            "第一回合 开始",  # pattern_based_title_check's blacklists still apply.
            "第三节课开始了",
            "第一章由此开始",
            "引子里面有毒",
        ):
            with self.subTest(line=line):
                self.assertFalse(is_chapter_title(line))

    def test_numbered_headings_count_only_when_asked_for(self):
        for line in ("2024 大事记", "（2024）大事记", "1.5倍速"):
            with self.subTest(line=line):
                self.assertFalse(is_chapter_title(line))
                self.assertTrue(is_chapter_title(line, numbered=True))

    def test_bare_numbers_and_sentences_never_count(self):
        for line in (
            "78",
            "2024",
            "2001.12",
            "9 787507413694",
            "一",
            "1.生产力的再生产，",
            "2.现存生产关系的再生产。",
            # Wrapped lines of OCR text that begin with a number.
            "1892 年7月15日，瓦尔特本雅明出生于柏林",
            "1.所有国家机器都是既靠暴力又靠意识形态",
            "（1）“描述的理论”毫无疑问是理论",
        ):
            with self.subTest(line=line):
                self.assertFalse(is_chapter_title(line, numbered=True))


    def test_a_long_name_follows_fix_text_linebreaks_rule(self):
        name = "少" * 30
        self.assertTrue(is_chapter_title("第一章 你究竟是谁？"))
        self.assertTrue(is_chapter_title("第一章 " + name))
        self.assertFalse(is_chapter_title("第一章 " + name + "年"))
        self.assertFalse(is_chapter_title("第一章 “初见”与重逢"))

    def test_a_long_name_continued_on_the_next_line_is_body_text(self):
        line = "第五章 风起，云涌\n"
        self.assertTrue(is_chapter_title(line, next_line="\n"))
        self.assertTrue(is_chapter_title(line, next_line="　　她推开门。\n"))
        self.assertFalse(is_chapter_title(line, next_line="她推开门。\n"))
        # A short name is no part of the body, whatever follows it.
        self.assertTrue(is_chapter_title("第五章 风起\n", next_line="她推开门。\n"))


def chapters_left_out(*titles):
    """Line numbers of the titles left as body text, with body lines between."""
    lines = []
    for title in titles:
        lines += [title + "\n", "正文。\n"]
    result = title_spacing.add_title_spacing(lines)
    return [lines[number - 1].strip() for number, _ in result.out_of_sequence]


class SequenceTests(unittest.TestCase):
    def test_a_number_out_of_place_is_body_text(self):
        self.assertEqual(chapters_left_out("第一章", "第二章", "第九章", "第三章"), ["第九章"])

    def test_the_first_may_not_exceed_the_next(self):
        self.assertEqual(chapters_left_out("第九章", "第一章", "第二章"), ["第九章"])

    def test_the_last_may_only_restart_at_one(self):
        self.assertEqual(chapters_left_out("第一章", "第二章", "第三章", "第二章"), ["第二章"])
        self.assertEqual(chapters_left_out("第一章", "第二章", "第一章"), [])

    def test_a_repeated_number_is_kept(self):
        self.assertEqual(chapters_left_out("第三章（上）", "第三章（下）", "第四章"), [])

    def test_numbering_restarts_after_a_contents_list(self):
        self.assertEqual(
            chapters_left_out("第一章", "第二章", "第三章", "第一章", "第二章", "第三章"), []
        )

    def test_a_volume_restarts_the_numbering(self):
        self.assertEqual(
            chapters_left_out("卷一 风起", "第一章", "第二章", "卷二 云涌", "第一章", "第二章"), []
        )
        self.assertEqual(
            chapters_left_out("第一卷 风起 第一章 开始", "第二章", "第二卷 云涌 第一章 再起", "第二章"),
            [],
        )

    def test_only_the_main_chapter_unit_is_checked(self):
        # 节 restarts in each 章, and is not the chapter unit here.
        self.assertEqual(
            chapters_left_out("第一章", "第一节", "第二节", "第二章", "第一节", "第二节"), []
        )

    def test_volumes_are_the_chapters_when_nothing_else_is(self):
        self.assertEqual(chapters_left_out("第一卷", "第二卷", "第七卷", "第三卷"), ["第七卷"])

    def test_titles_without_a_number_are_not_checked(self):
        self.assertEqual(chapters_left_out("楔子", "第一章", "第二章", "后记"), [])

    def test_a_title_left_out_gets_no_empty_lines(self):
        lines = ["第一章\n", "正文。\n", "第九章\n", "正文。\n", "第二章\n", "正文。\n"]
        result = title_spacing.add_title_spacing(lines)
        self.assertEqual([number for number, _ in result.titles], [1, 5])
        self.assertEqual(result.out_of_sequence, [(3, "第九章\n")])
        self.assertNotIn("\n", result.lines[2:4])


class AddTitleSpacingTests(unittest.TestCase):
    def test_a_chapter_number_and_its_name_stay_together(self):
        result = title_spacing.add_title_spacing(["正文。\n", "第一章\n", "初见\n", "　　正文。\n"])

        self.assertEqual(
            result.lines, ["正文。\n", "\n", "第一章\n", "初见\n", "\n", "　　正文。\n"]
        )
        self.assertEqual(result.titles, [(2, "第一章　初见\n")])
        self.assertEqual(result.added, 2)

    def test_a_name_after_one_blank_line_is_still_the_name(self):
        result = title_spacing.add_title_spacing(["第一章\n", "\n", "初见\n", "　　正文。\n"])

        self.assertEqual(result.lines, ["第一章\n", "\n", "初见\n", "\n", "　　正文。\n"])
        self.assertEqual(result.titles, [(1, "第一章　初见\n")])

    def test_a_sentence_after_a_chapter_number_is_not_its_name(self):
        result = title_spacing.add_title_spacing(["第一章\n", "她推开门。\n"])

        self.assertEqual(result.lines, ["第一章\n", "\n", "她推开门。\n"])
        self.assertEqual(result.titles, [(1, "第一章\n")])

    def test_english_titles(self):
        result = title_spacing.add_title_spacing(
            ["It ended.\n", "CHAPTER I\n", "The Period\n", "\n", "It was the best of times.\n",
             "Chapter 2: The Mail\n", "It was the Dover road.\n"]
        )
        self.assertEqual(
            result.lines,
            ["It ended.\n", "\n", "CHAPTER I\n", "The Period\n", "\n", "It was the best of times.\n",
             "\n", "Chapter 2: The Mail\n", "\n", "It was the Dover road.\n"],
        )
        self.assertEqual(result.titles, [(2, "CHAPTER I The Period\n"), (6, "Chapter 2: The Mail\n")])

    def test_title_lines_include_the_name(self):
        lines = ["第一章\n", "初见\n", "　　正文。\n", "第二章 云涌\n", "　　正文。\n"]
        self.assertEqual(title_spacing.find_chapter_titles(lines), ([0, 1, 3], []))

    def test_a_title_whose_name_runs_on_is_left_alone(self):
        lines = ["第五章 风起，云涌\n", "她推开门。\n"]
        self.assertEqual(title_spacing.add_title_spacing(lines).titles, [])

    def test_empty_lines_go_above_and_below_each_title(self):
        result = title_spacing.add_title_spacing(["正文一\n", "第一章 初见\n", "正文二\n"])

        self.assertEqual(result.lines, ["正文一\n", "\n", "第一章 初见\n", "\n", "正文二\n"])
        self.assertEqual(result.titles, [(2, "第一章 初见\n")])
        self.assertEqual(result.added, 2)

    def test_existing_empty_lines_are_kept_not_doubled(self):
        lines = ["正文一\n", "　\n", "第一章 初见\n", "\n", "\n", "正文二\n"]

        result = title_spacing.add_title_spacing(lines)

        self.assertEqual(result.lines, lines)
        self.assertEqual(result.added, 0)

    def test_titles_in_a_row_share_one_empty_line(self):
        result = title_spacing.add_title_spacing(["第一卷 风起\n", "第一章 初见\n", "正文\n"])

        self.assertEqual(result.lines, ["第一卷 风起\n", "\n", "第一章 初见\n", "\n", "正文\n"])

    def test_nothing_is_added_above_the_first_line_or_below_the_last(self):
        result = title_spacing.add_title_spacing(["第一章\n", "正文。\n", "后记"])

        self.assertEqual(result.lines, ["第一章\n", "\n", "正文。\n", "\n", "后记"])

    def test_added_lines_use_the_line_endings_beside_them(self):
        result = title_spacing.add_title_spacing(["正文一\r\n", "第一章\r\n", "正文二"])

        self.assertEqual(result.lines, ["正文一\r\n", "\r\n", "第一章\r\n", "\r\n", "正文二"])

    def test_a_title_kept_its_indent(self):
        result = title_spacing.add_title_spacing(["正文\n", "　　第五章　决战\n", "正文\n"])

        self.assertIn("　　第五章　决战\n", result.lines)

    def test_text_without_titles_is_unchanged(self):
        lines = ["2024 概述\n", "2024\n", "正文。"]

        self.assertEqual(title_spacing.add_title_spacing(lines), (lines, [], 0, [], [], set()))

    def test_numbered_headings_are_spaced_when_asked_for(self):
        lines = ["正文\n", "2024 前言\n", "正文\n"]

        self.assertEqual(title_spacing.add_title_spacing(lines).added, 0)
        self.assertEqual(title_spacing.add_title_spacing(lines, numbered=True).added, 2)

    def test_an_empty_file(self):
        self.assertEqual(title_spacing.add_title_spacing([]), ([], [], 0, [], [], set()))

    def test_default_output_path(self):
        self.assertEqual(title_spacing.default_output_path("书.txt"), "书_spaced.txt")
        self.assertEqual(title_spacing.default_output_path("书"), "书_spaced.txt")


if __name__ == "__main__":
    unittest.main()
