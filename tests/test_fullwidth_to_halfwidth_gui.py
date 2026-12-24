# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import fullwidth_to_halfwidth_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_digits_and_letters_become_half_width(self):
        self.assertEqual(
            gui.to_halfwidth("０１２３４５６７８９ＡＢＣＸＹＺａｂｃｘｙｚ"),
            ("0123456789ABCXYZabcxyz", 22),
        )

    def test_everything_else_is_kept(self):
        text = "第１章　ＶＩＰ，“Ｏｋ！”（２０２６）＃＄％＠\r\n中文 abc 9\n"
        converted, count = gui.to_halfwidth(text)

        self.assertEqual(converted, "第1章　VIP，“Ok！”（2026）＃＄％＠\r\n中文 abc 9\n")
        self.assertEqual(count, 10)

    def test_lines_keep_their_line_endings(self):
        result = gui.convert("Ａ\r\nｂ\r末行９")

        self.assertEqual(result.lines, ["A\r\n", "b\r", "末行9"])
        self.assertEqual(result.count, 3)

    def test_both_panes_list_only_the_lines_that_change(self):
        result = gui.convert("第１章\n正文。\n\n　　价格：１２元。\r\nabc 9\n")

        self.assertEqual(gui.changes_text(result), "1\t第１章\n4\t　　价格：１２元。")
        self.assertEqual(gui.changes_text(result, after=True), "1\t第1章\n4\t　　价格：12元。")

    def test_long_lists_are_cut_at_the_same_line_in_both_panes(self):
        limit = gui.gui_panel.PREVIEW_LINES
        result = gui.convert("正文\nＡ\n" * (limit + 1))

        for after, letter in ((False, "Ａ"), (True, "A")):
            rows = gui.changes_text(result, after).split("\n")
            self.assertEqual(rows[limit - 1], f"{limit * 2}\t{letter}")
            self.assertEqual(rows[limit:], ["", f"…… 仅显示前 {limit} 行，共 {limit + 1} 行"])

    def test_empty_text_has_nothing_to_convert(self):
        result = gui.convert("")

        self.assertEqual(result, ([], [], 0))
        self.assertEqual(gui.changes_text(result), "")

    def test_default_output_path(self):
        self.assertEqual(
            gui.default_output_path(os.path.join("dir", "书.txt")),
            os.path.join("dir", "书_halfwidth.txt"),
        )

    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 0), "编码 UTF-8，共 3 行，没有全角数字或字母"
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 5, 2), "编码 gb18030，共 5 行，将转换 2 个全角数字或字母"
        )


class WindowFlowTests(support.WindowTestCase):
    TOOL = "fullwidth"

    def setUp(self):
        super().setUp()
        self.original = "第１章　ＡＢｃ\r\n正文。\r\n价格：１２３元。\r\n".encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_halfwidth.txt")

    def test_reading_previews_both_sides_and_writes_nothing(self):
        self.load(self.input)

        self.assertEqual(
            self.box(self.panel.original_box), "1\t第１章　ＡＢｃ\n3\t价格：１２３元。"
        )
        self.assertEqual(self.box(self.panel.converted_box), "1\t第1章　ABc\n3\t价格：123元。")
        self.assertEqual(self.status(), "编码 UTF-8，共 3 行，将转换 7 个全角数字或字母")
        self.assertEqual(self.action(), ("normal", "转换 7 个字符并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_converted_text_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(self.output),
            "第1章　ABc\r\n正文。\r\n价格：123元。\r\n".encode("utf-8"),
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（转换 7 个字符）")
        self.assertTrue(self.continue_shown())

    def test_non_utf8_input_is_saved_as_utf8(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        self.write("书.txt", (body + "第１２章\n").encode("gb18030"))
        self.load(self.input)

        self.panel.save()
        self.settle()

        with open(self.output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), body + "第12章\n")

    def test_text_without_full_width_characters_cannot_be_saved(self):
        self.load(self.write("半.txt", "第1章 abc\n"))

        self.assertIn("没有全角数字或字母", self.status())
        self.assertEqual(self.box(self.panel.original_box), "")
        self.assertEqual(self.box(self.panel.converted_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.panel.save()
        self.settle()
        self.assertFalse(os.path.exists(os.path.join(self.directory, "半_halfwidth.txt")))

    def test_existing_output_needs_confirming(self):
        self.write("书_halfwidth.txt", "keep")
        self.load(self.input)

        with patch.object(self.app, "confirm_overwrite", return_value=False) as ask:
            self.panel.save()
            self.settle()

        ask.assert_called_once_with(self.output)
        self.assertEqual(self.read_bytes(self.output), b"keep")

    def test_output_cannot_be_the_input(self):
        self.load(self.input)
        self.panel.output_path.set(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(self.status(), "输出文件不能与输入文件相同")
        self.assertEqual(self.read_bytes(self.input), self.original)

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

        self.assertEqual(self.box(self.panel.converted_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.assertEqual(self.status(), "输入文件已更改，按回车键读取")


if __name__ == "__main__":
    unittest.main()
