# -*- coding: utf-8 -*-
import os
import sys
import threading
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import gui_panel
    import text_tools_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None


@unittest.skipIf(gui is None, support.SKIP_REASON)
class ArgumentTests(unittest.TestCase):
    def test_defaults(self):
        args = gui.parse_args([])

        self.assertEqual((args.tool, args.input), ("linebreaks", None))

    def test_tool_and_input(self):
        args = gui.parse_args(["--tool", "merge", "书.txt"])

        self.assertEqual((args.tool, args.input), ("merge", "书.txt"))

    def test_unknown_tool_is_refused(self):
        with patch("sys.stderr"), self.assertRaises(SystemExit):
            gui.parse_args(["--tool", "nope"])

    def test_tools_are_listed_once_each(self):
        self.assertEqual(
            gui.TOOL_KEYS,
            [
                "quotes",
                "linebreaks",
                "linebreaks-simple",
                "remove-lines",
                "remove-blank",
                "remove-spaces",
                "chapter-numbers",
                "title-spacing",
                "title-indent",
                "body-indent",
                "replace-han",
                "fullwidth",
                "convert-encoding",
                "split-chapters",
                "merge",
            ],
        )

    def test_every_window_script_declares_the_same_dependencies(self):
        # Each one can be run alone, and the window it opens holds every tool.
        import re

        def dependencies(path):
            with open(path, encoding="utf-8") as f:
                block = re.search(r"^# /// script\n(.*?)^# ///$", f.read(), re.M | re.S)
            return block.group(1) if block else None

        expected = dependencies(gui.__file__)
        self.assertIn("customtkinter", expected)
        for panel in gui.PANELS:
            module = sys.modules[panel.__module__]
            with self.subTest(module.__name__):
                self.assertEqual(dependencies(module.__file__), expected)

    def test_each_tool_script_opens_the_window_at_its_tool(self):
        import chapter_numbers_gui
        import convert_encoding_gui
        import fix_text_linebreaks_gui
        import fullwidth_to_halfwidth_gui
        import join_text_lines_gui
        import merge_texts_gui
        import normalize_body_indent_gui
        import normalize_quotes_gui
        import remove_blank_lines_gui
        import remove_lines_by_content_gui
        import remove_spaces_gui
        import replace_chinese_chars_gui
        import split_chapters_gui
        import title_indent_gui
        import title_spacing_gui

        for module in (
            normalize_quotes_gui,
            fix_text_linebreaks_gui,
            join_text_lines_gui,
            remove_lines_by_content_gui,
            remove_blank_lines_gui,
            remove_spaces_gui,
            chapter_numbers_gui,
            title_spacing_gui,
            title_indent_gui,
            normalize_body_indent_gui,
            replace_chinese_chars_gui,
            fullwidth_to_halfwidth_gui,
            convert_encoding_gui,
            split_chapters_gui,
            merge_texts_gui,
        ):
            with self.subTest(module.__name__), patch.object(
                gui, "main", return_value=0
            ) as main, patch.object(sys, "argv", ["x.py", "书.txt"]):
                self.assertEqual(module.main(), 0)
                main.assert_called_once_with(["--tool", module.TOOL, "书.txt"])


class VersionTests(support.WindowTestCase):
    def test_the_window_shows_the_version(self):
        self.assertRegex(gui.VERSION, r"^\d+\.\d+\.\d+$")
        self.assertEqual(self.app.version_label.cget("text"), f"v{gui.VERSION}")


