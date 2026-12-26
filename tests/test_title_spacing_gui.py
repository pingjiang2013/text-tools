# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import title_spacing_gui as gui
    from text_io import split_lines
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 0, 0), "编码 UTF-8，共 3 行，没有找到章节标题"
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 5, 2, 0),
            "编码 gb18030，共 5 行，找到 2 个章节标题，前后都已有空行",
        )
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 5, 2, 3),
            "编码 UTF-8，共 5 行，找到 2 个章节标题，将添加 3 个空行",
        )

    def test_preview_summary_counts_titles_out_of_sequence(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 5, 2, 3, 1),
            "编码 UTF-8，共 5 行，1 个章节号不按顺序，当作正文，找到 2 个章节标题，将添加 3 个空行",
        )

    def panes(self, text):
        lines = split_lines(text)
        panes = gui.changes_texts(lines, gui.core.add_title_spacing(lines))
        rows = [pane.split("\n") for pane in panes]
        self.assertEqual(len(rows[0]), len(rows[1]))  # Row for row the same lines.
        for left, right in zip(*rows):
            self.assertEqual(left, "" if right == gui.ADDED else right)
        return panes

    def test_panes_list_the_titles_and_the_lines_around_them(self):
        before, after = self.panes(
            "书名\n第一章 初见\n　　正文一。\n正文二。\n正文三。\n　\n第二章\n再见\n　　正文四。\n"
        )

        self.assertEqual(
            before,
            "1\t书名\n\n2\t第一章 初见\n\n3\t　　正文一。\n……\n6\t\n7\t第二章\n8\t再见\n\n9\t　　正文四。",
        )
        self.assertEqual(
            after,
            "1\t书名\n+\t\n2\t第一章 初见\n+\t\n3\t　　正文一。\n……\n"
            "6\t\n7\t第二章\n8\t再见\n+\t\n9\t　　正文四。",
        )

    def test_titles_in_a_row_share_one_added_line(self):
        _, after = self.panes("第一卷 风起\n第一章 初见\n正文。\n")

        self.assertEqual(after, "1\t第一卷 风起\n+\t\n2\t第一章 初见\n+\t\n3\t正文。")

    def test_both_panes_end_with_the_titles_out_of_sequence(self):
        before, after = self.panes("第一章\n\n正文。\n正文。\n第九章\n正文。\n\n第二章\n")

        self.assertEqual(
            before, "1\t第一章\n2\t\n……\n7\t\n8\t第二章\n\n章节号不按顺序、当作正文的行：\n5\t第九章"
        )
        self.assertEqual(after, before)

    def test_only_titles_out_of_sequence(self):
        result = gui.core.SpacingResult(["第九章\n"], [], 0, [(1, "第九章\n")], [], set())

        self.assertEqual(
            gui.changes_texts(result.lines, result),
            ("章节号不按顺序、当作正文的行：\n1\t第九章",) * 2,
        )

    def test_text_without_titles_leaves_the_panes_empty(self):
        self.assertEqual(self.panes("正文。\n"), ("", ""))

    def test_long_lists_are_cut_at_the_same_line_in_both_panes(self):
        limit = gui.PREVIEW_LINES
        text = "".join(f"第{n}章\n文。\n文。\n文。\n" for n in range(1, limit + 2))

        _, after = self.panes(text)

        self.assertEqual(
            after.split("\n")[-5:],
            [
                f"{4 * limit - 3}\t第{limit}章",
                gui.ADDED,
                f"{4 * limit - 2}\t文。",
                "",
                f"…… 仅显示前 {limit} 个章节标题，共 {limit + 1} 个章节标题",
            ],
        )


class WindowFlowTests(support.WindowTestCase):
    TOOL = "title-spacing"

    def setUp(self):
        super().setUp()
        self.original = "书名\r\n第一章 初见\r\n正文一。\r\n\r\n第二章 再见\r\n正文二。".encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_spaced.txt")

    def test_reading_lists_the_titles_and_previews_the_result(self):
        self.load(self.input)

        self.assertEqual(
            self.box(self.panel.titles_box),
            "1\t书名\n\n2\t第一章 初见\n\n3\t正文一。\n4\t\n5\t第二章 再见\n\n6\t正文二。",
        )
        self.assertEqual(
            self.box(self.panel.spaced_box),
            "1\t书名\n+\t\n2\t第一章 初见\n+\t\n3\t正文一。\n4\t\n5\t第二章 再见\n+\t\n6\t正文二。",
        )
        self.assertEqual(self.status(), "编码 UTF-8，共 6 行，找到 2 个章节标题，将添加 3 个空行")
        self.assertEqual(self.action(), ("normal", "添加 3 个空行并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_result_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(self.output),
            "书名\r\n\r\n第一章 初见\r\n\r\n正文一。\r\n\r\n第二章 再见\r\n\r\n正文二。".encode("utf-8"),
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(self.status(), f"已保存：{self.output}（2 个章节标题，添加 3 个空行）")
        self.assertTrue(self.continue_shown())

    def test_non_utf8_input_is_saved_as_utf8(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        self.write("书.txt", (body + "第一章 朱镕基\n正文\n").encode("gb18030"))
        self.load(self.input)

        self.panel.save()
        self.settle()

        with open(self.output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), body + "\n第一章 朱镕基\n\n正文\n")

    def test_text_already_spaced_cannot_be_saved(self):
        self.load(self.write("好.txt", "第一章\n\n正文。\n"))

        self.assertIn("前后都已有空行", self.status())
        self.assertEqual(self.box(self.panel.titles_box), "1\t第一章\n2\t")
        self.assertEqual(self.box(self.panel.spaced_box), "1\t第一章\n2\t")
        self.assertEqual(self.action(), ("disabled", "保存"))

    def test_text_without_titles_cannot_be_saved(self):
        self.load(self.write("无.txt", "2024 概述\n正文。\n"))

        self.assertIn("没有找到章节标题", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.panel.save()
        self.settle()
        self.assertFalse(os.path.exists(os.path.join(self.directory, "无_spaced.txt")))

    def test_numbered_headings_are_found_once_ticked(self):
        self.load(self.write("论文.txt", "正文。\n2024 前言\n正文。\n"))
        self.assertIn("没有找到章节标题", self.status())

        self.panel.numbered.set(True)
        self.panel.refresh()
        self.settle()

        self.assertEqual(self.box(self.panel.titles_box), "1\t正文。\n\n2\t2024 前言\n\n3\t正文。")
        self.assertEqual(self.action(), ("normal", "添加 2 个空行并保存"))

        self.panel.numbered.set(False)
        self.panel.refresh()
        self.settle()
        self.assertEqual(self.action(), ("disabled", "保存"))

    def test_ticking_before_reading_a_file_does_nothing(self):
        self.panel.numbered.set(True)
        self.panel.refresh()
        self.settle()

        self.assertEqual(self.box(self.panel.titles_box), "")

    def test_the_choice_applies_to_the_next_file(self):
        self.panel.numbered.set(True)

        self.load(self.write("论文.txt", "正文。\n2024 概述\n正文。\n"))

        self.assertEqual(self.box(self.panel.titles_box), "1\t正文。\n\n2\t2024 概述\n\n3\t正文。")

    def test_existing_output_needs_confirming(self):
        self.write("书_spaced.txt", "keep")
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
