# -*- coding: utf-8 -*-
import os
import unittest

import gui_test_support as support

try:
    import normalize_quotes_gui as gui
    from text_io import split_lines
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def normalized(self, text, style="curly"):
        return gui.core.normalize_quotes(split_lines(text), style)

    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 1, self.normalized("“好”\n")),
            "编码 UTF-8，共 1 行，没有需要统一的引号",
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 3, self.normalized('说："好\n"\n他说："走\n')),
            "编码 gb18030，共 3 行，将移回 1 处引号，将统一 2 个引号，1 行无法确定、保持原样",
        )

    def test_lists_number_lines_from_one(self):
        result = self.normalized('甲\n说："好\n"\n乙\n他说："走\n')

        self.assertEqual(gui.lines_text(result, gui.touched_lines(result)), "2\t说：“好”\n3\t")
        self.assertEqual(gui.lines_text(result, result.unresolved), '5\t他说："走')

    def test_corner_style(self):
        result = self.normalized('"好"\n', "corner")

        self.assertEqual(gui.lines_text(result, gui.touched_lines(result)), "1\t「好」")


class WindowFlowTests(support.WindowTestCase):
    TOOL = "quotes"

    def setUp(self):
        super().setUp()
        self.original = '他说："你好\r\n"走吧。\r\n「好」\r\n'.encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_fixed.txt")

    def test_reading_lists_the_changes(self):
        self.load(self.input)

        self.assertEqual(self.box(self.panel.changes_box), "1\t他说：“你好”\n2\t走吧。\n3\t“好”")
        self.assertEqual(self.box(self.panel.unresolved_box), "")
        self.assertEqual(self.status(), "编码 UTF-8，共 3 行，将移回 1 处引号，将统一 4 个引号")
        self.assertEqual(self.action(), ("normal", "修改 3 行并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)

    def test_ticking_corner_quotes_redoes_the_preview(self):
        self.load(self.input)

        self.panel.corner.set(True)
        self.panel.refresh()
        self.settle()

        self.assertEqual(self.box(self.panel.changes_box), "1\t他说：「你好」\n2\t走吧。")
        self.assertEqual(self.action(), ("normal", "修改 2 行并保存"))

    def test_save_writes_the_changes_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(self.output), "他说：“你好”\r\n走吧。\r\n“好”\r\n".encode("utf-8")
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（移回 1 处，统一 4 个引号）")
        self.assertTrue(self.continue_shown())

    def test_unresolved_lines_are_listed_and_reported_on_save(self):
        self.load(self.write("乱.txt", '"好"\n他说："走\n'))

        self.assertEqual(self.box(self.panel.unresolved_box), '2\t他说："走')
        self.panel.save()
        self.settle()
        self.assertIn("1 行保持原样", self.status())

    def test_nothing_to_change_cannot_be_saved(self):
        self.load(self.write("好.txt", "“好”\n“好”\n"))

        self.assertIn("没有需要统一的引号", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
