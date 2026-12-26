# -*- coding: utf-8 -*-
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import normalize_body_indent_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def test_summary(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 3, 2), "编码 UTF-8，共 3 行，保留 2 个标题行，没有正文行"
        )
        self.assertEqual(
            gui.preview_summary("gb18030", 5, 1, 3, 0),
            "编码 gb18030，共 5 行，保留 1 个标题行，3 个正文行都已是两个全角空格开头，无需改动",
        )
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 9, 0, 7, 4),
            "编码 UTF-8，共 9 行，将调整 4 个正文行的缩进",
        )

    def test_summary_counts_titles_to_space(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 5, 1, 3, 0, 0, 1),
            "编码 UTF-8，共 5 行，保留 1 个标题行，将调整 1 个标题行的空格，3 个正文行都已是两个全角空格开头",
        )

    def test_summary_counts_titles_out_of_sequence(self):
        self.assertEqual(
            gui.preview_summary("utf-8-sig", 6, 2, 4, 3, 1),
            "编码 UTF-8，共 6 行，1 个章节号不按顺序，当作正文，保留 2 个标题行，将调整 3 个正文行的缩进",
        )


    def test_both_panes_have_the_same_line_on_each_row(self):
        limit = gui.gui_panel.PREVIEW_LINES
        lines = [f"第{n}章 名\n" if n % 2 else "正文。\n" for n in range(1, 2 * limit + 5)]
        lines = [line.replace(f"第{n}章", f"第{n // 2 + 1}章") for n, line in enumerate(lines, 1)]

        before, after = gui.changes_texts(lines, gui.core.indent_body(lines))

        before, after = before.split("\n"), after.split("\n")
        self.assertEqual(before[0], "2\t正文。")
        self.assertEqual(after[0], "2\t　　正文。")
        self.assertIn("1\t第1章　名", after)
        self.assertEqual(
            [row.split("\t")[0] for row in before], [row.split("\t")[0] for row in after]
        )
        self.assertEqual(before.count(f"…… 仅显示前 {limit} 个，共 {limit + 2} 个"), 2)

    def test_nothing_to_list(self):
        self.assertEqual(gui.changes_texts([], gui.core.indent_body([])), ("", ""))


class WindowFlowTests(support.WindowTestCase):
    TOOL = "body-indent"

    def setUp(self):
        super().setUp()
        self.original = (
            "第一章\r\n正文一。\r\n　　　正文二。\r\n第九章\r\n第二章 离别\r\n　　正文三。"
        ).encode("utf-8")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_indented.txt")

    def test_reading_lists_the_titles_and_previews_the_result(self):
        self.load(self.input)

        self.assertEqual(
            self.box(self.panel.original_box),
            "2\t正文一。\n3\t　　　正文二。\n4\t第九章\n\n标题行（不加缩进）：\n1\t第一章\n"
            "5\t第二章 离别\n\n章节号不按顺序、当作正文的行：\n4\t第九章",
        )
        self.assertEqual(
            self.box(self.panel.indented_box),
            "2\t　　正文一。\n3\t　　正文二。\n4\t　　第九章\n\n标题行（不加缩进）：\n1\t第一章\n"
            "5\t第二章　离别\n\n章节号不按顺序、当作正文的行：\n4\t第九章",
        )
        self.assertEqual(
            self.status(),
            "编码 UTF-8，共 6 行，1 个章节号不按顺序，当作正文，保留 2 个标题行，"
            "将调整 1 个标题行的空格，将调整 3 个正文行的缩进",
        )
        self.assertEqual(self.action(), ("normal", "调整 4 行并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_result_with_its_line_endings_and_leaves_the_input(self):
        self.load(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(
            self.read_bytes(self.output),
            "第一章\r\n　　正文一。\r\n　　正文二。\r\n　　第九章\r\n第二章　离别\r\n　　正文三。".encode(
                "utf-8"
            ),
        )
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertEqual(
            self.status(), f"已保存：{self.output}（调整了 3 个正文行的缩进，调整了 1 个标题行的空格）"
        )
        self.assertTrue(self.continue_shown())

    def test_lines_are_never_joined(self):
        # 换行修复 would join these: most lines are indented, so it takes the
        # unindented ones as the rest of the paragraph above.
        self.load(self.write("段落.txt", "　　他走进房间。\n她看着他。\n　　他坐了下来。\n"))

        self.assertEqual(self.box(self.panel.original_box), "2\t她看着他。")
        self.assertEqual(self.box(self.panel.indented_box), "2\t　　她看着他。")
        self.assertEqual(self.action(), ("normal", "调整 1 行并保存"))

    def test_non_utf8_input_is_saved_as_utf8(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        self.write("书.txt", (body + "第一章\n正文。\n").encode("gb18030"))
        self.load(self.input)

        self.panel.save()
        self.settle()

        with open(self.output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), "　　" + body.replace("\n", "\n　　", 39) + "第一章\n　　正文。\n")

    def test_indented_text_cannot_be_saved(self):
        self.load(self.write("好.txt", "第一章\n　　正文。\n\n　　正文。\n"))

        self.assertIn("2 个正文行都已是两个全角空格开头，无需改动", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.panel.save()
        self.settle()
        self.assertFalse(os.path.exists(os.path.join(self.directory, "好_indented.txt")))

    def test_spacing_titles_alone_can_be_saved(self):
        self.load(self.write("标题.txt", "第一章 初见\n　　正文。\n"))

        self.assertEqual(self.action(), ("normal", "调整 1 行并保存"))
        self.panel.save()
        self.settle()
        self.assertEqual(
            self.read_bytes(os.path.join(self.directory, "标题_indented.txt")),
            "第一章　初见\n　　正文。\n".encode("utf-8"),
        )
        self.assertEqual(
            self.status(),
            f"已保存：{os.path.join(self.directory, '标题_indented.txt')}（调整了 1 个标题行的空格）",
        )

    def test_text_without_body_cannot_be_saved(self):
        self.load(self.write("目录.txt", "第一章\n\n第二章\n"))

        self.assertIn("保留 2 个标题行，没有正文行", self.status())
        self.assertEqual(self.action(), ("disabled", "保存"))

    def test_existing_output_needs_confirming(self):
        self.write("书_indented.txt", "keep")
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

        self.assertEqual(self.box(self.panel.original_box), "")
        self.assertEqual(self.box(self.panel.indented_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))


if __name__ == "__main__":
    unittest.main()
