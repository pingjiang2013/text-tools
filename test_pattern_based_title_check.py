# -*- coding: utf-8 -*-
import unittest

from pattern_based_title_check import (
    ends_mid_phrase,
    english_heading,
    is_chapter_number,
    is_title_cased,
    numbered_unit,
    parse_english_number,
    parse_number,
    pattern_based_title_check,
    split_lead_in,
)


class PatternBasedTitleCheckTests(unittest.TestCase):
    def test_numbered_title_is_split_from_body(self):
        self.assertEqual(
            pattern_based_title_check("第一章 初见 她推开门。"),
            (True, "第一章　初见", "初见", "她推开门。"),
        )

    def test_special_title_is_recognized_without_number(self):
        self.assertEqual(
            pattern_based_title_check("序章"),
            (True, "序章", "", ""),
        )

    def test_blacklists_reject_common_false_chapter_prefixes(self):
        self.assertEqual(
            pattern_based_title_check("第一回合 开始"),
            (False, "第一回合 开始", "", ""),
        )
        self.assertEqual(
            pattern_based_title_check("第一章由此开始"),
            (False, "第一章由此开始", "", ""),
        )

    def test_weak_or_unprefixed_body_is_not_called_a_title(self):
        self.assertEqual(
            pattern_based_title_check("这是一段普通正文。"),
            (False, "这是一段普通正文。", "", ""),
        )
        self.assertEqual(
            pattern_based_title_check("1. 标题 正文内容。"),
            (False, "1. 标题 正文内容。", "", ""),
        )

    def test_strong_title_can_contain_a_long_body_sentence(self):
        result = pattern_based_title_check("第2章 新的开始 这是正文内容，继续写下去。")

        self.assertEqual(result[0], True)
        self.assertEqual(result[1], "第2章　新的开始")
        self.assertEqual(result[2], "新的开始")
        self.assertEqual(result[3], "这是正文内容，继续写下去。")


class ChapterNumberTests(unittest.TestCase):
    def test_chapter_numbers(self):
        for prefix in ("第一章", "卷二", "3回", "楔子", "序言", "番外三", "第五部分", "（一）", "【三】"):
            with self.subTest(prefix=prefix):
                self.assertTrue(is_chapter_number(prefix))

    def test_list_and_page_numbers(self):
        for prefix in ("1.", "一、", "1", "序言里"):
            with self.subTest(prefix=prefix):
                self.assertFalse(is_chapter_number(prefix))

    def test_bracketed_number_counts_with_a_name_unless_a_year(self):
        self.assertTrue(is_chapter_number("（一）", "概述"))
        self.assertFalse(is_chapter_number("（2024）", "大事记"))
        self.assertTrue(is_chapter_number("第一章", "初见"))



class RulesFromTxtToEpubTests(unittest.TestCase):
    """Heading forms ported from txt-to-epub's chapter detection."""

    def assertTitle(self, text, full_title):
        result = pattern_based_title_check(text)
        self.assertTrue(result[0], text)
        self.assertEqual(result[1], full_title)

    def test_traditional_and_capital_numerals(self):
        self.assertTitle("第十二話 再會", "第十二話　再會")
        self.assertTitle("第壹章 起", "第壹章　起")
        self.assertTitle("第兩萬章", "第兩萬章")
        self.assertTitle("第〇章 序", "第〇章　序")

    def test_spaced_number_and_part_unit(self):
        self.assertTitle("第 一 章 初见", "第 一 章　初见")
        self.assertTitle("第五部分 尾声", "第五部分　尾声")

    def test_body_heading_prefix(self):
        self.assertTitle("正文 第一章 初见", "正文 第一章　初见")
        self.assertFalse(pattern_based_title_check("正文 2024")[0])

    def test_more_special_titles(self):
        for text in ("序言", "序幕", "附录", "附錄", "跋", "後記", "番外三", "番外篇", "结语 写在最后"):
            with self.subTest(text=text):
                self.assertTrue(pattern_based_title_check(text)[0])
        self.assertFalse(pattern_based_title_check("附录里的表格")[0])

    def test_prose_after_a_chapter_number(self):
        for text in ("第三章里他终于明白了", "第三章中秋", "第一章已经写完", "第三章裡他終於明白了"):
            with self.subTest(text=text):
                self.assertFalse(pattern_based_title_check(text)[0])

    def test_extra_numerals_need_the_chapter_prefix(self):
        # A bare "两" or "壹" is a word, not a list number.
        for text in ("两 个人去了", "两集 都看完了"):
            with self.subTest(text=text):
                self.assertFalse(pattern_based_title_check(text)[0])



