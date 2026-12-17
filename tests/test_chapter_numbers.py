# -*- coding: utf-8 -*-
import unittest

from chapter_numbers import chinese_number, unify_chapter_numbers
from pattern_based_title_check import parse_number

BODY = "　　她推开门，屋里没有人。桌上摊着那本书。\n"


def unify(*headings):
    """(the headings after unifying, those left), with body text under each."""
    lines = [line for heading in headings for line in (heading + "\n", BODY, BODY)]
    result = unify_chapter_numbers(lines)
    assert [line for i, line in enumerate(result.lines) if i % 3] == [BODY] * 2 * len(headings)
    return (
        [line.rstrip("\n") for line in result.lines[::3]],
        [line.rstrip("\n") for _, line in result.left],
    )


class ChineseNumberTests(unittest.TestCase):
    def test_usual_forms(self):
        for number, text in (
            (0, "零"), (1, "一"), (10, "十"), (12, "十二"), (20, "二十"), (101, "一百零一"),
            (110, "一百一十"), (115, "一百一十五"), (1001, "一千零一"), (1010, "一千零一十"),
            (10000, "一万"), (10010, "一万零一十"), (12345, "一万二千三百四十五"),
        ):
            self.assertEqual(chinese_number(number), text)

    def test_numbers_read_back(self):
        for number in range(12000):
            self.assertEqual(parse_number(chinese_number(number)), number)


class UnifyTests(unittest.TestCase):
    def test_mixed_styles_become_one(self):
        changed, left = unify(
            "第一章 风起", "第2章 云涌", "（三）离别", "(4) 重逢", "【05】归来", "六、远行",
            "7. 回家", "8、晚饭", "第九回 大闹", "第 10 章：雨", "十一章 夜",
            "Chapter 12: The Journey", "13 初见", "14初见", "【第15章】雪", "第一六章(上) 雪",
            "１７．雪", "第１８章",
        )

        self.assertEqual(left, [])
        self.assertEqual(
            changed,
            [
                "第一章 风起", "第二章 云涌", "第三章 离别", "第四章 重逢", "第五章 归来",
                "第六章 远行", "第七章 回家", "第八章 晚饭", "第九章 大闹", "第十章：雨",
                "第十一章 夜", "第十二章: The Journey", "第十三章 初见", "第十四章 初见",
                "第十五章 雪", "第十六章(上) 雪", "第十七章 雪", "第十八章",
            ],
        )
        self.assertEqual(unify(*changed), (changed, []))

    def test_only_the_number_part_changes(self):
        changed, _ = unify(
            "  斗破苍穹 第1章  陨落 的 天才！", "正文 第2章雪", "第3章 初见 她推开门，屋里 没有人。"
        )

        self.assertEqual(
            changed,
            ["  斗破苍穹 第一章  陨落 的 天才！", "正文 第二章雪", "第三章 初见 她推开门，屋里 没有人。"],
        )

    def test_name_set_off_only_by_brackets_gets_the_usual_space(self):
        self.assertEqual(unify("（1）山", "（2）水")[0], ["第一章　山", "第二章　水"])
        self.assertEqual(unify("第1章 山", "（2）水")[0], ["第一章 山", "第二章 水"])

    def test_lists_and_sections_inside_chapters_stay(self):
        for items in (("一、山", "二、水", "三、木"), ("第一节 山", "第二节 水", "第三节 木")):
            with self.subTest(items):
                headings = ("第1章 风", *items, "第2章 云", *items)
                self.assertEqual(
                    unify(*headings), (["第一章 风", *items, "第二章 云", *items], [*items] * 2)
                )

    def test_list_inside_chapters_without_the_chapter_unit_stays(self):
        self.assertEqual(
            unify("（一）山", "1. 甲", "2. 乙", "（二）水", "（三）木"),
            (["第一章　山", "1. 甲", "2. 乙", "第二章　水", "第三章　木"], ["1. 甲", "2. 乙"]),
        )

    def test_other_chapter_units_change_when_they_number_the_book(self):
        self.assertEqual(unify("第1回 山", "第二回 水"), (["第一章 山", "第二章 水"], []))

    def test_volumes_stay_and_may_restart_the_numbering(self):
        self.assertEqual(
            unify("楔子", "第1卷 风", "1. 甲", "2. 乙", "第2卷 云", "3. 丙", "第3卷 雨", "1. 丁"),
            (
                ["楔子", "第1卷 风", "第一章 甲", "第二章 乙", "第2卷 云", "第三章 丙",
                 "第3卷 雨", "第一章 丁"],
                [],
            ),
        )
        self.assertEqual(
            unify("第1卷 第1章 风", "第2卷 第1章 云")[0], ["第1卷 第一章 风", "第2卷 第一章 云"]
        )

    def test_number_out_of_sequence_is_body(self):
        self.assertEqual(
            unify("第1章 风", "第2章 云", "第9章 误", "第3章 雨"),
            (["第一章 风", "第二章 云", "第9章 误", "第三章 雨"], ["第9章 误"]),
        )

    def test_missing_chapter_does_not_stop_the_rest(self):
        self.assertEqual(
            unify("第1章 风", "3. 雪", "4. 雨", "第5章 山"),
            (["第一章 风", "第三章 雪", "第四章 雨", "第五章 山"], []),
        )

    def test_changes_name_their_lines_and_keep_line_endings(self):
        lines = ["第一章 风\r\n", BODY, "第2章\r\n", "云涌\r\n", "\r\n", BODY]
        result = unify_chapter_numbers(lines)

        self.assertEqual(result.changes, [(3, "第2章\r\n", "第二章\r\n")])
        self.assertEqual(result.chapters, 2)
        self.assertEqual(result.lines, lines[:2] + ["第二章\r\n"] + lines[3:])


if __name__ == "__main__":
    unittest.main()
