# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import gui_panel
    import remove_lines_by_content_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_clean_keyword_drops_a_copied_line_break_but_keeps_spaces(self):
        self.assertEqual(gui.clean_keyword("删除\r\n"), "删除")
        self.assertEqual(gui.clean_keyword(" 删除 "), " 删除 ")
        self.assertEqual(gui.clean_keyword("\n"), "")

    def test_preview_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 0, ""),
            "编码 UTF-8，共 3 行，请填写要删除的内容",
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 3, 0, "x"),
            "编码 gb18030，共 3 行，没有包含此内容的行",
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 3, 1, "x"),
            "编码 gb18030，共 3 行，将删除 1 行，保留 2 行",
        )

    def test_preview_text_shows_numbers_without_line_endings(self):
        self.assertEqual(gui.preview_text([(2, "甲\r\n"), (9, "乙")]), "2\t甲\n9\t乙")

    def test_preview_text_clips_long_previews(self):
        matches = [(n, "x\n") for n in range(1, gui_panel.PREVIEW_LINES + 2)]

        text = gui.preview_text(matches)

        self.assertEqual(text.count("\t"), gui_panel.PREVIEW_LINES)
        self.assertIn(f"共 {gui_panel.PREVIEW_LINES + 1} 行", text)

    def test_preview_text_clips_long_lines(self):
        text = gui.preview_text([(1, "x" * (gui_panel.PREVIEW_LINE_CHARS + 1))])

        self.assertEqual(text, "1\t" + "x" * gui_panel.PREVIEW_LINE_CHARS + "……")