class ChapterSequenceNumberTests(unittest.TestCase):
    def test_numbers(self):
        for token, value in (("12", 12), ("１２", 12), ("十二", 12), ("一二", 12),
                             ("壹拾贰", 12), ("两百零五", 205), ("一万二千", 12000)):
            with self.subTest(token=token):
                self.assertEqual(parse_number(token), value)

    def test_numbered_unit(self):
        for line, unit, number, in_volume in (
            ("第三章 风起", "章", 3, False),
            ("第 十二 話 再會", "话", 12, False),
            ("卷二 风起", "卷", 2, False),
            ("二十章", "章", 20, False),
            ("正文 第五章", "章", 5, False),
            ("第一卷 风起 第三章 开始", "章", 3, True),
            ("【第一卷】第三章 风起", "章", 3, True),
            ("上卷 风起", "卷", None, False),
            ("上卷 第三章 风起", "章", 3, True),
            ("下卷：第三章", "章", 3, True),
            ("第三章 第二次相遇", "章", 3, False),
        ):
            with self.subTest(line=line):
                title = numbered_unit(7, line)
                self.assertEqual((title.index, title.unit, title.number, title.in_volume),
                                 (7, unit, number, in_volume))

    def test_titles_without_a_unit_number(self):
        for line in ("楔子", "1. 前言", "（三）", "她推开门。", "Prologue"):
            with self.subTest(line=line):
                self.assertIsNone(numbered_unit(0, line))

    def test_english_and_lead_in_units(self):
        for line, unit, number, in_volume in (
            ("Chapter 12: The Journey", "chapter", 12, False),
            ("CHAPTER XLII", "chapter", 42, False),
            ("Chapter １２", "chapter", 12, False),
            ("Chapter１２: The Journey", "chapter", 12, False),
            ("Chapter 1２", "chapter", 12, False),
            ("Part ２ Chapter ５", "chapter", 5, True),
            ("Vol.２ A new world", "volume", 2, False),
            ("chap 3. another life", "chapter", 3, False),
            ("Part 2 Chapter 5", "chapter", 5, True),
            ("Part Two: Chapter Twenty-One", "chapter", 21, True),
            ("VOLUME I", "volume", 1, False),
            ("Vol.2 A new world", "volume", 2, False),
            ("Book Two", "book", 2, False),
            ("斗破苍穹 第七章 陨落", "章", 7, False),
            ("卷一百零八", "卷", 108, False),
        ):
            with self.subTest(line=line):
                title = numbered_unit(3, line)
                self.assertEqual((title.unit, title.number, title.in_volume), (unit, number, in_volume))


