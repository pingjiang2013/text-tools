# -*- coding: utf-8 -*-
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import split_chapters as sc

BOOK = (
    "书名\n作者：某人\n\n"
    "第一卷 风起\n\n"
    "第一章 初见\n正文一。\n他说第九章很好看。\n\n"
    "第二章 再见\n正文二。\n\n"
    "第三章 归途\n正文三。\n"
)


def lines_of(text):
    return text.splitlines(keepends=True)


def texts(lines, result):
    return ["".join(lines[part.start : part.end]) for part in result.parts]


class SplitTests(unittest.TestCase):
    def test_each_chapter_gets_a_file_and_together_they_are_the_original(self):
        lines = lines_of(BOOK)

        result = sc.split_parts(lines)

        self.assertEqual(
            result.names,
            ["00 开头.txt", "01 第一卷 风起 第一章 初见.txt", "02 第二章 再见.txt", "03 第三章 归途.txt"],
        )
        self.assertEqual("".join(texts(lines, result)), BOOK)
        self.assertEqual(texts(lines, result)[0], "书名\n作者：某人\n\n")
        self.assertEqual(texts(lines, result)[2], "第二章 再见\n正文二。\n\n")
        self.assertEqual(result.chapters, 4)

    def test_several_chapters_to_a_file(self):
        lines = lines_of(BOOK)

        result = sc.split_parts(lines, per_file=2)

        self.assertEqual(
            result.names, ["00 开头.txt", "01 第一卷 风起 - 第二章 再见.txt", "02 第三章 归途.txt"]
        )
        self.assertEqual("".join(texts(lines, result)), BOOK)

    def test_blank_lines_before_the_first_chapter_go_with_it(self):
        lines = ["\n", "第一章 甲\n", "正文。\n", "第二章 乙\n", "正文。"]

        result = sc.split_parts(lines)

        self.assertEqual(result.names, ["01 第一章 甲.txt", "02 第二章 乙.txt"])
        self.assertEqual(texts(lines, result), ["\n第一章 甲\n正文。\n", "第二章 乙\n正文。"])

    def test_a_last_title_with_nothing_under_it_keeps_its_file(self):
        lines = ["第一章 甲\n", "正文。\n", "后记\n"]

        self.assertEqual(sc.split_parts(lines).names, ["01 第一章 甲.txt", "02 后记.txt"])

    def test_a_chapter_with_its_text_on_the_title_line_gets_its_own_file(self):
        lines = lines_of(
            "第一章 初见 她推开门，看见他站在窗前。\n"
            "第二章 再见 他没有回头，只是摆了摆手。\n"
            "第三章 归途 天亮的时候，她终于到了家。\n"
        )

        result = sc.split_parts(lines)

        self.assertEqual(
            result.names, ["01 第一章 初见.txt", "02 第二章 再见.txt", "03 第三章 归途.txt"]
        )
        self.assertEqual(texts(lines, result), lines)

    def test_chapter_numbers_out_of_sequence_are_not_split(self):
        lines = lines_of(
            "第一章 甲\n正文。\n\n第二章 乙\n正文。\n\n第九章\n\n第三章 丙\n正文。\n"
        )

        result = sc.split_parts(lines)

        self.assertEqual(len(result.parts), 3)
        self.assertEqual(result.out_of_sequence, [6])

    def test_numbered_headings_only_when_asked(self):
        lines = lines_of("2023 往事\n\n正文。\n\n2024 大事记\n\n正文。\n")

        self.assertEqual(sc.split_parts(lines).parts, [])
        self.assertEqual(
            sc.split_parts(lines, numbered=True).names, ["01 2023 往事.txt", "02 2024 大事记.txt"]
        )

    def test_no_chapters_means_nothing_to_split(self):
        self.assertEqual(sc.split_parts(["只有正文。\n"]), sc.SplitResult([], [], 0, []))

    def test_per_file_must_be_positive(self):
        with self.assertRaises(ValueError):
            sc.split_parts(lines_of(BOOK), per_file=0)

    def test_line_endings_are_kept(self):
        lines = ["第一章 甲\r\n", "正文。\r\n", "第二章 乙\r\n", "正文。\r\n"]

        self.assertEqual(
            texts(lines, sc.split_parts(lines)), ["第一章 甲\r\n正文。\r\n", "第二章 乙\r\n正文。\r\n"]
        )


