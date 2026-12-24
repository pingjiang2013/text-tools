# -*- coding: utf-8 -*-
import os
import unittest

import gui_test_support as support

try:
    import remove_spaces_gui as gui
    from title_classifier import classify
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def removed(self, text):
        result = gui.remove_spaces(text)
        return "".join(result.lines), result.count

    def test_body_loses_its_half_width_spaces_and_nothing_else(self):
        self.assertEqual(
            self.removed("第一章 风起\n    他 说：Hello world 。 \r\n　　全　角\t留下。\n   \n完。"),
            ("第一章 风起\n　　他说：Hello world。\r\n　　全　角\t留下。\n\n完。", 6),
        )

    def test_spaces_between_english_words_stay(self):
        for text, expected in (
            ("他 说 Hello world 了", "他说Hello world了"),
            ("“Yes,” she said. “It\'s fine.”", None),
            ("\"Well - no!\" (he said) & left", None),
            ("iPhone 15 Pro 和 10 20", "iPhone 15 Pro和10 20"),
            ("café olé", None),
            ("2026 年 12 月", "2026年12月"),
            ("Hello。 World", "Hello。World"),
            ("你好, world", "你好,world"),
            ("Hello , 你好", "Hello,你好"),
            ("Ａ Ｂ", "ＡＢ"),
            ("Hello world  ", "Hello world"),
        ):
            with self.subTest(text):
                self.assertEqual(gui.strip_spaces(text), text if expected is None else expected)

    def test_half_width_indent_becomes_two_full_width_spaces(self):
        for indent in (" ", "  ", "    ", " " * 9, " 　　", "　 ", "　　  ", " \t"):
            with self.subTest(indent):
                result = gui.remove_spaces(f"夜深了。\n{indent}她来了。\n")
                self.assertEqual(result.lines[1], "　　她来了。\n")
                self.assertEqual((result.count, result.indents), (0, 1))

    def test_other_indents_stay(self):
        for indent in ("", "　", "　　", "　　　", "\t"):
            with self.subTest(indent):
                result = gui.remove_spaces(f"夜深了。\n{indent}她 来了。\n")
                self.assertEqual(result.lines[1], f"{indent}她来了。\n")
                self.assertEqual((result.count, result.indents), (1, 0))

    def test_titles_keep_their_spaces(self):
        for title in (
            "  第一章  风 起  \n",
            "第一章\n 初 见 \n",
            "Chapter 1 The Old House\n",
            "作者： 张 三\n",
            "# 序 言\n",
        ):
            with self.subTest(title):
                text = title + "\n　　夜 深了。\n"
                self.assertEqual(self.removed(text), (title + "\n　　夜深了。\n", 1))

    def test_body_after_a_title_on_its_line_loses_its_spaces(self):
        line = "第一章 初见 她推开门， 屋里 没有人。\n"
        title = classify([line.rstrip()])[0]
        self.assertTrue(title.body)

        new, count = self.removed(line)

        start = gui.body_start(line, title.body)
        self.assertEqual("".join(line[start:].split()), "".join(title.body.split()))
        self.assertEqual(new, line[:start] + line[start:].replace(" ", ""))
        self.assertTrue(new.startswith("第一章 "))
        self.assertTrue(new.endswith("她推开门，屋里没有人。\n"))
        self.assertGreaterEqual(count, 2)

    def test_chapter_number_out_of_sequence_is_body(self):
        result = gui.remove_spaces("第一章 风起\n正文。\n第九章 误\n正文。\n第二章 云涌\n正文。\n")

        self.assertEqual(result.lines[2], "第九章误\n")
        self.assertEqual(result.out_of_sequence, [(3, "第九章 误\n")])
        self.assertEqual([number for number, _ in result.titles], [1, 5])

    def test_changes_pair_each_changed_line_with_its_result(self):
        result = gui.remove_spaces(
            "第一章 初见 她推开门， 屋里 没有人。\n　　无需修改。\n  夜 深了。\n第二章 再会\n"
        )

        self.assertEqual(
            [(number, new) for number, _, new in result.changes],
            [(1, "第一章 初见 她推开门，屋里没有人。\n"), (3, "　　夜深了。\n")],
        )
        self.assertEqual(
            gui.changes_text(result),
            "1\t第一章 初见 她推开门， 屋里 没有人。\n3\t  夜 深了。\n\n"
            "标题（保持不变）：\n1\t第一章 初见 她推开门， 屋里 没有人。\n4\t第二章 再会",
        )
        self.assertEqual(
            gui.changes_text(result, after=True),
            "1\t第一章 初见 她推开门，屋里没有人。\n3\t　　夜深了。\n\n"
            "标题（保持不变）：\n1\t第一章 初见 她推开门， 屋里 没有人。\n4\t第二章 再会",
        )

    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 0, 0), "编码 UTF-8，共 3 行，正文没有要删除的半角空格"
        )
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 9, 2, 5, 3, 1),
            "编码 UTF-8，共 9 行，1 个章节号不按顺序，当作正文，保留 2 个标题行，"
            "将把 3 行的行首空格改为两个全角空格，将删除正文中的 5 个半角空格",
        )


class WindowFlowTests(support.WindowTestCase):
    TOOL = "remove-spaces"

    def test_preview_then_save_leaves_the_input(self):
        original = "第一章 初见\r\n  她 来了。\r\n".encode("utf-8")
        path = self.write("书.txt", original)
        output = os.path.join(self.directory, "书_nospace.txt")
        self.load(path)

        self.assertEqual(
            self.box(self.panel.changes_box), "2\t  她 来了。\n\n标题（保持不变）：\n1\t第一章 初见"
        )
        self.assertEqual(
            self.box(self.panel.result_box), "2\t　　她来了。\n\n标题（保持不变）：\n1\t第一章 初见"
        )
        self.assertEqual(self.action(), ("normal", "删除空格并保存"))
        self.assertFalse(os.path.exists(output))

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(output), "第一章 初见\r\n　　她来了。\r\n".encode("utf-8")
        )
        self.assertEqual(self.read_bytes(path), original)
        self.assertEqual(self.status(), f"已保存：{output}（调整了 1 行的行首空格，删除了 1 个半角空格）")

    def test_nothing_to_remove_cannot_be_saved(self):
        self.load(self.write("书.txt", "第一章 初见\n　　她来了。\n"))

        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
