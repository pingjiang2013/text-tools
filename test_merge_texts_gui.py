# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import merge_texts_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, "run with: uv run --with customtkinter")
class FormChecksTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        with open(os.path.join(self.directory, "1.txt"), "w", encoding="utf-8") as f:
            f.write("正文\n")

    def assert_rejected(self, check, *args, message):
        with self.assertRaises(gui.FormError) as caught:
            check(*args)
        self.assertEqual(caught.exception.args[0], message)

    def test_folder_must_exist(self):
        self.assert_rejected(gui.check_folder, " ", message="请选择文件夹")
        self.assert_rejected(
            gui.check_folder,
            os.path.join(self.directory, "missing"),
            message="找不到文件夹",
        )
        gui.check_folder(self.directory)

    def test_extension_gets_its_dot(self):
        self.assertEqual(gui.normalize_extension(" srt "), ".srt")
        self.assertEqual(gui.normalize_extension(".txt"), ".txt")
        self.assert_rejected(gui.normalize_extension, " . ", message="请填写扩展名")

    def test_output_is_checked(self):
        names = ["1.txt"]
        self.assert_rejected(
            gui.check_output, self.directory, names, " ", message="请选择输出文件"
        )
        self.assert_rejected(
            gui.check_output,
            self.directory,
            names,
            self.directory,
            message="输出路径是文件夹，请填写文件名",
        )
        self.assert_rejected(
            gui.check_output,
            self.directory,
            names,
            os.path.join(self.directory, "missing", "out.txt"),
            message="输出文件夹不存在",
        )
        self.assert_rejected(
            gui.check_output,
            self.directory,
            names,
            os.path.join(self.directory, "1.txt"),
            message="输出文件不能是要合并的文件",
        )

    def test_bare_output_name_goes_in_the_folder(self):
        self.assertEqual(
            gui.check_output(self.directory, ["1.txt"], "all.txt"),
            os.path.join(self.directory, "all.txt"),
        )

    def test_full_output_path_is_kept(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            path = os.path.join(elsewhere, "all.txt")

            self.assertEqual(gui.check_output(self.directory, ["1.txt"], path), path)


@unittest.skipIf(gui is None, "run with: uv run --with customtkinter")
class ReorderTests(unittest.TestCase):
    def test_move_up_keeps_a_block_together(self):
        self.assertEqual(
            gui.move_rows(list("abcde"), [2, 3], -1), (list("acdbe"), [1, 2])
        )

    def test_move_down_keeps_a_block_together(self):
        self.assertEqual(
            gui.move_rows(list("abcde"), [1, 2], 1), (list("adbce"), [2, 3])
        )

    def test_rows_at_the_end_stay_and_the_rest_close_up(self):
        self.assertEqual(gui.move_rows(list("abcd"), [0, 2], -1), (list("acbd"), [0, 1]))
        self.assertEqual(gui.move_rows(list("abcd"), [1, 3], 1), (list("acbd"), [2, 3]))
        self.assertEqual(gui.move_rows(list("ab"), [0, 1], 1), (list("ab"), [0, 1]))

    def test_move_row_ends_at_the_target(self):
        self.assertEqual(gui.move_row(list("abcd"), 0, 2), list("bcad"))
        self.assertEqual(gui.move_row(list("abcd"), 3, 1), list("adbc"))

    def test_remove_rows(self):
        self.assertEqual(gui.remove_rows(list("abcd"), [0, 2]), list("bd"))


@unittest.skipIf(gui is None, "run with: uv run --with customtkinter")
class TextTests(unittest.TestCase):
    def test_format_size(self):
        self.assertEqual(gui.format_size(-1), "?")
        self.assertEqual(gui.format_size(1023), "1023 B")
        self.assertEqual(gui.format_size(1536), "1.5 KB")
        self.assertEqual(gui.format_size(3 * 1024 * 1024), "3.0 MB")

    def test_merged_message(self):
        result = gui.core.MergeResult
        self.assertEqual(
            gui.merged_message(2, "o.txt", result(0, 0), True), "已合并 2 个文件：o.txt"
        )
        self.assertIn(
            "1 个已改写为 UTF-8，原文件已备份", gui.merged_message(2, "o", result(1, 0), True)
        )
        self.assertIn(
            "1 个已改写为 UTF-8，未备份", gui.merged_message(2, "o", result(1, 0), False)
        )
        self.assertIn("有 3 处无法解码", gui.merged_message(2, "o", result(1, 3), True))


class WindowFlowTests(support.WindowTestCase):
    """Drives the real window, kept hidden, through to a merged file."""

    TOOL = "merge"

    def setUp(self):
        super().setUp()
        for name, text in (
            ("10.txt", "十"),
            ("2.txt", "二"),
            ("（1）.txt", "一"),
            ("notes.md", "not listed"),
        ):
            self.write(name, text + "\n")

    def scan(self):
        self.panel.folder.set(self.directory)
        self.panel.scan()
        self.settle()

    def names(self):
        return [row.name for row in self.panel.rows]

    def shown(self):
        return [
            self.panel.tree.item(item, "values")[1] for item in self.panel.tree.get_children()
        ]

    def test_scan_lists_matching_files_in_explorer_order(self):
        self.scan()

        self.assertEqual(self.names(), ["（1）.txt", "2.txt", "10.txt"])
        self.assertEqual(self.shown(), self.names())
        self.assertEqual(
            self.panel.output_path.get(), os.path.join(self.directory, "merged.txt")
        )
        self.assertEqual(self.panel.main_button.cget("state"), "normal")

    def test_reordered_and_removed_files_are_merged_in_the_list_order(self):
        self.scan()
        self.panel.tree.selection_set("2")
        self.panel.move_selection(-1)
        self.panel.tree.selection_set("0")
        self.panel.remove_selection()
        self.assertEqual(self.shown(), ["10.txt", "2.txt"])

        self.panel.merge()
        self.settle()

        with open(self.panel.output_path.get(), encoding="utf-8") as f:
            self.assertEqual(f.read(), "十\n\n二\n")
        self.assertIn("已合并 2 个文件", self.status())

    def test_existing_output_needs_confirming(self):
        self.scan()
        output = self.panel.output_path.get()
        with open(output, "w", encoding="utf-8") as f:
            f.write("keep")

        with patch.object(self.app, "confirm_overwrite", return_value=False) as ask:
            self.panel.merge()
            self.settle()

        ask.assert_called_once_with(output)
        with open(output, encoding="utf-8") as f:
            self.assertEqual(f.read(), "keep")

    def test_non_utf8_source_is_rewritten_and_backed_up(self):
        path = os.path.join(self.directory, "（1）.txt")
        original = ("这是一段用来检测编码的中文内容。" * 40).encode("gb18030")
        with open(path, "wb") as f:
            f.write(original)
        self.scan()

        self.panel.merge()
        self.settle()

        with open(path + ".bak", "rb") as f:
            self.assertEqual(f.read(), original)
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), original.decode("gb18030"))
        self.assertIn("1 个已改写为 UTF-8", self.status())

    def test_changing_the_folder_clears_the_list(self):
        self.scan()

        self.panel.folder.set(self.directory + "x")

        self.assertEqual(self.shown(), [])
        self.assertEqual(self.panel.main_button.cget("state"), "disabled")

    def test_failed_merge_is_reported_and_leaves_the_list(self):
        self.scan()
        os.remove(os.path.join(self.directory, "2.txt"))

        self.panel.merge()
        self.settle()

        self.assertIn("处理失败", self.status())
        self.assertEqual(len(self.shown()), 3)


if __name__ == "__main__":
    unittest.main()
