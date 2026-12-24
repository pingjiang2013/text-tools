# -*- coding: utf-8 -*-
import random
import unittest

import chapter_numbers
import fix_text_linebreaks
import title_spacing
from chapter_numbers import chinese_number
from title_classifier import (
    BARE_NUMBER,
    CHAPTER,
    CHAPTER_WITH_BODY,
    NUMBERED,
    NUMBERED_LONG,
    OUT_OF_SEQUENCE,
    STRUCTURAL,
    classify,
    classify_text,
    find_titles,
    lines_are_paragraphs,
)


def compact(text):
    return "".join(text.split())


def kinds(lines):
    """{line text: kind} for the titles classify finds."""
    return {lines[title.first]: title.kind for title in classify(lines) if title}


class ClassifyTextTests(unittest.TestCase):
    def test_kinds_of_single_lines(self):
        for text, kind in (
            ("第一章 初见", CHAPTER),
            ("楔子", CHAPTER),
            ("二十章", CHAPTER),
            ("（一）", CHAPTER),
            ("第五章 你究竟是谁？", CHAPTER),
            ("第一章 初见 她推开门。", CHAPTER_WITH_BODY),
            ("【01】", CHAPTER),
            ("【 ０２ 】", CHAPTER),
            ("【一】", CHAPTER),
            ("【1000】", CHAPTER),
            ("【第一章】", CHAPTER),
            ("【第一章】初见", CHAPTER),
            ("【第一章】说书人", CHAPTER),
            ("【卷二】 风起", CHAPTER),
            ("上卷", CHAPTER),
            ("中卷 风起", CHAPTER),
            ("下卷：云涌", CHAPTER),
            ("上卷 起源", CHAPTER),
            ("【上卷】", CHAPTER),
            ("【下卷】 云涌", CHAPTER),
            ("上卷 第一章 风起！", CHAPTER),
            ("【第一章】初见 她推开门。", CHAPTER_WITH_BODY),
            ("【01】初见", CHAPTER),
            ("【01】 初见", CHAPTER),
            ("【01】：初见", CHAPTER),
            ("【一】那年夏天我们一起走过的路", CHAPTER),
            ("（01）初见", CHAPTER),
            ("(12) 初见", CHAPTER),
            ("（０３）：初见", CHAPTER),
            ("（123）那年夏天我们一起走过的路", CHAPTER),
            ("（01）他推开门，屋里没有人。", NUMBERED_LONG),
            ("（1）苹果", CHAPTER),
            ("（2024）大事记", NUMBERED),
            ("（一）“概述”", NUMBERED),
            ("（1）“描述的理论”毫无疑问是理论", NUMBERED_LONG),
            ("【01】02", NUMBERED),
            ("【2024】大事记", NUMBERED),
            ("【2024】", BARE_NUMBER),
            ("1. 前言", CHAPTER),
            ("2．前言", CHAPTER),
            ("一、概述", CHAPTER),
            ("（一）概述", CHAPTER),
            ("1.〔膜拜价值与展示价值）", CHAPTER),
            ("1.所有国家机器都是既靠暴力又靠意识形态", NUMBERED_LONG),
            ("2024", BARE_NUMBER),
            ("2001.12", BARE_NUMBER),
            ("1.", BARE_NUMBER),
            ("一、二", BARE_NUMBER),
            ("1.5倍速", NUMBERED),
            ("1. 5倍速", NUMBERED),
            ("2024、大事记", NUMBERED),
            ("2024 大事记", NUMBERED),
            ("01 初见", CHAPTER),
            ("01　初见", CHAPTER),
            ("3 个人去了", CHAPTER),
            ("01初见", CHAPTER),
            ("０１初见", CHAPTER),
            ("001初见", CHAPTER),
            ("10初见", CHAPTER),
            ("1初见", CHAPTER),
            ("1天空之城", CHAPTER),
            ("12月光", CHAPTER),
            ("3回忆", CHAPTER),
            ("５时光", CHAPTER),
            ("2天才", CHAPTER),
            ("９离别", CHAPTER),
            ("3你是谁？", CHAPTER),
            ("0初见", CHAPTER),
            ("１０初见", CHAPTER),
            ("100重逢", CHAPTER),
            ("01你究竟是谁？", CHAPTER),
            ("01《长夜》 上", CHAPTER),
            ("01那年夏天我们一起走过的路", CHAPTER),
            ("三 初见", CHAPTER),
            ("01 你究竟是谁？", CHAPTER),
            ("01 快跑!", CHAPTER),
            ("01 风起，云涌", CHAPTER),
            ("01 初见（上）", CHAPTER),
            ("01 《长夜》", CHAPTER),
            ("01 那年夏天我们一起走过的路", CHAPTER),
        ):
            with self.subTest(text=text):
                self.assertEqual(classify_text(text).kind, kind)

    def test_body_text_is_no_numbered_title(self):
        for text in ("她推开门。", "第三章里他终于明白了", "第一回合", "# 附录", "作者：张三",
                     "【公告】", "【公告】今天不更新", "【01】他推开门，屋里没有人。", "[01]", "［01］", "〔01〕",
                     "01 初见。", "01 初见，", "01 初见、", "01 初见；", "01 初见：", "01 初见……", "01 初见.", "01 初见,",
                     "01 “初见”", "01 「初见」", "01 “你是谁？”", "01 他走了。你是谁？", "01 ，初见",
                     "01初见。", "01初见，", "01“初见”", "01，初见", "08年5月", "05月", "3个人去了", "10初见。", "10月的雨",
                     "15分钟后", "20多岁的女人", "30个人",
                     "1初见。", "1“初见”", "5月初", "5月1日", "0点钟", "3只猫", "2部电影", "3回合", "3天后", "3天下来", "2日出发", "5月下旬", "3天才回来", "3天使用", "80年代", "1节课", "12只猫",
                     "2024年", "08:30", "0571-8888", "05%的人"):
            with self.subTest(text=text):
                self.assertIsNone(classify_text(text))

    def test_a_long_name_continued_on_the_next_line_is_body(self):
        self.assertEqual(classify_text("第五章 风起，云涌", "她推开门。").kind, CHAPTER_WITH_BODY)
        self.assertEqual(classify_text("第五章 风起，云涌", "　　她推开门。").kind, CHAPTER)
        self.assertEqual(
            classify_text("【01】那年夏天我们一起走过的路", "上没有一个人。").kind, NUMBERED_LONG)

    def test_a_spaced_number_with_a_question_is_whole_whatever_follows(self):
        kind = classify_text("01 你究竟是谁？ 快说！", "她推开门。")
        self.assertEqual((kind.kind, kind.title, kind.body), (CHAPTER, "01　你究竟是谁？　快说！", ""))
        # A long name continued on the next line is wrapped body text.
        self.assertEqual(
            classify_text("01 那年夏天我们一起走过的路", "上没有一个人。").kind, NUMBERED_LONG)

    def test_english_and_lead_in_headings_are_chapters(self):
        for text, number_only in (
            ("Chapter 12: The Journey", False), ("CHAPTER IV", True), ("Part 2 Chapter 5", True),
            ("Prologue", True), ("斗破苍穹 第一章 陨落的天才", False), ("卷一百零八", True),
        ):
            with self.subTest(text=text):
                kind = classify_text(text)
                self.assertEqual((kind.kind, kind.number_only), (CHAPTER, number_only))
        self.assertIsNone(classify_text("Chapter 2 was the hardest to write."))


