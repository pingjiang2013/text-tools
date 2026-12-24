# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import split_chapters_gui as gui
    from text_io import split_lines
    from util_common import FormError
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None

BOOK = "书名\n\n第一章 甲\n正文一。\n\n第二章 乙\n正文二。\n\n第三章 丙\n正文三。\n"


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def split(self, text, per_file=1):
        lines = split_lines(text)
        return lines, gui.core.split_parts(lines, per_file=per_file)

    def test_summary(self):
        lines, result = self.split(BOOK)
        self.assertEqual(
            gui.preview_summary("utf-8-sig", len(lines), result),
            "编码 UTF-8，共 10 行，找到 3 个章节，将拆分为 4 个文件",
        )
        lines, result = self.split("正文。\n")
        self.assertEqual(
            gui.preview_summary("gb18030", len(lines), result),
            "编码 gb18030，共 1 行，没有找到章节标题，无法拆分",
        )

    def test_files_list_their_first_line_numbered_from_one(self):
        lines, result = self.split(BOOK, per_file=2)

        self.assertEqual(
            gui.files_text(lines, result), "1\t00 开头.txt\n3\t01 第一章 甲 - 第二章 乙.txt\n9\t02 第三章 丙.txt"
        )

    def test_out_of_sequence_numbers_are_listed(self):
        text = "第一章 甲\n正文。\n\n第二章 乙\n正文。\n\n第九章\n\n第三章 丙\n正文。\n"
        lines, result = self.split(text)

        self.assertIn("章节号不按顺序、没有拆分的行：\n7\t第九章", gui.files_text(lines, result))

    def test_per_file_must_be_a_positive_number(self):
        self.assertEqual(gui.parse_per_file(" 3 "), 3)
        for text in ("0", "-1", "两", ""):
            with self.subTest(text), self.assertRaises(FormError):
                gui.parse_per_file(text)


class WindowFlowTests(support.WindowTestCase):
    TOOL = "split-chapters"

    def setUp(self):
        super().setUp()
        self.original = BOOK.replace("\n", "\r\n").encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.folder = os.path.join(self.directory, "书_chapters")

    def test_reading_lists_the_files(self):
        self.load(self.input)

        self.assertEqual(
            self.box(self.panel.files_box),
            "1\t00 开头.txt\n3\t01 第一章 甲.txt\n6\t02 第二章 乙.txt\n9\t03 第三章 丙.txt",
        )
        self.assertEqual(self.status(), "编码 UTF-8，共 10 行，找到 3 个章节，将拆分为 4 个文件")
        self.assertEqual(self.action(), ("normal", "拆分为 4 个文件并保存"))
        self.assertEqual(self.panel.output_path.get(), self.folder)

    def test_changing_chapters_per_file_redoes_the_list(self):
        self.load(self.input)

        self.panel.per_file.set("3")
        self.panel.refresh()
        self.settle()

        self.assertEqual(self.action(), ("normal", "拆分为 2 个文件并保存"))
        self.panel.per_file.set("x")
        self.panel.refresh()
        self.assertEqual(self.status(), "每个文件的章数要填一个正整数")
        self.assertEqual(self.action(), ("disabled", "保存"))

    def test_a_number_just_typed_is_shown_before_it_is_saved(self):
        self.load(self.input)
        self.panel.per_file.set("3")

        self.panel.save()  # Pressing the button doesn't take the focus from the entry.
        self.settle()

        self.assertFalse(os.path.exists(self.folder))
        self.assertEqual(self.action(), ("normal", "拆分为 2 个文件并保存"))
        self.panel.save()
        self.settle()
        self.assertEqual(len(os.listdir(self.folder)), 2)

    def test_leaving_the_entry_redoes_the_list_only_for_another_number(self):
        self.load(self.input)
        with patch.object(self.panel, "refresh") as refresh:
            for text in ("1", " 01 "):
                self.panel.per_file.set(text)
                self.assertFalse(self.panel.refresh_if_changed())
            refresh.assert_not_called()

        self.panel.per_file.set("x")
        self.panel.refresh_if_changed()
        self.assertEqual(self.status(), "每个文件的章数要填一个正整数")
        self.panel.per_file.set("1")  # The number shown before the mistake.
        self.panel.refresh_if_changed()
        self.settle()
        self.assertEqual(self.action(), ("normal", "拆分为 4 个文件并保存"))

    def test_a_part_never_overwrites_the_input(self):
        self.write("01 第一章 甲.txt", self.original)
        path = os.path.join(self.directory, "01 第一章 甲.txt")
        self.load(path)
        self.panel.output_path.set(self.directory)

        with patch.object(self.app, "confirm_overwrite_files", return_value=True) as ask:
            self.panel.save()
            self.settle()

        ask.assert_not_called()
        self.assertIn("会覆盖输入文件", self.status())
        self.assertEqual(self.read_bytes(path), self.original)

    def test_save_writes_the_files_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(len(os.listdir(self.folder)), 4)
        self.assertEqual(
            self.read_bytes(os.path.join(self.folder, "02 第二章 乙.txt")),
            "第二章 乙\r\n正文二。\r\n\r\n".encode("utf-8"),
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存到：{self.folder}（4 个文件）")

    def test_files_already_there_are_replaced_only_when_confirmed(self):
        os.mkdir(self.folder)
        old = os.path.join(self.folder, "01 第一章 甲.txt")
        with open(old, "w", encoding="utf-8") as f:
            f.write("旧")
        self.load(self.input)

        with patch.object(self.app, "confirm_overwrite_files", return_value=False) as ask:
            self.panel.save()
            self.settle()

        ask.assert_called_once_with(self.folder, 1)
        self.assertEqual(os.listdir(self.folder), ["01 第一章 甲.txt"])

    def test_output_that_is_a_file_is_refused(self):
        self.load(self.input)
        self.panel.output_path.set(self.input)

        self.panel.save()

        self.assertEqual(self.status(), "输出路径是文件，请填写文件夹")

    def test_nothing_to_split_cannot_be_saved(self):
        self.load(self.write("文.txt", "只有正文。\n"))

        self.assertIn("没有找到章节标题", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