class RulesFromBookReaderTests(unittest.TestCase):
    """Heading forms from book-reader's former default pattern, now its mixed_pattern rule."""

    # Headings book-reader's own tests and samples use, and more of their kinds.
    HEADINGS = (
        "第一章 起始之地", "第十二卷 风云再起", "正文 第一章 起始", "卷三", "第二十章 ：终极之战",
        "Chapter 12: The Journey", "Chapter 12 The Journey", "CHAPTER IV", "Chapter One",
        "Chapter Two: Home", "  Chapter 3", "chap 3. another life", "Book 1 - Dawn of Era",
        "Vol.2 A new world", "Volume 3", "bk 4 - outside sample", "Part 2 Chapter 5",
        "CHAPTER I. Down the Rabbit-Hole", "CHAPTER 1. Loomings.", "Chapter I.", "BOOK ONE: 1805",
        "VOLUME I—FANTINE", "CHAPTER I—M. MYRIEL", "Chapter Twenty-One", "Chapter12",
        "斗破苍穹 第一章 陨落的天才", "正文卷 第一章 起始", "VIP卷 第一百章 大结局", "卷一百零八",
    )
    # What that pattern took for headings, wrongly.
    FALSE_HITS = (
        "Chapter 2 was the hardest to write.", "Book 1 of the series was long.", "Book civil",
        "Chapter mild", "Chapter", "Book", "part this volume I", "他翻开书，看到 第一章 写着",
        "BOOK I. (FOLIO), CHAPTER I. (SPERM WHALE).--This whale, among the",
        "BOOK III. (DUODECIMO), CHAPTER III. (MEALY-MOUTHED PORPOISE).--The",
        "Chapter 1 " + "x" * 60 + ".",
    )

    def test_its_headings_are_titles(self):
        for line in self.HEADINGS:
            with self.subTest(line=line):
                self.assertTrue(pattern_based_title_check(line.strip())[0])

    def test_its_false_hits_are_not(self):
        for line in self.FALSE_HITS:
            with self.subTest(line=line):
                self.assertFalse(pattern_based_title_check(line)[0])

    def test_english_titles_are_kept_as_written(self):
        self.assertEqual(
            pattern_based_title_check("Chapter 12: The Journey"),
            (True, "Chapter 12: The Journey", "The Journey", ""),
        )
        self.assertEqual(pattern_based_title_check("CHAPTER IV"), (True, "CHAPTER IV", "", ""))

    def test_english_prose(self):
        for text in (
            "He picked up the book and left the room.", "Chapter and verse were quoted at length.",
            "Chapter two was the hardest to write.", "Book I read last summer was long.",
            "chapter 3. It was then that the war", "Chapter 2. It was cold.", "Part of the plan",
            "Introduction to the theory", "preface.", "preface.  Wherever and whenever I meet that man,\"",
            "Chapter 1: \"Hello,\"", "Chapter 3: The End of the", "Chapterone", "Chapter 1st",
        ):
            with self.subTest(text=text):
                self.assertFalse(pattern_based_title_check(text)[0])

    def test_english_chapters_named_without_a_number(self):
        for text in ("Prologue", "EPILOGUE", "Preface", "Introduction.", "Prologue: The Fall"):
            with self.subTest(text=text):
                self.assertTrue(pattern_based_title_check(text)[0])
                self.assertTrue(is_chapter_number(text))
        self.assertFalse(pattern_based_title_check("Prologue to the tale")[0])

    def test_a_lead_in_needs_one_short_word_without_punctuation(self):
        self.assertEqual(split_lead_in("斗破苍穹 第一章 陨落的天才"), ("斗破苍穹", "第一章 陨落的天才"))
        self.assertEqual(
            pattern_based_title_check("斗破苍穹 第一章 陨落的天才"),
            (True, "斗破苍穹　第一章　陨落的天才", "陨落的天才", ""),
        )
        for text in ("他翻开书，看到 第一章 写着", "一个很长很长的书名一二三 第一章", "他说 第一回合开始了"):
            with self.subTest(text=text):
                self.assertFalse(pattern_based_title_check(text)[0])

    def test_lines_the_chinese_patterns_already_read_keep_their_titles(self):
        for text, full_title in (
            ("第一卷 第三章", "第一卷　第三章"),
            ("楔子 第一章", "楔子　第一章"),
            ("二部 第三章", "二部　第三章"),
            ("【第一卷】第三章 风起", "【第一卷】第三章　风起"),
        ):
            with self.subTest(text=text):
                self.assertIsNone(split_lead_in(text))
                self.assertEqual(pattern_based_title_check(text)[1], full_title)

    def test_english_numbers(self):
        for token, value in (("12", 12), ("XLII", 42), ("iv", 4), ("CCCXCIX", 399), ("one", 1),
                             ("Nineteen", 19), ("twenty-one", 21), ("Ninety Nine", 99)):
            with self.subTest(token=token):
                self.assertEqual(parse_english_number(token), value)
        self.assertIsNone(english_heading("Chapter IIII"))
        self.assertIsNone(english_heading("Chapter CD"))  # Up to 399 only.

    def test_title_case_and_run_on_lines(self):
        for text in ("Loomings.", "Knights and Squires.", "THE BOY WHO LIVED", "The End"):
            with self.subTest(text=text):
                self.assertTrue(is_title_cased(text))
        for text in ("It was a cold day.", "was", "初见"):
            with self.subTest(text=text):
                self.assertFalse(is_title_cased(text))
        self.assertTrue(ends_mid_phrase("--This is the"))
        self.assertTrue(ends_mid_phrase("Pride and"))
        self.assertFalse(ends_mid_phrase("Plan A"))
        self.assertFalse(ends_mid_phrase("Brother"))


if __name__ == "__main__":
    unittest.main()