class ClassifyTests(unittest.TestCase):
    def test_structural_lines_need_the_text_around_them(self):
        lines = ["# 附录", "作者：张三", "***", "", "书名", "", "她推开门。"]
        self.assertEqual(
            kinds(lines),
            {"# 附录": STRUCTURAL, "作者：张三": STRUCTURAL, "***": STRUCTURAL, "书名": STRUCTURAL},
        )

    def test_a_hard_wrapped_line_starting_with_a_number_is_body(self):
        full = "此旅游的游客越来越多，难得今天李叔还能和我们一起悠闲地坐在餐厅吃晚"
        wrapped = "    6 月的H 市已经开始热起来了，沿海城市特有的闷热已经初见端倪，随着到"
        lines = [full, full, wrapped, full, "饭。"]

        self.assertEqual(classify(lines), [None] * 5)

    def test_a_number_alone_after_a_sentence_cut_off_is_body(self):
        # "打开一看" broken around its 一: a heading never follows a cut-off sentence.
        for before in ("　　她从抽屉里取出那只盒子，打开", "　　她想了想，", "He paused, then"):
            with self.subTest(before=before):
                lines = [before, "一", "　　看，里面什么也没有。", "　　她又把盒子放了回去。"]
                self.assertNotIn("一", kinds(lines))

    def test_a_number_alone_after_a_finished_line_or_a_label_stays(self):
        for before in ("　　她把盒子放了回去。", "作者：张三", ""):
            with self.subTest(before=before):
                lines = [before, "一", "　　看，里面什么也没有。", "　　她又把盒子放了回去。"]
                self.assertEqual(kinds(lines)["一"], BARE_NUMBER)

    def test_a_page_number_between_two_pages_stays_a_number(self):
        # Left by a PDF: the page ends mid-sentence, then its number and a blank.
        lines = ["　　他避开同事，奔向茶水间。他把烟", "5", "", "掏出来，又放了回去。"]
        self.assertEqual(kinds(lines)["5"], BARE_NUMBER)

    def test_a_numbered_line_not_cut_by_wrapping_stays_a_title(self):
        full = "此旅游的游客越来越多，难得今天李叔还能和我们一起悠闲地坐在餐厅吃晚"
        wrapped = "    6 月的H 市已经开始热起来了，沿海城市特有的闷热已经初见端倪，随着到"
        for following in ("　　" + full, ""):
            with self.subTest(following=following):
                lines = [full, full, wrapped, following, full, "饭。"]
                self.assertIsNotNone(classify(lines)[2])
        short = "    6 月的H 市已经开始热起来了，沿海城市特有的闷热"
        self.assertEqual(classify([full, full, short, full, "饭。"])[2].kind, NUMBERED_LONG)

    def test_a_chapter_number_takes_its_name(self):
        titles = classify(["第一章", "初见", "　　正文。"])
        self.assertEqual(titles[0].kind, CHAPTER)
        self.assertEqual((titles[0].first, titles[0].last, titles[0].text), (0, 1, "第一章　初见"))
        self.assertIsNone(titles[1])

    def test_a_name_followed_by_unindented_paragraphs(self):
        # Each line is a paragraph of its own, so the one after the name can't
        # be the rest of the name's line.
        lines = [
            "第一章", "初见", "他推开门，屋里没有人。", "她在窗前站了很久。",
            "第二章", "离别", "第二天早上，他离开了这座城市。",
        ]
        self.assertEqual(
            [(title.first, title.last, title.text) for title in classify(lines) if title],
            [(0, 1, "第一章　初见"), (4, 5, "第二章　离别")],
        )
        english = ["CHAPTER I", "The Period", "It was the best of times, it was the worst of times."]
        self.assertEqual(classify(english)[0].text, "CHAPTER I The Period")
        # Among paragraphs, a line that ends like one is the first paragraph.
        first_paragraph = ["Chapter 1", "Call me Ishmael.", "Some years ago, I went to sea."]
        self.assertEqual(classify(first_paragraph)[0].last, 0)

    def test_no_name_from_lines_broken_at_arbitrary_points(self):
        for lines in (
            ["第一章", "那天下午他推开", "门，屋里没有人，只有一盏", "灯还亮着，照着桌上那封没有", "拆开的信。"],
            ["第一章", "那天下午", "他推开门屋里没有人只", "有一盏灯还亮着照着桌", "上那封没有拆开的信"],
            ["CHAPTER I", "The Period", "It was the best of times, it was the",
             "worst of times, it was the age of", "wisdom, it was the age of foolishness"],
        ):
            with self.subTest(lines[1]):
                title = classify(lines)[0]
                self.assertEqual((title.first, title.last), (0, 0))

    def test_hard_wrapped_text_needs_a_break_after_the_name(self):
        wrapped = "他推开门屋里没有人只有一盏灯还亮着照着桌上" * 4
        lines = ["第一章", "初见"] + [wrapped[i:i + 21] for i in range(0, len(wrapped), 21)] + ["那封信。"]
        title = classify(lines)[0]
        self.assertEqual((title.first, title.last), (0, 0))
        self.assertEqual(classify(["第一章", "初见", ""] + lines[2:])[0].last, 1)

    def test_each_line_a_paragraph_needs_half_the_lines_finished(self):
        self.assertTrue(lines_are_paragraphs(["第一章", "初见", "他推开门。"], None))  # 1 of 2
        self.assertTrue(lines_are_paragraphs(["Chapter 1", "Loomings", "Call me Ishmael."], None))
        self.assertFalse(lines_are_paragraphs(["第一章", "初见", "他推开门", "屋里没有人。"], None))
        self.assertFalse(lines_are_paragraphs(["初见", "他推开门。"], 40))  # Hard-wrapped.
        self.assertFalse(lines_are_paragraphs(["第一章", "", "第二章"], None))  # Headings only.

    def test_a_chapter_out_of_sequence(self):
        lines = ["第一章", "　　正文。", "第九章", "　　正文。", "第二章", "　　正文。"]
        self.assertEqual(kinds(lines)["第九章"], OUT_OF_SEQUENCE)

    def test_body_split_off_a_title(self):
        title = classify(["第一章 初见 她推开门。"])[0]
        self.assertEqual((title.text, title.body), ("第一章　初见", "她推开门。"))

    def test_an_english_chapter_number_takes_a_name_in_title_case(self):
        titles = classify(["CHAPTER I", "", "The Period", "", "It was the best of times."])
        self.assertEqual((titles[0].first, titles[0].last, titles[0].text), (0, 2, "CHAPTER I The Period"))
        self.assertEqual(classify(["CHAPTER 1", "", "Loomings.", ""])[0].text, "CHAPTER 1 Loomings.")
        self.assertEqual(
            classify(["CHAPTER I", "THE TWO POETS OF SAFFRON PARK", ""])[0].text,
            "CHAPTER I THE TWO POETS OF SAFFRON PARK",
        )

    def test_an_english_chapter_number_takes_no_sentence_for_its_name(self):
        for name in ("It was a cold day.", "It was the best of times,", "The boy who lived next door",
                     "Mr. and Mrs. Dursley, of number", "The Day the"):
            with self.subTest(name=name):
                title = classify(["Chapter 1", "", name, ""])[0]
                self.assertEqual((title.first, title.last), (0, 0))

    def test_english_chapters_out_of_sequence(self):
        lines = ["Chapter 1", "Text.", "Chapter 9", "Text.", "Chapter 2", "Text."]
        self.assertEqual(kinds(lines)["Chapter 9"], OUT_OF_SEQUENCE)
        # Each part numbers its chapters from 1 again.
        lines = ["Chapter １", "Text.", "Chapter ９", "Text.", "Chapter ２", "Text."]
        self.assertEqual(kinds(lines)["Chapter ９"], OUT_OF_SEQUENCE)
        self.assertIsNone(classify_text("Chapter ２ was the hardest to write."))
        lines = ["PART ONE", "Chapter 1", "Text.", "Chapter 2", "Text.", "PART TWO", "Chapter 1", "Text."]
        self.assertNotIn(OUT_OF_SEQUENCE, kinds(lines).values())