class OpenLineTests(support.WindowTestCase):
    """Double-clicking a row of a lower left pane opens the input file there."""

    TEXT = (
        "书名\r\n\r\n第1章 甲\r\n他说：\"你好\r\n\"走吧。\r\n正文。\r\n\r\n第2章 乙Ａ\r\n正文。\r\n"
    )

    def setUp(self):
        super().setUp()
        self.input = self.write("书.txt", self.TEXT)
        patcher = patch.object(gui.gui_panel, "open_at_line", return_value=True)
        self.open_at_line = patcher.start()
        self.addCleanup(patcher.stop)

    def left_box(self, panel):
        for name in ("original_box", "titles_box", "preview_box", "files_box"):
            if hasattr(panel, name):
                return getattr(panel, name)
        return panel.changes_box

    def double_click(self, box, row, y=10):
        """Double-click at height y, with row shown from 0 to 20.

        The window is hidden, so its rows have no position of their own.
        """
        with patch.object(box, "index", return_value=f"{row}.0"), patch.object(
            box, "dlineinfo", return_value=(0, 0, 100, 20, 15)
        ):
            for _ in range(2):
                box._textbox.event_generate("<ButtonPress-1>", x=5, y=y)
                box._textbox.event_generate("<ButtonRelease-1>", x=5, y=y)
            self.root.update()

    def test_every_single_file_tool_opens_the_line_shown(self):
        self.load(self.input)
        lines = self.TEXT.split("\r\n")
        for key, panel in self.app.panels.items():
            if not panel.needs_file:
                continue
            with self.subTest(key):
                self.app.show_tool(key)
                self.settle()
                if key == "remove-lines":
                    panel.keyword.set("第2章")
                box = self.left_box(panel)
                rows = self.box(box).split("\n")
                row = next(
                    (n for n, text in enumerate(rows, 1) if "第2章" in text), len(rows)
                )
                expected = 5 if key == "quotes" else lines.index("第2章 乙Ａ") + 1
                self.open_at_line.reset_mock()

                self.double_click(box, row)

                self.open_at_line.assert_called_once_with(self.input, expected)

    def test_a_row_of_the_right_pane_opens_at_its_line_too(self):
        self.load(self.write("书.txt", "第一章\n正文。\n第二章\n正文。\n\n　　第三章 Ａ\n正文。\n"))
        for key, name, rows in (
            ("title-indent", "changes_box", ["6\t2 个全角空格 → 无缩进\t第三章 Ａ"]),
            ("fullwidth", "converted_box", ["6\t　　第三章 A"]),
            ("remove-blank", "kept_box", ["4\t正文。", "6\t　　第三章 Ａ"]),
            (
                "body-indent",
                "indented_box",
                ["2\t　　正文。", "4\t　　正文。", "7\t　　正文。", "", "标题行（不加缩进）：",
                 "1\t第一章", "3\t第二章", "6\t第三章　Ａ"],
            ),
            (
                "title-spacing",
                "spaced_box",
                ["1\t第一章", "+\t", "2\t正文。", "+\t", "3\t第二章", "+\t", "4\t正文。",
                 "5\t", "6\t　　第三章 Ａ", "+\t", "7\t正文。"],
            ),
        ):
            with self.subTest(key):
                self.app.show_tool(key)
                self.settle()
                box = getattr(self.app.panels[key], name)
                self.assertEqual(self.box(box).split("\n"), rows)
                self.open_at_line.reset_mock()

                row = next(n for n, text in enumerate(rows, 1) if text.startswith("6\t"))
                self.double_click(box, row)

                self.open_at_line.assert_called_once_with(self.input, 6)

    def test_space_below_the_last_row_opens_nothing(self):
        self.load(self.input)
        box = self.panel.original_box

        self.double_click(box, 1, y=30)

        self.open_at_line.assert_not_called()

    def test_empty_panes_and_notes_open_nothing(self):
        box = self.panel.original_box
        self.panel.open_row(box, 1, gui.gui_panel.line_of_original)
        self.load(self.input)
        gui.gui_panel.set_text(box, "章节号不按顺序、当作正文的行：")
        self.panel.open_row(box, 1, gui.gui_panel.line_of_listed)

        self.open_at_line.assert_not_called()
        self.assertIsNone(
            gui.gui_panel.line_of_original(gui.gui_panel.PREVIEW_LINES + 1, "")
        )

    def test_problems_are_shown(self):
        self.load(self.input)
        box = self.panel.original_box

        self.open_at_line.return_value = False
        self.panel.open_row(box, 1, gui.gui_panel.line_of_original)
        self.assertIn("没有找到能跳到指定行的编辑器", self.status())

        os.remove(self.input)
        self.panel.open_row(box, 1, gui.gui_panel.line_of_original)
        self.assertEqual(self.status(), "找不到输入文件")


