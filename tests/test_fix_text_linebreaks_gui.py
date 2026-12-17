# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import fix_text_linebreaks_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(gui.preview_summary("GB18030", 10, 4), "编码 GB18030，10 行 → 4 行")
        self.assertEqual(gui.preview_summary("utf-8-sig", 1, 1), "编码 UTF-8，1 行 → 1 行")

    def test_summary_names_chapters_left_in_body(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 8, 6, [(4, "第九章")]),
            "编码 UTF-8，8 行 → 6 行。1 个章节号不按顺序，留在正文：第 4 行“第九章”",
        )
        many = [(n, f"第{n}章") for n in range(1, 6)]
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 9, 9, many),
            "编码 UTF-8，9 行 → 9 行。5 个章节号不按顺序，留在正文："
            "第 1 行“第1章”、第 2 行“第2章”、第 3 行“第3章” 等，另有 2 个",
        )

    def test_repair_matches_the_command_line_tool(self):
        lines, fixed, left_in_body = gui.repair("　　第一段被硬换行\r\n拆开了。\r\n")

        self.assertEqual(lines, ["　　第一段被硬换行\n", "拆开了。\n"])
        self.assertEqual(fixed, gui.core.fix_linebreaks(lines))
        self.assertEqual(left_in_body, [])

    def test_repair_reports_chapters_left_in_body(self):
        text = "第一章 风起\n　　正文。\n第九章\n　　正文。\n第二章 云涌\n　　正文。\n"

        self.assertEqual(gui.repair(text)[2], [(3, "第九章")])


class WindowFlowTests(support.WindowTestCase):
    TOOL = "linebreaks"

    def setUp(self):
        super().setUp()
        self.original = "　　这是一段被硬换行\r\n拆开的文字。\r\n".encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_fixed.txt")

    def test_reading_previews_both_sides_and_writes_nothing(self):
        self.load(self.input)

        self.assertEqual(self.box(self.panel.original_box), "　　这是一段被硬换行\n拆开的文字。")
        self.assertEqual(self.box(self.panel.fixed_box), "　　这是一段被硬换行拆开的文字。")
        self.assertEqual(self.status(), "编码 UTF-8，2 行 → 1 行")
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertEqual(self.action(), ("normal", "保存"))
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_repair_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(self.output), "　　这是一段被硬换行拆开的文字。\n".encode("utf-8")
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（1 行）")
        self.assertTrue(self.continue_shown())

    def test_chosen_encoding_rereads_the_file(self):
        self.write("书.txt", "　　這是一段\n文字。\n".encode("big5"))
        self.load(self.input)

        self.app.encoding.set("Big5")
        self.settle()

        self.assertEqual(self.box(self.panel.fixed_box), "　　這是一段文字。")
        self.assertIn("编码 big5", self.status())

    def test_existing_output_needs_confirming(self):
        self.write("书_fixed.txt", "keep")
        self.load(self.input)

        with patch.object(self.app, "confirm_overwrite", return_value=False) as ask:
            self.panel.save()
            self.settle()

        ask.assert_called_once_with(self.output)
        self.assertEqual(self.read_bytes(self.output), b"keep")

    def test_failed_repair_is_reported_and_cannot_be_saved(self):
        with patch.object(gui.core, "fix_linebreaks", side_effect=ValueError("坏了")):
            self.load(self.input)

        self.assertEqual(self.status(), "处理失败：坏了")
        self.assertEqual(self.box(self.panel.fixed_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))


class SimpleWindowTests(support.WindowTestCase):
    TOOL = "linebreaks-simple"

    def test_preview_and_save_join_by_punctuation_alone(self):
        path = self.write("书.txt", "　　她推开\n门，\n走了。\n")
        self.load(path)

        self.assertEqual(self.box(self.panel.fixed_box), "　　她推开门，走了。")
        self.assertEqual(self.status(), "编码 UTF-8，3 行 → 1 行")

        self.panel.save()
        self.settle()

        output = os.path.join(self.directory, "书_joined.txt")
        self.assertEqual(
            self.read_bytes(output), "　　她推开门，走了。\n".encode("utf-8")
        )


if __name__ == "__main__":
    unittest.main()