class FindTitlesTests(unittest.TestCase):
    LINES = [
        "作者：张三\r\n", "第一章\r\n", "初见\r\n", "\r\n", "　　她推开门，屋里没有人。\r\n", "第九章\r\n",
        "第二章 再见\r\n", "　　他走了。",
    ]

    def found(self, *kinds):
        titles, rejected = find_titles(self.LINES, *kinds)
        return [(title.kind, title.first, title.last, title.text) for title in titles], rejected

    def test_only_the_kinds_asked_for_are_found(self):
        chapters = [(CHAPTER, 1, 2, "第一章　初见"), (CHAPTER, 6, 6, "第二章　再见")]

        self.assertEqual(self.found({CHAPTER}), (chapters, [5]))
        self.assertEqual(self.found(), ([(STRUCTURAL, 0, 0, "作者：张三"), *chapters], [5]))

    def test_a_number_out_of_sequence_is_never_a_title(self):
        self.assertEqual(self.found({OUT_OF_SEQUENCE}), ([], [5]))


class NamedVolumeTests(unittest.TestCase):
    def test_not_headings(self):
        for text in ("上卷书他读完了", "下卷里写着", "下卷 他走了。", "上卷，中卷，下卷", "手上卷", "左卷"):
            with self.subTest(text=text):
                self.assertIsNone(classify_text(text))

    def test_takes_the_name_on_the_next_line(self):
        titles = [t.text for t in classify(["上卷", "风起", "", "　　他推开门。"]) if t]
        self.assertEqual(titles, ["上卷　风起"])

    def test_restarts_the_chapter_numbers(self):
        for lines in (
            ["上卷", "第一章", "第二章", "第三章", "下卷", "第一章 重逢", "第二章 离别"],
            ["上卷 第一章", "上卷 第二章", "上卷 第三章", "下卷 第一章", "下卷 第二章"],
            ["【上卷】第一章", "【上卷】第二章", "【下卷】第一章", "【下卷】第二章"],
            ["第一卷", "上卷", "下卷", "第二卷", "上卷", "下卷"],
        ):
            with self.subTest(lines=lines):
                book = [part for line in lines for part in (line, "", "　　他推开门。", "")]
                self.assertEqual([t.kind for t in classify(book) if t], [CHAPTER] * len(lines))


