# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import remove_blank_lines_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_blank_lines_include_whitespace_only_lines(self):
        for line in ("", "\n", "\r\n", "\r", "  \n", "\t\r\n", "　　\n", " "):
            with self.subTest(repr(line)):
                self.assertTrue(gui.is_blank(line))
        for line in ("a\n", " 。\n", "　正文\r\n"):
            with self.subTest(repr(line)):
                self.assertFalse(gui.is_blank(line))

    def test_other_lines_keep_their_indent_and_line_endings(self):
        result = gui.remove_blank_lines("\n　第一段\r\n\r\n  \r\n第二段\r\n\n末行")

        self.assertEqual(result.kept, ["　第一段\r\n", "第二段\r\n", "末行"])
        self.assertEqual((len(result.lines), result.removed), (7, 4))

    def test_trailing_whitespace_line_without_a_line_ending_is_removed(self):
        self.assertEqual(gui.remove_blank_lines("a\n  ").kept, ["a\n"])

    def test_empty_text_has_nothing_to_remove(self):
        result = gui.remove_blank_lines("")

        self.assertEqual((result.lines, result.kept, result.removed), ([], [], 0))
        self.assertEqual(gui.changes_texts(result.lines), ("", ""))

    def test_panes_list_the_empty_lines_and_the_lines_around_them(self):
        lines = gui.split_lines("甲\n乙\n\n　　丙\n丁\n戊\n　\n\r\n己\n庚\n")

        before, after = gui.changes_texts(lines)

        self.assertEqual(before, "2\t乙\n3\t\n4\t　　丙\n……\n6\t戊\n7\t\n8\t\n9\t己")
        self.assertEqual(after, "2\t乙\n4\t　　丙\n……\n6\t戊\n9\t己")

    def test_a_line_between_two_empty_ones_is_listed_once(self):
        self.assertEqual(
            gui.changes_texts(["\n", "甲\n", "\n", "乙\n", "丙\n", "\n"]),
            ("1\t\n2\t甲\n3\t\n4\t乙\n5\t丙\n6\t", "2\t甲\n4\t乙\n5\t丙"),
        )

    def test_long_lists_are_cut_at_the_same_line_in_both_panes(self):
        limit = gui.PREVIEW_LINES
        note = ["", f"…… 仅显示前 {limit} 个空行，共 {limit + 1} 个空行"]

        before, after = gui.changes_texts(["文\n", "\n"] * (limit + 1))
        last = 2 * limit  # The line number of the last empty line shown.
        self.assertEqual(before.split("\n")[-4:], [f"{last}\t", f"{last + 1}\t文", *note])
        self.assertEqual(after.split("\n")[-4:], [f"{last - 1}\t文", f"{last + 1}\t文", *note])

        before, after = gui.changes_texts(["文\n", *["\n"] * (limit + 1), "尾\n"])
        self.assertEqual(before.split("\n")[-3:], [f"{limit + 1}\t", *note])
        self.assertEqual(after.split("\n"), ["1\t文", *note])

    def test_default_output_path(self):
        self.assertEqual(
            gui.default_output_path(os.path.join("dir", "书.txt")),
            os.path.join("dir", "书_noblank.txt"),
        )
        self.assertEqual(gui.default_output_path("书"), "书_noblank.txt")

    def test_summary(self):
        self.assertEqual(gui.preview_summary("utf-8-sig", 3, 0), "编码 UTF-8，共 3 行，没有空行")
        self.assertEqual(
            gui.preview_summary("gb18030", 5, 2), "编码 gb18030，共 5 行，将删除 2 个空行，保留 3 行"
        )


class WindowFlowTests(support.WindowTestCase):
    TOOL = "remove-blank"

    def setUp(self):
        super().setUp()
        self.original = "第一段\r\n\r\n  \r\n第二段\r\n\r\n".encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_noblank.txt")

    def test_reading_previews_both_sides_and_writes_nothing(self):
        self.load(self.input)

        self.assertEqual(self.box(self.panel.original_box), "1\t第一段\n2\t\n3\t\n4\t第二段\n5\t")
        self.assertEqual(self.box(self.panel.kept_box), "1\t第一段\n4\t第二段")
        self.assertEqual(self.status(), "编码 UTF-8，共 5 行，将删除 3 个空行，保留 2 行")
        self.assertEqual(self.action(), ("normal", "删除 3 个空行并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_rest_unchanged_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(self.read_bytes(self.output), "第一段\r\n第二段\r\n".encode("utf-8"))
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（删除 3 个空行，保留 2 行）")
        self.assertTrue(self.continue_shown())

    def test_non_utf8_input_is_saved_as_utf8(self):
        body = "这是一段用来检测编码的中文内容。\n\n" * 40
        self.write("书.txt", (body + "朱镕基\n").encode("gb18030"))
        self.load(self.input)

        self.panel.save()
        self.settle()

        with open(self.output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), "这是一段用来检测编码的中文内容。\n" * 40 + "朱镕基\n")

    def test_undecodable_bytes_are_warned_about_on_save(self):
        body = "这是一段用来检测编码的中文内容。\n\n".encode("gb18030") * 40
        self.write("书.txt", body + b"\xff\xff\n")
        self.load(self.input)
        self.assertIn("无法解码", self.status())

        self.panel.save()
        self.settle()

        self.assertIn("已保存", self.status())
        self.assertIn("无法解码", self.status())

    def test_text_without_blank_lines_cannot_be_saved(self):
        self.load(self.write("满.txt", "甲\n乙\n"))

        self.assertIn("没有空行", self.status())
        self.assertEqual(self.box(self.panel.original_box), "")
        self.assertEqual(self.box(self.panel.kept_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.panel.save()
        self.settle()
        self.assertFalse(os.path.exists(os.path.join(self.directory, "满_noblank.txt")))

    def test_existing_output_needs_confirming(self):
        self.write("书_noblank.txt", "keep")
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

        self.assertEqual(self.box(self.panel.kept_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.assertEqual(self.status(), "输入文件已更改，按回车键读取")


if __name__ == "__main__":
    unittest.main()