class SharedFileTests(support.WindowTestCase):
    def setUp(self):
        super().setUp()
        self.input = self.write("书.txt", "广告：删除\n中文\n")
        self.panels = self.app.panels

    def test_messages_wrap_inside_the_window_on_a_scaled_display(self):
        for scale, expected in ((1, 760), (2, 360)):
            with self.subTest(scale), patch.object(
                gui.gui_panel.ctk.ScalingTracker, "get_widget_scaling", return_value=scale
            ):
                self.assertEqual(gui.gui_panel.wrap_width(self.root, 800), expected)

    def test_window_opens_at_the_chosen_tool(self):
        for key in gui.TOOL_KEYS:
            with self.subTest(key):
                app = gui.App(self.root, key)
                self.addCleanup(lambda app=app: self.root.after_cancel(app.poll_id))
                self.assertEqual(app.active, key)
                self.assertEqual(app.title_label.cget("text"), app.panels[key].title)

    def test_window_is_never_shorter_than_the_sidebar(self):
        sidebar = self.app.nav_buttons[gui.TOOL_KEYS[-1]].master
        sidebar.grid_propagate(True)
        self.root.update_idletasks()
        needed = sidebar.winfo_reqheight()
        sidebar.grid_propagate(False)
        _, min_height = self.root.wm_minsize()  # In pixels, after scaling.
        self.assertGreaterEqual(min_height, needed)
        self.assertEqual(sidebar.cget("width"), gui.SIDEBAR_WIDTH)

    def test_file_is_read_once_for_every_single_file_tool(self):
        real_read = gui_panel.read_document
        with patch.object(gui_panel, "read_document", side_effect=real_read) as read:
            self.load(self.input)
            for key in (
                "remove-lines",
                "remove-blank",
                "remove-spaces",
                "chapter-numbers",
                "title-spacing",
                "title-indent",
                "body-indent",
                "replace-han",
                "fullwidth",
                "convert-encoding",
                "split-chapters",
                "quotes",
                "linebreaks-simple",
                "linebreaks",
            ):
                self.app.show_tool(key)
                self.settle()

        read.assert_called_once()
        self.assertIn("将替换 6 个汉字", self.status(self.panels["replace-han"]))
        self.assertIn("共 2 行", self.status(self.panels["remove-lines"]))

    def test_every_tool_saves_what_it_showed(self):
        # Even when something else has changed the file since it was read.
        text = "第1章 甲\n\n正文 一，\n他说：\"好\n\"走。\n广告Ａ\n　第2章 乙\n正文二。\n"
        self.app.confirm_overwrite = lambda path: True  # Two tools save to 书_fixed.txt.
        for key, panel in self.panels.items():
            if not panel.needs_file:
                continue
            with self.subTest(key):
                self.app.show_tool(key)
                self.settle()
                self.write("书.txt", text)
                if key == "remove-lines":
                    panel.keyword.set("广告")
                self.load(self.input)
                panel.save()
                self.settle()
                output = panel.output_path.get()
                parts = sorted(os.listdir(output)) if os.path.isdir(output) else [""]
                paths = [os.path.join(output, part) if part else output for part in parts]
                expected = [self.read_bytes(path) for path in paths]
                for path in paths:
                    os.remove(path)

                self.write("书.txt", "别的内容。\n")
                panel.save()
                self.settle()

                self.assertEqual([self.read_bytes(path) for path in paths], expected)

    def test_an_error_in_the_window_itself_does_not_stop_it(self):
        def broken(_result):
            raise RuntimeError("坏了")

        with patch.object(self.root, "report_callback_exception") as report:
            self.app.run(lambda: None, "正在读取…", broken)
            self.settle()
        report.assert_called_once()

        self.load(self.input)

        self.assertIn("编码 UTF-8", self.status())

    def test_merge_hides_the_input_file(self):
        self.app.show_tool("merge")
        self.root.update()

        self.assertFalse(self.app.file_card.winfo_manager())

        self.app.show_tool("quotes")
        self.root.update()
        self.assertTrue(self.app.file_card.winfo_manager())

    def test_changing_the_input_forgets_the_file_everywhere(self):
        self.load(self.input)
        self.app.show_tool("remove-lines")
        self.panels["remove-lines"].keyword.set("广告")

        self.app.input_path.set(self.input + "x")

        for key in ("linebreaks", "remove-lines"):
            self.assertEqual(self.status(self.panels[key]), "输入文件已更改，按回车键读取")
            self.assertEqual(self.action(self.panels[key])[0], "disabled")
        self.assertIsNone(self.app.document)

    def test_missing_input_is_reported(self):
        self.load(os.path.join(self.directory, "missing.txt"))

        self.assertEqual(self.status(), "找不到输入文件")
        self.assertEqual(self.status(self.panels["quotes"]), "找不到输入文件")

    def test_failed_read_is_reported(self):
        with patch.object(gui_panel, "read_document", side_effect=OSError("拒绝访问")):
            self.load(self.input)

        self.assertEqual(self.status(), "处理失败：拒绝访问")
        self.assertIsNone(self.app.document)

    def test_a_failed_reread_leaves_no_old_summary(self):
        self.load(self.input)
        self.app.show_tool("quotes")
        self.settle()

        with patch.object(gui_panel, "read_document", side_effect=OSError("拒绝访问")):
            self.app.load()
            self.settle()

        self.assertEqual(self.status(self.panels["quotes"]), "处理失败：拒绝访问")
        self.assertEqual(self.status(self.panels["linebreaks"]), gui_panel.READY_MESSAGE)

    def test_choosing_an_encoding_rereads_a_read_file_only(self):
        with patch.object(gui_panel, "read_document") as read:
            self.app.encoding.set("Big5")
        read.assert_not_called()

        self.write("书.txt", "這是\n".encode("big5"))
        self.load(self.input)
        self.app.encoding.set("GB18030")
        self.settle()
        self.app.encoding.set("Big5")
        self.settle()

        self.assertEqual(self.app.document.encoding, "big5")
        self.assertEqual(self.app.document.text, "這是\n")

    def test_continue_makes_the_saved_file_the_next_input(self):
        self.app.show_tool("remove-lines")
        panel = self.panels["remove-lines"]
        panel.keyword.set("广告")
        self.load(self.input)
        panel.save()
        self.settle()
        output = os.path.join(self.directory, "书_filtered.txt")

        panel.continue_with_result()
        self.settle()

        self.assertEqual(self.app.input_path.get(), output)
        self.assertEqual(self.app.document.path, output)
        self.assertFalse(self.continue_shown(panel))
        self.app.show_tool("replace-han")
        self.settle()
        self.assertIn("共 1 行，将替换 2 个汉字", self.status(self.panels["replace-han"]))

    def test_continuing_reads_a_utf8_result_as_utf8(self):
        gb = self.write("国标.txt", "广告：删除\n中文\n".encode("gb18030"))
        self.app.encoding.set("GB18030")
        self.app.show_tool("remove-lines")
        panel = self.panels["remove-lines"]
        panel.keyword.set("广告")
        self.load(gb)
        panel.save()
        self.settle()

        panel.continue_with_result()
        self.settle()

        self.assertEqual(self.app.encoding.get(), "UTF-8")
        self.assertEqual(self.app.document.text, "中文\n")

    def test_merged_file_continues_in_the_last_single_file_tool(self):
        self.app.show_tool("quotes")
        self.app.show_tool("merge")
        merge = self.panels["merge"]
        folder = os.path.join(self.directory, "parts")
        os.mkdir(folder)
        for name in ("1.txt", "2.txt"):
            with open(os.path.join(folder, name), "w", encoding="utf-8") as f:
                f.write(f'"{name}\n"\n')
        merge.folder.set(folder)
        merge.scan()
        self.settle()
        merge.merge()
        self.settle()
        self.assertTrue(self.continue_shown(merge))

        merge.continue_with_result()
        self.settle()

        self.assertEqual(self.app.active, "quotes")
        self.assertEqual(self.app.input_path.get(), os.path.join(folder, "merged.txt"))
        self.assertIn("将移回 2 处引号", self.status(self.panels["quotes"]))

    def test_tools_cannot_be_switched_while_working(self):
        release = threading.Event()
        real_read = gui_panel.read_document

        def slow_read(*args):
            release.wait(5)
            return real_read(*args)

        with patch.object(gui_panel, "read_document", side_effect=slow_read):
            self.app.input_path.set(self.input)
            self.app.load()
            self.root.update()
            self.assertTrue(self.app.busy)
            self.assertEqual(self.app.nav_buttons["merge"].cget("state"), "disabled")

            self.app.show_tool("merge")
            self.assertEqual(self.app.active, "linebreaks")
            release.set()
            self.settle()

        self.assertEqual(self.app.nav_buttons["merge"].cget("state"), "normal")


if __name__ == "__main__":
    unittest.main()
