# -*- coding: utf-8 -*-
import os
import unittest

import gui_test_support as support

try:
    import fix_quotes_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 0), "编码 UTF-8，共 3 行，没有需要修复的引号"
        )
        self.assertEqual(gui.preview_summary("gb18030", 3, 2), "编码 gb18030，共 3 行，将修复 2 处引号")

    def test_preview_shows_both_lines_of_each_fix_numbered_from_one(self):
        total, fixed, moved = gui.find_fixes('甲\n说："好\n"\n乙\n')

        self.assertEqual(total, 4)
        self.assertEqual(gui.preview_text(fixed, moved), '2\t说："好"\n3\t')

    def test_long_previews_are_clipped(self):
        lines = ['"\n'] * (2 * gui.PREVIEW_FIXES + 4)
        fixed, moved = gui.core.fix_quotes_at(lines)

        text = gui.preview_text(fixed, moved)

        self.assertEqual(text.count("\n\n"), gui.PREVIEW_FIXES)
        self.assertIn(f"共 {len(moved)} 处", text)


class WindowFlowTests(support.WindowTestCase):
    TOOL = "quotes"

    def setUp(self):
        super().setUp()
        self.original = '他说："你好\r\n"走吧。\r\n'.encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_fixed.txt")

    def test_reading_lists_the_fixes(self):
        self.load(self.input)

        self.assertEqual(self.box(self.panel.preview_box), '1\t他说："你好"\n2\t走吧。')
        self.assertEqual(self.status(), "编码 UTF-8，共 2 行，将修复 1 处引号")
        self.assertEqual(self.action(), ("normal", "修复 1 处并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)

    def test_save_writes_the_fix_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(self.read_bytes(self.output), '他说："你好"\r\n走吧。\r\n'.encode("utf-8"))
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（修复 1 处引号）")
        self.assertTrue(self.continue_shown())

    def test_nothing_to_fix_cannot_be_saved(self):
        self.load(self.write("好.txt", '"好"\n"好"\n'))

        self.assertIn("没有需要修复的引号", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