class NameTests(unittest.TestCase):
    def test_characters_windows_refuses_become_full_width(self):
        self.assertEqual(sc.safe_name('Chapter 1: Why? <a|b> "c" */\\'), "Chapter 1： Why？ ＜a｜b＞ ＂c＂ ＊／＼")

    def test_long_titles_are_cut_and_trailing_dots_dropped(self):
        self.assertEqual(sc.safe_name("甲" * 100), "甲" * sc.MAX_TITLE_CHARS + "…")
        self.assertEqual(sc.safe_name("第一章 等待..."), "第一章 等待")
        self.assertEqual(sc.safe_name("第一章\t甲  乙"), "第一章 甲 乙")

    def test_numbers_are_padded_to_the_same_width(self):
        parts = [sc.Part(i, i + 1, [f"第{i + 1}章"]) for i in range(120)]

        names = sc.file_names(parts)

        self.assertEqual((names[0], names[-1]), ("001 第1章.txt", "120 第120章.txt"))

    def test_default_output_dir(self):
        self.assertEqual(sc.default_output_dir("dir/书.txt"), Path("dir/书_chapters"))


class ProcessFileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        self.input = os.path.join(self.directory, "书.txt")

    def process(self, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return sc.process_file(*args, **kwargs)

    def test_writes_utf8_files_into_a_new_folder(self):
        with open(self.input, "wb") as f:
            f.write(BOOK.replace("\n", "\r\n").encode("gb18030"))

        result = self.process(self.input, encoding="gb18030")

        folder = Path(self.directory, "书_chapters")
        self.assertEqual(result.output_dir, folder)
        self.assertEqual(sorted(os.listdir(folder)), [p.name for p in result.paths])
        self.assertEqual((result.lines, result.chapters, len(result.paths)), (14, 4, 4))
        with open(folder / "02 第二章 再见.txt", "rb") as f:
            self.assertEqual(f.read(), "第二章 再见\r\n正文二。\r\n\r\n".encode("utf-8"))
        joined = b"".join(open(path, "rb").read() for path in result.paths)
        self.assertEqual(joined.decode("utf-8"), BOOK.replace("\n", "\r\n"))

    def test_existing_files_are_listed_then_overwritten(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write(BOOK)
        folder = os.path.join(self.directory, "out")
        os.mkdir(folder)
        with open(os.path.join(folder, "02 第二章 再见.txt"), "w", encoding="utf-8") as f:
            f.write("旧")

        names = sc.split_parts(lines_of(BOOK)).names
        self.assertEqual(sc.existing_names(folder, names), ["02 第二章 再见.txt"])
        self.process(self.input, folder)

        with open(os.path.join(folder, "02 第二章 再见.txt"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "第二章 再见\n正文二。\n\n")

    def test_a_file_without_chapters_is_refused(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write("只有正文。\n")

        with self.assertRaises(ValueError):
            self.process(self.input)
        self.assertFalse(os.path.exists(os.path.join(self.directory, "书_chapters")))

    def test_output_must_be_a_folder_that_exists_or_can_be_made(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write(BOOK)

        for output, message in (
            (self.input, "输出路径是文件"),
            (os.path.join(self.directory, "没有", "章节"), "输出文件夹所在的文件夹不存在"),
        ):
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                self.process(self.input, output)
        self.assertEqual(os.listdir(self.directory), [os.path.basename(self.input)])

    def test_a_part_never_overwrites_the_input(self):
        source = os.path.join(self.directory, "02 第二章 再见.txt")
        with open(source, "w", encoding="utf-8") as f:
            f.write(BOOK)

        with self.assertRaisesRegex(ValueError, "“02 第二章 再见.txt”会覆盖输入文件"):
            self.process(source, self.directory)

        self.assertEqual(os.listdir(self.directory), ["02 第二章 再见.txt"])
        with open(source, encoding="utf-8") as f:
            self.assertEqual(f.read(), BOOK)

    def test_main_takes_the_options(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write(BOOK)
        folder = os.path.join(self.directory, "out")

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sc.main([self.input, "-o", folder, "--per-file", "2"]), 0)

        self.assertEqual(len(os.listdir(folder)), 3)

    def test_main_rejects_zero_chapters_per_file(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            sc.main([self.input, "--per-file", "0"])

    def test_main_reports_a_missing_file(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(sc.main([self.input]), 1)
        self.assertIn("找不到文件", err.getvalue())


if __name__ == "__main__":
    unittest.main()
