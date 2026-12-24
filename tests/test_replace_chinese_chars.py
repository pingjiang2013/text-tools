# -*- coding: utf-8 -*-
import contextlib
import io
import tempfile
import unittest
from pathlib import Path

import replace_chinese_chars
from replace_chinese_chars import replace_chinese, replace_outside_titles


class ReplaceChineseTests(unittest.TestCase):
    def test_replaces_simplified_and_traditional_characters(self):
        self.assertEqual(replace_chinese("简体與繁體"), ("大大大大大", 5))

    def test_replaces_characters_outside_the_main_block(self):
        # Extension A, Extension B, Extension G, a compatibility ideograph, 〇, 々.
        self.assertEqual(replace_chinese("㐀𠀀𰀀豈〇々"), ("大" * 6, 6))

    def test_keeps_everything_that_is_not_a_chinese_character(self):
        text = "Abc 123，。！？「」《》　かなカナ한글🙂�"
        self.assertEqual(replace_chinese(text), (text, 0))

    def test_keeps_text_around_replaced_characters(self):
        self.assertEqual(
            replace_chinese("第1章：Hello，世界！"), ("大1大：Hello，大大！", 4)
        )


class ChapterTitleTests(unittest.TestCase):
    def test_chapter_title_lines_stay_as_they_were(self):
        text = "楔子\n那年冬天。\n第一章 初见\n她推开门。\n第二章 再会\r\n雨。"
        self.assertEqual(
            replace_outside_titles(text),
            ("楔子\n大大大大。\n第一章 初见\n大大大大。\n第二章 再会\r\n大。", 9, 3),
        )

    def test_a_chapter_name_on_the_next_line_is_kept(self):
        self.assertEqual(
            replace_outside_titles("第一章\n初见\n　　正文。\n"),
            ("第一章\n初见\n　　大大。\n", 2, 2),
        )

    def test_chapter_number_out_of_sequence_is_replaced(self):
        text = "第一章\n正文。\n第九章\n正文。\n第二章\n正文。\n"
        self.assertEqual(
            replace_outside_titles(text),
            ("第一章\n大大。\n大大大\n大大。\n第二章\n大大。\n", 9, 2),
        )

    def test_title_with_body_text_after_it_is_replaced(self):
        # Not a title line: the sentence after the number is body text.
        self.assertEqual(replace_outside_titles("第一章 初见 她推开门。"), ("大大大 大大 大大大大。", 9, 0))

    def test_numbered_headings_are_not_chapter_titles(self):
        self.assertEqual(replace_outside_titles("2024 前言\n1.5倍速"), ("2024 大大\n1.5大大", 4, 0))

    def test_dotted_headings_are_chapter_titles(self):
        self.assertEqual(
            replace_outside_titles("1. 前言\n正文。\n一、概述"), ("1. 前言\n大大。\n一、概述", 2, 2))


class ProcessFileTests(unittest.TestCase):
    def setUp(self):
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        self.root = Path(temp_dir.name)
        self.source = self.root / "source.txt"

    def process(self, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()):
            return replace_chinese_chars.process_file(*args, **kwargs)

    def test_default_output_leaves_the_input_alone(self):
        self.source.write_text("汉字abc", encoding="utf-8")

        output, count = self.process(str(self.source))

        self.assertEqual(Path(output), self.root / "source_da.txt")
        self.assertEqual(count, 2)
        self.assertEqual(Path(output).read_bytes(), "大大abc".encode("utf-8"))
        self.assertEqual(self.source.read_text(encoding="utf-8"), "汉字abc")

    def test_keeps_mixed_line_endings_and_a_missing_final_one(self):
        self.source.write_bytes("一\r\n二\n三\r四".encode("utf-8"))

        output, _ = self.process(str(self.source))

        self.assertEqual(
            Path(output).read_bytes(), "大\r\n大\n大\r大".encode("utf-8")
        )

    def test_reads_gb18030_and_writes_utf8(self):
        self.source.write_bytes("中文，abc\n".encode("gb18030"))

        output, count = self.process(str(self.source), encoding="gb18030")

        self.assertEqual(count, 2)
        self.assertEqual(
            Path(output).read_bytes(), "大大，abc\n".encode("utf-8")
        )

    def test_drops_a_utf8_bom_rather_than_keeping_it_as_text(self):
        self.source.write_bytes(b"\xef\xbb\xbf" + "中".encode("utf-8"))

        output, _ = self.process(str(self.source))

        self.assertEqual(Path(output).read_bytes(), "大".encode("utf-8"))

    def test_empty_file(self):
        self.source.write_bytes(b"")

        output, count = self.process(str(self.source))

        self.assertEqual(count, 0)
        self.assertEqual(Path(output).read_bytes(), b"")

    def test_rejects_writing_over_the_input(self):
        self.source.write_text("中", encoding="utf-8")

        with self.assertRaisesRegex(ValueError, "不能与输入文件相同"):
            self.process(str(self.source), str(self.source))
        self.assertEqual(self.source.read_text(encoding="utf-8"), "中")


class MainTests(unittest.TestCase):
    def test_missing_file_returns_an_error(self):
        with contextlib.redirect_stderr(io.StringIO()) as stderr:
            status = replace_chinese_chars.main(["no_such_file.txt"])

        self.assertEqual(status, 1)
        self.assertIn("找不到文件", stderr.getvalue())

    def test_bad_encoding_returns_an_error(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            source = Path(temp_dir) / "source.txt"
            source.write_text("中", encoding="utf-8")

            with contextlib.redirect_stderr(io.StringIO()) as stderr:
                status = replace_chinese_chars.main(
                    [str(source), "--encoding", "no-such-codec"]
                )

        self.assertEqual(status, 1)
        self.assertIn("处理失败", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
