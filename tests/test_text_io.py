# -*- coding: utf-8 -*-
import codecs
import os
import tempfile
import unittest
from unittest.mock import patch

from text_io import (
    REPLACEMENT_CHAR,
    is_blank,
    line_ending,
    read_decoded,
    read_lines,
    read_text,
    split_lines,
    suffixed_path,
    without_ending,
    write_lines,
)


class ReadTextTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "书.txt")

    def write(self, raw):
        with open(self.path, "wb") as f:
            f.write(raw)

    def test_utf8_after_a_long_ascii_start_is_read_whole(self):
        self.write(b"a\n" * 40000 + "结尾\n".encode("utf-8"))

        lines, encoding, replaced = read_text(self.path)

        self.assertEqual(lines[-1], "结尾\n")
        self.assertEqual((encoding, replaced), ("utf-8-sig", 0))

    def test_bom_and_windows_line_endings_are_removed(self):
        self.write("﻿第一行\r\n第二行\r\n".encode("utf-8"))

        self.assertEqual(read_text(self.path)[0], ["第一行\n", "第二行\n"])

    def test_read_decoded_keeps_every_line_ending(self):
        self.write("一\r\n二\r三\n".encode("utf-8"))

        self.assertEqual(read_decoded(self.path)[0], "一\r\n二\r三\n")

    def test_gb18030_is_used_when_detection_is_unavailable(self):
        self.write("这是中文。\n".encode("gb18030"))

        with patch("text_io._detect_encoding", None):
            lines, encoding, _ = read_text(self.path)

        self.assertEqual((lines, encoding), (["这是中文。\n"], "gb18030"))

    def test_gb18030_is_tried_when_detection_guesses_wrong(self):
        self.write("这是中文。\n".encode("gb18030"))

        with patch("text_io._detect_encoding", return_value="ascii"):
            self.assertEqual(read_text(self.path)[0], ["这是中文。\n"])

    def test_unknown_detected_encoding_is_skipped(self):
        self.write("这是中文。\n".encode("gb18030"))

        with patch("text_io._detect_encoding", return_value="not-a-codec"):
            self.assertEqual(read_text(self.path)[1], "gb18030")

    def test_undecodable_bytes_are_marked_and_counted_not_dropped(self):
        self.write("前文".encode("gb18030") + b"\xff" + "后文\n".encode("gb18030"))

        with patch("text_io._detect_encoding", None):
            lines, encoding, replaced = read_text(self.path)

        self.assertEqual(lines, ["前文" + REPLACEMENT_CHAR + "后文\n"])
        self.assertEqual((encoding, replaced), ("gb18030", 1))

    def test_single_byte_guess_does_not_garble_damaged_gb18030(self):
        text = "第一章 开始\n　　这是一段中文正文，后面有一个坏字节。\n"
        self.write(text.encode("gb18030") + b"\xff\n")

        with patch("text_io._detect_encoding", return_value="KOI8-R"):
            lines, encoding, replaced = read_text(self.path)

        self.assertEqual((encoding, replaced), ("gb18030", 1))
        self.assertEqual("".join(lines), text + REPLACEMENT_CHAR + "\n")

    def test_damaged_utf8_is_not_read_as_something_else(self):
        # Short enough for GB18030 or a single-byte encoding to accept every byte.
        text = "正文一，她推开门。\n正文二。\n"
        raw = text.encode("utf-8")
        for damaged, expected in (
            (raw + b"\xff\n", text + REPLACEMENT_CHAR + "\n"),
            (raw[:1] + raw[2:], REPLACEMENT_CHAR + text[1:]),
        ):
            for guess in ("Windows-1252", "windows-1251", "KOI8-R", None):
                with self.subTest(damaged=damaged, guess=guess):
                    self.write(damaged)
                    with patch("text_io._detect_encoding", return_value=guess):
                        self.assertEqual(
                            read_decoded(self.path),
                            (expected, "utf-8-sig", expected.count(REPLACEMENT_CHAR)),
                        )

    def test_real_single_byte_text_keeps_the_detected_encoding(self):
        cases = {
            "KOI8-R": "Съешь же ещё этих мягких булочек, да выпей чаю.\n" * 5,
            "Windows-1252": "Le café est très bon à côté de la forêt.\n" * 5,
        }
        for encoding, text in cases.items():
            with self.subTest(encoding):
                self.write(text.encode(encoding))
                with patch("text_io._detect_encoding", return_value=encoding):
                    lines, used, replaced = read_text(self.path)
                self.assertEqual((used, replaced), (encoding, 0))
                self.assertEqual("".join(lines), text)

    def test_chosen_encoding_overrides_detection(self):
        self.write("繁體中文\n".encode("big5"))

        with patch("text_io._detect_encoding") as detect:
            lines, encoding, _ = read_text(self.path, "big5")

        detect.assert_not_called()
        self.assertEqual((lines, encoding), (["繁體中文\n"], "big5"))

    def test_utf16_and_utf32_byte_order_marks_are_followed(self):
        text = "第一章 😀\r\n正文\n"
        for bom, codec, encoding in (
            (codecs.BOM_UTF16_LE, "utf-16-le", "utf-16"),
            (codecs.BOM_UTF16_BE, "utf-16-be", "utf-16"),
            (codecs.BOM_UTF32_LE, "utf-32-le", "utf-32"),
            (codecs.BOM_UTF32_BE, "utf-32-be", "utf-32"),
        ):
            with self.subTest(codec):
                self.write(bom + text.encode(codec))

                with patch("text_io._detect_encoding") as detect:
                    self.assertEqual(read_decoded(self.path), (text, encoding, 0))
                detect.assert_not_called()

    def test_chosen_byte_order_drops_a_byte_order_mark(self):
        for bom, codec in (
            (b"", "utf-16-le"),
            (codecs.BOM_UTF16_LE, "utf-16-le"),
            (codecs.BOM_UTF32_BE, "utf-32-be"),
            (b"", "utf-32-be"),
        ):
            with self.subTest(codec=codec, bom=bom):
                self.write(bom + "甲\n乙".encode(codec))

                self.assertEqual(read_decoded(self.path, codec)[0], "甲\n乙")

    def test_byte_order_mark_is_dropped_however_the_encoding_is_named(self):
        for codec in ("utf-8", "utf8", "utf-8-sig", "UTF-16LE", "utf_16_be", "gb18030"):
            with self.subTest(codec):
                self.write("\ufeff第一章\n".encode(codec))

                self.assertEqual(read_decoded(self.path, codec)[0], "第一章\n")

    def test_a_second_byte_order_mark_is_dropped_too(self):
        self.write(codecs.BOM_UTF8 * 2 + "第一章\n".encode("utf-8"))

        self.assertEqual(read_decoded(self.path), ("第一章\n", "utf-8-sig", 0))

    def test_read_lines_keeps_every_line_ending(self):
        self.write("一\r\n二\r三\n四".encode("gb18030"))

        self.assertEqual(
            read_lines(self.path, "gb18030"), (["一\r\n", "二\r", "三\n", "四"], "gb18030", 0)
        )

    def test_unknown_chosen_encoding_is_an_error(self):
        self.write(b"text\n")

        with self.assertRaises(ValueError):
            read_text(self.path, "not-a-codec")


