# -*- coding: utf-8 -*-
import os
import unittest

import gui_test_support as support

try:
    import chapter_numbers_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


class WindowFlowTests(support.WindowTestCase):
    TOOL = "chapter-numbers"

    def test_preview_then_save_leaves_the_input(self):
        original = (
            "第1章 风起\r\n　　正文。\r\n（二）云涌\r\n　　正文。\r\n"
            "一、山\r\n　　正文。\r\n第三章 雨\r\n　　正文。\r\n"
        ).encode("utf-8")
        path = self.write("书.txt", original)
        output = os.path.join(self.directory, "书_chapters.txt")
        self.load(path)

        self.assertEqual(
            self.box(self.panel.changes_box),
            "1\t第1章 风起\n3\t（二）云涌\n\n"
            "接不上章节顺序、保持不变的编号行：\n5\t一、山",
        )
        self.assertEqual(
            self.box(self.panel.result_box),
            "1\t第一章 风起\n3\t第二章 云涌\n\n"
            "接不上章节顺序、保持不变的编号行：\n5\t一、山",
        )
        self.assertEqual(
            self.status(),
            "编码 UTF-8，共 8 行，3 个章节标题，将统一 2 个的序号；"
            "1 个编号行接不上章节顺序，保持不变",
        )
        self.assertEqual(self.action(), ("normal", "统一 2 个章节号并保存"))
        self.assertFalse(os.path.exists(output))

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(output),
            original.decode("utf-8").replace("第1章", "第一章").replace("（二）", "第二章 ").encode(),
        )
        self.assertEqual(self.read_bytes(path), original)
        self.assertEqual(self.status(), f"已保存：{output}（统一了 2 个章节号）")

    def test_nothing_to_change_cannot_be_saved(self):
        for text, note in (
            ("第一章 风起\n　　正文。\n", "1 个章节标题的序号都已统一"),
            ("　　正文。\n", "没有找到带序号的章节标题"),
        ):
            with self.subTest(note):
                self.load(self.write("书.txt", text))
                self.assertIn(note, self.status())
                self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