class WindowFlowTests(support.WindowTestCase):
    """Drives the real window, kept hidden, through to a written file."""

    TOOL = "remove-lines"

    def setUp(self):
        super().setUp()
        self.original = "保留\r\n广告：删除\r\n保留二\r\n广告：再删\r\n末行".encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_filtered.txt")

    def load(self, path=None):
        super().load(path or self.input)

    def preview(self):
        return self.box(self.panel.preview_box)

    def save_state(self):
        return self.panel.main_button.cget("state")

    def test_loading_fills_in_the_output_and_waits_for_a_keyword(self):
        self.load()

        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertEqual(self.status(), "编码 UTF-8，共 5 行，请填写要删除的内容")
        self.assertEqual(self.save_state(), "disabled")

    def test_typing_previews_the_lines_and_writes_nothing(self):
        self.load()

        self.panel.keyword.set("广告")

        self.assertEqual(self.preview(), "2\t广告：删除\n4\t广告：再删")
        self.assertIn("将删除 2 行，保留 3 行", self.status())
        self.assertEqual(self.save_state(), "normal")
        self.assertEqual(self.panel.main_button.cget("text"), "删除 2 行并保存")
        self.assertFalse(os.path.exists(self.output))

    def test_keyword_with_no_match_cannot_be_saved(self):
        self.load()
        self.panel.keyword.set("广告")

        self.panel.keyword.set("没有这段")

        self.assertEqual(self.preview(), "")
        self.assertIn("没有包含此内容的行", self.status())
        self.assertEqual(self.save_state(), "disabled")
        self.panel.save()
        self.settle()
        self.assertFalse(os.path.exists(self.output))

    def test_keyword_typed_before_choosing_the_file_applies_once_loaded(self):
        self.panel.keyword.set("再删")

        self.load()

        self.assertEqual(self.preview(), "4\t广告：再删")

    def test_save_writes_the_rest_unchanged_and_leaves_the_input(self):
        self.load()
        self.panel.keyword.set("广告")

        self.panel.save()
        self.settle()

        with open(self.output, "rb") as f:
            self.assertEqual(f.read(), "保留\r\n保留二\r\n末行".encode("utf-8"))
        with open(self.input, "rb") as f:
            self.assertEqual(f.read(), self.original)
        self.assertEqual(
            self.status(), f"已保存：{self.output}（删除 2 行，保留 3 行）"
        )

    def test_a_new_keyword_takes_away_the_way_on_with_the_old_result(self):
        self.load()
        self.panel.keyword.set("广告")
        self.panel.save()
        self.settle()
        self.assertTrue(self.continue_shown())

        self.panel.keyword.set("保留")

        self.assertFalse(self.continue_shown())

    def test_non_utf8_input_is_saved_as_utf8_without_losing_characters(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        with open(self.input, "wb") as f:
            f.write((body + "朱镕基\n广告\n").encode("gb18030"))
        self.load()
        self.panel.keyword.set("广告")

        self.panel.save()
        self.settle()

        with open(self.output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), body + "朱镕基\n")

    def test_undecodable_bytes_are_warned_about(self):
        body = "这是一段用来检测编码的中文内容。\n".encode("gb18030") * 40
        with open(self.input, "wb") as f:
            f.write(body + b"\xff\xff\n")

        self.load()

        self.assertIn("无法解码", self.status())

    def test_existing_output_needs_confirming(self):
        with open(self.output, "w", encoding="utf-8") as f:
            f.write("keep")
        self.load()
        self.panel.keyword.set("广告")

        with patch.object(self.app, "confirm_overwrite", return_value=False) as ask:
            self.panel.save()
            self.settle()

        ask.assert_called_once_with(self.output)
        with open(self.output, encoding="utf-8") as f:
            self.assertEqual(f.read(), "keep")

    def test_output_cannot_be_the_input(self):
        self.load()
        self.panel.keyword.set("广告")
        self.panel.output_path.set(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(self.status(), "输出文件不能与输入文件相同")
        with open(self.input, "rb") as f:
            self.assertEqual(f.read(), self.original)

    def test_changing_the_input_path_needs_a_new_read(self):
        self.load()
        self.panel.keyword.set("广告")

        self.app.input_path.set(self.input + "x")

        self.assertEqual(self.preview(), "")
        self.assertEqual(self.save_state(), "disabled")
        self.assertEqual(self.status(), "输入文件已更改，按回车键读取")

    def test_a_different_input_gets_its_own_output_name(self):
        other = os.path.join(self.directory, "另一本.txt")
        with open(other, "w", encoding="utf-8") as f:
            f.write("正文\n")
        self.load()

        self.load(other)

        self.assertEqual(
            self.panel.output_path.get(), os.path.join(self.directory, "另一本_filtered.txt")
        )

    def test_reloading_the_same_input_keeps_a_chosen_output(self):
        self.load()
        self.panel.output_path.set("自选.txt")

        self.app.load()
        self.settle()

        self.assertEqual(self.panel.output_path.get(), "自选.txt")

    def test_missing_input_is_reported(self):
        self.load(os.path.join(self.directory, "missing.txt"))

        self.assertEqual(self.status(), "找不到输入文件")
        self.assertEqual(self.save_state(), "disabled")

    def test_rereading_a_deleted_input_forgets_its_lines(self):
        self.load()
        self.panel.keyword.set("广告")
        os.remove(self.input)

        self.app.load()
        self.settle()

        self.assertEqual(self.status(), "找不到输入文件")
        self.assertEqual(self.preview(), "")
        self.assertEqual(self.save_state(), "disabled")

    def test_failed_read_is_reported_and_forgets_the_old_lines(self):
        self.load()
        self.panel.keyword.set("广告")

        with patch.object(gui_panel, "read_document", side_effect=OSError("拒绝访问")):
            self.app.load()
            self.settle()

        self.assertEqual(self.status(), "处理失败：拒绝访问")
        self.assertEqual(self.preview(), "")
        self.assertEqual(self.save_state(), "disabled")

    def test_failed_save_is_reported_and_can_be_retried(self):
        self.load()
        self.panel.keyword.set("广告")

        with patch.object(gui, "write_lines", side_effect=OSError("磁盘已满")):
            self.panel.save()
            self.settle()
        self.assertEqual(self.status(), "处理失败：磁盘已满")
        self.assertEqual(self.save_state(), "normal")

        self.panel.save()
        self.settle()
        self.assertTrue(os.path.exists(self.output))


if __name__ == "__main__":
    unittest.main()
