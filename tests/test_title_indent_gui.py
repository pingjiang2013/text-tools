# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import gui_panel
    import title_indent_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None

FW = "　"


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 0), "编码 UTF-8，共 3 行，没有找到章节标题"
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 5, 2, "", 2, 0),
            "编码 gb18030，共 5 行，找到 2 个章节标题，缩进已一致（无缩进），无需改动",
        )
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 9, 3, FW * 2, 2, 1),
            "编码 UTF-8，共 9 行，找到 3 个章节标题，最常用的缩进：2 个全角空格（2 个），将统一 1 个标题",
        )

    def test_summary_counts_titles_out_of_sequence(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 9, 3, "", 2, 1, 1),
            "编码 UTF-8，共 9 行，1 个章节号不按顺序，当作正文，找到 3 个章节标题，"
            "最常用的缩进：无缩进（2 个），将统一 1 个标题",
        )

    def test_titles_text_shows_the_original_indents(self):
        self.assertEqual(
            gui.titles_text([(2, "　　第一章 初见\r\n"), (9, "后记")], [(5, "第九章\n")]),
            "2\t2 个全角空格\t第一章 初见\n9\t无缩进\t后记\n\n章节号不按顺序、当作正文的行：\n5\t第九章",
        )

    def test_titles_text_clips_long_lists(self):
        titles = [(n, "第一章\n") for n in range(1, gui_panel.PREVIEW_LINES + 2)]

        text = gui.titles_text(titles)

        self.assertEqual(text.count("第一章"), gui_panel.PREVIEW_LINES)
        self.assertIn(f"共 {gui_panel.PREVIEW_LINES + 1} 个", text)


class WindowFlowTests(support.WindowTestCase):
    TOOL = "title-indent"

    def setUp(self):
        super().setUp()
        self.original = (
            "　　第一章\r\n　　正文一。\r\n第二章\r\n　　正文二。\r\n"
            "　　　　　　第三章\r\n　　正文三。\r\n　　第四章\r\n　　正文四。"
        ).encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_title_indent.txt")

    def test_reading_lists_the_titles_and_previews_the_result(self):
        self.load(self.input)

        self.assertEqual(
            self.box(self.panel.titles_box),
            "1\t2 个全角空格\t第一章\n3\t无缩进\t第二章\n5\t6 个全角空格\t第三章\n7\t2 个全角空格\t第四章",
        )
        self.assertEqual(
            self.box(self.panel.changes_box),
            "3\t无缩进 → 2 个全角空格\t第二章\n5\t6 个全角空格 → 2 个全角空格\t第三章",
        )
        self.assertEqual(
            self.status(),
            "编码 UTF-8，共 8 行，找到 4 个章节标题，最常用的缩进：2 个全角空格（2 个），将统一 2 个标题",
        )
        self.assertEqual(self.action(), ("normal", "统一 2 个标题并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_result_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(self.output),
            (
                "　　第一章\r\n　　正文一。\r\n　　第二章\r\n　　正文二。\r\n"
                "　　第三章\r\n　　正文三。\r\n　　第四章\r\n　　正文四。"
            ).encode("utf-8"),
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(
            self.status(), f"已保存：{self.output}（2 个标题的缩进改为：2 个全角空格）"
        )
        self.assertTrue(self.continue_shown())

    def test_non_utf8_input_is_saved_as_utf8(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        self.write("书.txt", (body + "第一章\n正文\n　　第二章\n正文\n第三章\n正文\n").encode("gb18030"))
        self.load(self.input)

        self.panel.save()
        self.settle()

        with open(self.output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), body + "第一章\n正文\n第二章\n正文\n第三章\n正文\n")

    def test_consistent_titles_cannot_be_saved(self):
        self.load(self.write("好.txt", "第一章\n正文。\n第二章\n正文。\n"))

        self.assertIn("缩进已一致（无缩进），无需改动", self.status())
        self.assertEqual(self.box(self.panel.changes_box), "没有要改的标题")
        self.assertEqual(self.action(), ("disabled", "保存"))

    def test_text_without_titles_cannot_be_saved(self):
        self.load(self.write("无.txt", "2024 概述\n正文。\n"))

        self.assertIn("没有找到章节标题", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.panel.save()
        self.settle()
        self.assertFalse(os.path.exists(os.path.join(self.directory, "无_title_indent.txt")))

    def test_numbered_headings_are_found_once_ticked(self):
        self.load(self.write("论文.txt", "正文。\n2024 前言\n正文。\n  2025 方法\n正文。\n2026 结果\n正文。\n"))
        self.assertIn("没有找到章节标题", self.status())

        self.panel.numbered.set(True)
        self.panel.refresh()
        self.settle()

        self.assertEqual(self.box(self.panel.changes_box), "4\t2 个半角空格 → 无缩进\t2025 方法")
        self.assertEqual(self.action(), ("normal", "统一 1 个标题并保存"))

    def test_existing_output_needs_confirming(self):
        self.write("书_title_indent.txt", "keep")
        self.load(self.input)

        with patch.object(self.app, "confirm_overwrite", return_value=False) as ask:
            self.panel.save()
            self.settle()

        ask.assert_called_once_with(self.output)
        self.assertEqual(self.read_bytes(self.output), b"keep")

    def test_failed_save_is_reported_and_can_be_retried(self):
        self.load(self.input)

        with patch.object(gui.gui_panel, "write_lines", side_effect=OSError("磁盘已满")):
            self.panel.save()
            self.settle()
        self.assertEqual(self.status(), "处理失败：磁盘已满")
        self.assertEqual(self.action()[0], "normal")

        self.panel.save()
        self.settle()
        self.assertTrue(os.path.exists(self.output))

    def test_changing_the_input_path_forgets_the_preview(self):
        self.load(self.input)

        self.app.input_path.set(self.input + "x")

        self.assertEqual(self.box(self.panel.titles_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
