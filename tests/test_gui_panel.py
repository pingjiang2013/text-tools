# -*- coding: utf-8 -*-
import contextlib
import io
import os
import tempfile
import unittest

try:
    import gui_panel
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui_panel = None


@unittest.skipIf(gui_panel is None, "run with: uv run --with customtkinter")
class FormChecksTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        self.input = os.path.join(self.directory, "书.txt")
        with open(self.input, "w", encoding="utf-8") as f:
            f.write("正文\n")

    def assert_rejected(self, check, *args, message):
        with self.assertRaises(gui_panel.FormError) as caught:
            check(*args)
        self.assertEqual(caught.exception.args[0], message)

    def test_input_must_be_an_existing_file(self):
        self.assert_rejected(gui_panel.check_input, " ", message="请选择要处理的文件")
        self.assert_rejected(
            gui_panel.check_input, self.directory, message="找不到输入文件"
        )
        gui_panel.check_input(self.input)

    def test_output_is_checked(self):
        check = gui_panel.check_output
        self.assert_rejected(check, self.input, " ", message="请选择输出文件")
        self.assert_rejected(
            check, self.input, self.input, message="输出文件不能与输入文件相同"
        )
        self.assert_rejected(
            check, self.input, "书.txt", message="输出文件不能与输入文件相同"
        )
        self.assert_rejected(
            check, self.input, self.directory, message="输出路径是文件夹，请填写文件名"
        )
        self.assert_rejected(
            check,
            self.input,
            os.path.join(self.directory, "missing", "out.txt"),
            message="输出文件夹不存在",
        )
        self.assert_rejected(
            check, os.path.join(self.directory, "gone.txt"), "out.txt",
            message="找不到输入文件",
        )

    def test_bare_output_name_goes_next_to_the_input(self):
        self.assertEqual(
            gui_panel.check_output(self.input, "out.txt"),
            os.path.join(self.directory, "out.txt"),
        )

    def test_full_output_path_is_kept(self):
        with tempfile.TemporaryDirectory() as elsewhere:
            path = os.path.join(elsewhere, "out.txt")

            self.assertEqual(gui_panel.check_output(self.input, path), path)


@unittest.skipIf(gui_panel is None, "run with: uv run --with customtkinter")
class TextTests(unittest.TestCase):
    def test_short_text_is_shown_whole(self):
        self.assertEqual(gui_panel.clip_lines(["一\n", "二\r\n", "三"]), "一\n二\n三")

    def test_long_text_is_clipped_and_says_so(self):
        lines = ["行\n"] * (gui_panel.PREVIEW_LINES + 1)

        text = gui_panel.clip_lines(lines)

        self.assertEqual(text.count("行\n"), gui_panel.PREVIEW_LINES)
        self.assertIn(f"共 {gui_panel.PREVIEW_LINES + 1} 行", text)

    def test_long_lines_are_clipped(self):
        self.assertEqual(
            gui_panel.clip_line("x" * (gui_panel.PREVIEW_LINE_CHARS + 1) + "\n"),
            "x" * gui_panel.PREVIEW_LINE_CHARS + "……",
        )

    def test_rows_of_a_list_are_read_back_as_lines_of_the_file(self):
        row = gui_panel.listed(12, "　　第一章 初见\r\n")

        self.assertEqual(row, "12\t　　第一章 初见")
        self.assertEqual(gui_panel.line_of_listed(1, row), 12)

    def test_list_text_heads_only_the_notes_that_have_rows(self):
        self.assertEqual(
            gui_panel.list_text(["1\t甲"], ("没有", []), ("另外", ["2\t乙", "3\t丙"])),
            "1\t甲\n\n另外：\n2\t乙\n3\t丙",
        )
        self.assertEqual(gui_panel.list_text([], ("另外", ["2\t乙"])), "另外：\n2\t乙")
        self.assertEqual(gui_panel.list_text([]), "")

    def test_titles_text_lists_titles_out_of_sequence(self):
        self.assertEqual(
            gui_panel.titles_text([(1, "第一章\n")], [(5, "第九章\n")]),
            "1\t第一章\n\n章节号不按顺序、当作正文的行：\n5\t第九章",
        )
        self.assertEqual(
            gui_panel.titles_text([], [(5, "第九章\n")]), "章节号不按顺序、当作正文的行：\n5\t第九章"
        )

    def test_titles_text_shows_numbers_without_indents_or_line_endings(self):
        self.assertEqual(
            gui_panel.titles_text([(2, "　　第一章 初见\r\n"), (9, "后记")]), "2\t第一章 初见\n9\t后记"
        )

    def test_titles_text_clips_long_lists(self):
        titles = [(n, "第一章\n") for n in range(1, gui_panel.PREVIEW_LINES + 2)]

        text = gui_panel.titles_text(titles)

        self.assertEqual(text.count("\t"), gui_panel.PREVIEW_LINES)
        self.assertIn(f"共 {gui_panel.PREVIEW_LINES + 1} 个", text)

    def test_encoding_label(self):
        self.assertEqual(gui_panel.encoding_label("utf-8-sig"), "UTF-8")
        self.assertEqual(gui_panel.encoding_label("gb18030"), "gb18030")

    def test_every_encoding_choice_is_a_real_codec(self):
        for label, codec in gui_panel.ENCODINGS.items():
            with self.subTest(label):
                if codec is not None:
                    b"".decode(codec)

    def test_read_document_detects_the_encoding_quietly(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "书.txt")
            text = "这是一段用来检测编码的中文内容。\r\n" * 40
            with open(path, "wb") as f:
                f.write(text.encode("gb18030"))

            printed = io.StringIO()
            with contextlib.redirect_stdout(printed), contextlib.redirect_stderr(printed):
                document = gui_panel.read_document(path)

        self.assertEqual(document.text, text)
        self.assertEqual(document.lines, ["这是一段用来检测编码的中文内容。\r\n"] * 40)
        self.assertNotEqual(document.encoding, "utf-8-sig")
        self.assertEqual(document.replaced, 0)
        self.assertEqual(printed.getvalue(), "")
        self.assertEqual(document.path, path)


if __name__ == "__main__":
    unittest.main()