class BareNumberChapterTests(unittest.TestCase):
    SENTENCE = "他推开门，屋里没有人，只有一盏灯还亮着，照着桌上那封信。"  # 56 cells.

    def book(self, numbers, sizes=(6, 20, 40, 11, 70), name=None):
        lines = []
        for i, number in enumerate(numbers):
            lines += [number, *([name] if name else []), ""]
            # Lines of varied width, so there is no hard-wrap width.
            lines += ["　　" + "又" * j + self.SENTENCE for j in range(sizes[i % len(sizes)])] + [""]
        return lines

    def chapters(self, lines):
        return [title.text for title in classify(lines) if title and title.kind == CHAPTER]

    def test_numbers_that_count_up_are_chapters(self):
        for numbers in (["01", "02", "03"], ["００", "０１", "０２", "０３"], ["1", "2", "3"],
                        ["0", "1", "2"], ["001", "002", "003"],
                        [str(n) for n in range(1, 13)], [f"{n:02}" for n in range(1, 13)]):
            with self.subTest(numbers=numbers):
                self.assertEqual(self.chapters(self.book(numbers)), numbers)

    def test_numbers_that_do_not_are_not(self):
        for numbers in (["01", "02"], ["02", "03", "04"], ["01", "02", "04"], ["01", "2", "03"],
                        ["01", "02", "02", "03"], ["01", "02", "78"], ["2021", "2022", "2023"]):
            with self.subTest(numbers=numbers):
                self.assertEqual(self.chapters(self.book(numbers)), [])

    def test_chinese_numerals_that_count_up_are_chapters(self):
        for numbers in (["一", "二", "三"], ["零", "一", "二"], ["〔一〕", "〔二〕", "〔三〕"],
                        "一 二 三 四 五 六 七 八 九 十 十一 十二".split()):
            with self.subTest(numbers=numbers):
                self.assertEqual(self.chapters(self.book(numbers)), numbers)
        numbers = [chinese_number(n) for n in range(1, 113)]
        self.assertEqual(self.chapters(self.book(numbers)), numbers)

    def test_chinese_numerals_that_do_not_are_not(self):
        for numbers in (["一", "二"], ["二", "三", "四"], ["一", "二", "四"],
                        ["一", "二", "一", "二"], ["一", "2", "三"]):
            with self.subTest(numbers=numbers):
                self.assertEqual(self.chapters(self.book(numbers)), [])
        self.assertEqual(self.chapters(["一", "好。", "二", "他走了。", "三", "她笑了笑。"]), [])
        self.assertNotIn("一", self.chapters(["第一章 初见", ""] + self.book(["一", "二", "三"])))

    def test_digits_and_chinese_numerals_are_counted_apart(self):
        self.assertEqual(self.chapters(self.book(["1", "一", "2", "3"])), ["1", "2", "3"])
        self.assertEqual(self.chapters(self.book(["一", "1", "2", "二", "1", "三"])), ["一", "二", "三"])

    def test_chinese_numerals_take_the_name_on_the_next_line(self):
        self.assertEqual(
            self.chapters(self.book(["一", "二", "三"], name="初见")),
            ["一　初见", "二　初见", "三　初见"])

    def test_a_year_among_the_chapters_stays_a_number(self):
        lines = self.book(["01", "02", "2024", "03"])
        self.assertEqual(self.chapters(lines), ["01", "02", "03"])
        self.assertEqual(kinds(lines)["2024"], BARE_NUMBER)

    def test_the_name_on_the_next_line(self):
        numbers = ["01", "02", "03"]
        self.assertEqual(
            self.chapters(self.book(numbers, name="初见")), [n + "　初见" for n in numbers])
        self.assertEqual(
            self.chapters(self.book(numbers, name="The Period")),
            [n + "　The Period" for n in numbers])

    def test_explicit_chapters_rule_bare_numbers_out_but_volumes_do_not(self):
        lines = self.book(["01", "02", "03"])
        for heading in ("第一章 初见", "Chapter 1"):
            self.assertNotIn("01", self.chapters([heading, ""] + lines))
        self.assertIn("01", self.chapters(["第一卷 风起", ""] + lines))

    def test_explicit_chapters_may_go_on_from_the_numbers(self):
        for numbers in (["一", "二", "三", "第四章", "第五章"], ["1", "2", "3", "第四章 初见"],
                        ["01", "02", "03", "Chapter 4"], ["[一]", "[二]", "[三]", "第四回"],
                        ["一", "二", "三", "第六章", "第七章"],  # 四 and 五 are missing.
                        ["第一章", "第二章", "三", "四", "五"],
                        ["一", "二", "三", "第六章", "第七章", "八", "九", "六十九", "七十"],
                        ["第一章", "二", "第三章", "四", "第五章", "六"],
                        ["二", "三", "四", "第五章"]):
            with self.subTest(numbers=numbers):
                self.assertEqual(
                    [title.first for title in classify(self.book(numbers))
                     if title and title.kind == CHAPTER],
                    [i for i, line in enumerate(self.book(numbers)) if line in numbers])
        lines = [line + "\n" for line in self.book(["一", "二", "三", "第四章"])]
        self.assertEqual(
            [new for _, _, new in chapter_numbers.unify_chapter_numbers(lines).changes],
            ["第一章\n", "第二章\n", "第三章\n"])

    def test_numbers_beside_explicit_chapters_that_do_not_go_on_are_not(self):
        for numbers in (["一", "二", "三", "第一章", "第二章"],  # Counts from 1 again.
                        ["一", "二", "三", "第二章", "第三章"],
                        ["第一章", "第二章", "一", "二", "三"],
                        ["第一章", "第二章", "五", "六", "七"],  # Joined to nothing.
                        ["一", "二", "三", "五", "第七章"],  # 五 is next to neither.
                        ["第一章", "一", "二", "三", "第二章"],  # Sections.
                        ["一", "二", "第三章", "三"],
                        ["一", "二", "第三章"]):  # Too few.
            with self.subTest(numbers=numbers):
                chapters = self.chapters(self.book(numbers))
                self.assertFalse(set("一二三五六七") & set(chapters), chapters)
        # The last number has no text of its own.
        lines = self.book(["一", "二"]) + ["三"] + self.book(["第四章"])
        self.assertNotIn("一", self.chapters(lines))

    def test_page_numbers_are_not_chapters(self):
        numbers = [str(n) for n in range(1, 8)]
        # About a page apart.
        self.assertEqual(self.chapters(self.book(numbers, sizes=(20, 21, 19, 20))), [])
        # As even, but longer than a page: chapters.
        self.assertEqual(self.chapters(self.book(numbers, sizes=(60, 61, 59))), numbers)
        # Sentences cut by the page's end.
        cut = self.book(numbers)
        for i, line in enumerate(cut):
            if i + 2 < len(cut) and cut[i + 2] in numbers:
                cut[i] = line.rstrip("。")
        self.assertEqual(self.chapters(cut), [])

    def test_lists_and_contents_are_not_chapters(self):
        self.assertEqual(self.chapters(["1", "好。", "2", "他走了。", "3", "她笑了笑。"]), [])
        self.assertEqual(self.chapters(["01", "02", "03"]), [])
        self.assertEqual(self.chapters(["01", "02", "03"] + self.book(["01", "02", "03"])), [])

    def test_square_brackets_need_the_whole_text_too(self):
        for style in ("[{}]", "［{}］", "〔{}〕"):
            numbers = [style.format(n) for n in ("01", "02", "03")]
            self.assertEqual(self.chapters(self.book(numbers)), numbers)
            self.assertEqual(self.chapters(self.book(numbers[:2])), [])
            self.assertEqual(self.chapters(numbers), [])
            # Notes among explicit chapters.
            self.assertNotIn(numbers[0], self.chapters(["第一章 初见", ""] + self.book(numbers)))
        self.assertEqual(self.chapters(self.book(["[01]", "［02］", "[03]"])), [])
        self.assertEqual(
            self.chapters(self.book(["[01]", "[02]", "[03]"], name="初见")),
            ["[01]　初见", "[02]　初见", "[03]　初见"])
        # The first number is not the prologue's name.
        self.assertEqual(
            self.chapters(["楔子", ""] + self.book(["[01]", "[02]", "[03]"]))[:2], ["楔子", "[01]"])

    def test_numbers_in_lenticular_brackets(self):
        numbers = ["【01】", "【02】", "【03】"]
        self.assertEqual(self.chapters(self.book(numbers)), numbers)
        self.assertEqual(
            self.chapters(self.book(numbers, name="初见")), [n + "　初见" for n in numbers])

    def test_numbers_joined_to_names(self):
        names = [f"{n:02}初见" for n in range(8, 13)]
        self.assertEqual(
            self.chapters(self.book(names)), [f"{n:02}　初见" for n in range(8, 13)])
        # Full-width, and past 99.
        self.assertEqual(
            self.chapters(self.book(["０９初见", "１０离别", "10月的雨", "１１重逢"])),
            ["０９　初见", "１０　离别", "１１　重逢"])
        self.assertEqual(
            self.chapters(self.book(["1初见", "2离别", "3重逢"])), ["1　初见", "2　离别", "3　重逢"])
        self.assertEqual(
            self.chapters(self.book(["9离别", "10天后"])), ["9　离别", "10　天后"])
        # A counting word's line is the next chapter in sequence.
        self.assertEqual(
            self.chapters(self.book(["09初见", "10天后", "11重逢"])),
            ["09　初见", "10　天后", "11　重逢"])
        self.assertEqual(self.chapters(self.book(["098初见", "099离别", "100重逢"]))[-1], "100　重逢")
        # Not the next number, or none before it.
        self.assertEqual(self.chapters(self.book(["09初见", "12天后"])), ["09　初见"])
        self.assertEqual(self.chapters(self.book(["10天后", "11个人"])), [])
        # A long name continued on the next line is wrapped text, left whole.
        kind = classify_text("05那年夏天我们一起走过的路", "上没有一个人。")
        self.assertEqual((kind.kind, kind.title, kind.body), (NUMBERED_LONG, "05那年夏天我们一起走过的路", ""))

    def test_lenticular_numbers_with_names(self):
        names = ["【01】初见", "【02】离别", "【03】重逢"]
        self.assertEqual(
            self.chapters(self.book(names)), [name.replace("】", "】　") for name in names])

    def test_they_are_spaced(self):
        lines = [line + "\n" for line in self.book(["01", "02", "03"]) if line]
        self.assertEqual(
            [text for _, text in title_spacing.add_title_spacing(lines).titles],
            ["01\n", "02\n", "03\n"])
        lines = [line + "\n" for line in self.book(["一", "二", "三"]) if line]
        self.assertEqual(
            [text for _, text in title_spacing.add_title_spacing(lines).titles],
            ["一\n", "二\n", "三\n"])
        self.assertEqual(
            [new for _, _, new in chapter_numbers.unify_chapter_numbers(lines).changes],
            ["第一章\n", "第二章\n", "第三章\n"])