class LinesAndPathsTests(unittest.TestCase):
    def test_split_lines_keeps_each_line_ending(self):
        self.assertEqual(split_lines("a\r\nb\nc\rd"), ["a\r\n", "b\n", "c\r", "d"])
        self.assertEqual(split_lines(""), [])

    def test_a_line_and_its_ending(self):
        for line, text, ending in (
            ("a \r\n", "a ", "\r\n"), ("a\n", "a", "\n"), ("a\r", "a", "\r"), ("a", "a", ""),
            ("\n", "", "\n"), ("", "", ""),
        ):
            with self.subTest(line):
                self.assertEqual((without_ending(line), line_ending(line)), (text, ending))

    def test_only_white_space_is_blank(self):
        for line in ("", "\r\n", " \t　\n", "\xa0\n"):
            self.assertTrue(is_blank(line), line)
        self.assertFalse(is_blank("　。\n"))

    def test_write_lines_writes_utf8_with_each_line_ending(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "出.txt")
            write_lines(path, ["一\r\n", "二\n", "三\r", "四"])
            with open(path, "rb") as f:
                self.assertEqual(f.read(), "一\r\n二\n三\r四".encode("utf-8"))

    def test_suffixed_path_keeps_the_extension_or_adds_txt(self):
        self.assertEqual(
            suffixed_path(os.path.join("dir", "书.txt"), "_fixed"),
            os.path.join("dir", "书_fixed.txt"),
        )
        self.assertEqual(suffixed_path("书.md", "_x"), "书_x.md")
        self.assertEqual(suffixed_path("书", "_x"), "书_x.txt")
        self.assertEqual(suffixed_path("v1.2/书", "_x"), "v1.2/书_x.txt")


if __name__ == "__main__":
    unittest.main()
