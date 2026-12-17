# -*- coding: utf-8 -*-
import os
import unittest

import gui_test_support as support

try:
    import replace_chinese_chars_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(gui.preview_summary("utf-8-sig", 2, 0), "编码 UTF-8，共 2 行，没有汉字")
        self.assertEqual(gui.preview_summary("big5", 2, 5), "编码 big5，共 2 行，将替换 5 个汉字")
        self.assertEqual(
            gui.preview_summary("big5", 4, 5, 2),
            "编码 big5，共 4 行，将替换 5 个汉字，保留 2 个章节标题行",
        )
        self.assertEqual(
            gui.preview_summary("big5", 1, 0, 1),
            "编码 big5，共 1 行，没有要替换的汉字，保留 1 个章节标题行",
        )

    def test_replace_keeps_line_endings(self):
        self.assertEqual(
            gui.replace("中a\r\n文"), (["中a\r\n", "文"], ["大a\r\n", "大"], 2, 0)
        )

    def test_replace_keeps_chapter_titles(self):
        self.assertEqual(
            gui.replace("第一章 初见\r\n你好\r\n"),
            (["第一章 初见\r\n", "你好\r\n"], ["第一章 初见\r\n", "大大\r\n"], 2, 1),
        )


class WindowFlowTests(support.WindowTestCase):
    TOOL = "replace-han"

    def setUp(self):
        super().setUp()
        self.original = "你好，world\r\n第2行\r\n".encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_da.txt")

    def test_reading_previews_both_sides(self):
        self.load(self.input)

        self.assertEqual(self.box(self.panel.original_box), "你好，world\n第2行")
        self.assertEqual(self.box(self.panel.replaced_box), "大大，world\n大2大")
        self.assertEqual(self.status(), "编码 UTF-8，共 2 行，将替换 4 个汉字")
        self.assertEqual(self.action(), ("normal", "替换 4 个汉字并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)

    def test_save_writes_the_replacement_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(self.read_bytes(self.output), "大大，world\r\n大2大\r\n".encode("utf-8"))
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（替换 4 个汉字）")

    def test_text_without_chinese_cannot_be_saved(self):
        self.load(self.write("en.txt", "hello\n"))

        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