class ToolsAgreeTests(unittest.TestCase):
    """Both tools take their titles from classify, so they never disagree."""

    POOL = [
        "第一章 初见", "第一章", "初见", "第二章 云涌", "第三章", "第九章", "第五章 你究竟是谁？",
        "第一章 初见 她推开门。", "楔子", "后记", "1. 前言", "2．前言", "一、概述", "（一）",
        "（一）概述", "2024", "# 附录", "作者：张三", "***", "书名", "第一卷 风起", "卷二",
        "她推开门，屋里没有人。", "桌上摊着那本书，翻到", "正文。", "　　她坐了下来。", "", "",
        "Chapter 1", "CHAPTER II", "The Period", "Chapter 3: The Journey", "Part 2 Chapter 5",
        "Prologue", "It was the best of times.", "斗破苍穹 第七章 陨落", "卷一百零八",
    ]

    def test_every_spaced_title_is_a_title_line_in_the_line_break_fixer(self):
        rng = random.Random(3)
        for _ in range(300):
            lines = [rng.choice(self.POOL) + "\n" for _ in range(rng.randint(1, 12))]
            fixed = set(fix_text_linebreaks.fix_linebreaks(lines))
            for numbered in (False, True):
                result = title_spacing.add_title_spacing(lines, numbered)
                for _, title in result.titles:
                    # The fixer writes the title as classify joins it, with
                    # its own separators.
                    with self.subTest(lines=lines, title=title):
                        self.assertIn(compact(title), {compact(line) for line in fixed})
                left_out = {n for n, _ in result.out_of_sequence}
                fix_left_out = {n for n, _ in fix_text_linebreaks.chapters_left_in_body(lines)}
                self.assertEqual(left_out, fix_left_out)


if __name__ == "__main__":
    unittest.main()
