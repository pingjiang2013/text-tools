# -*- coding: utf-8 -*-
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import fix_quotes


class FixQuotesTests(unittest.TestCase):
    def test_quote_at_line_start_moves_back_when_the_line_before_is_open(self):
        lines = ['他说："你好\n', '"我们走吧。\n']

        self.assertEqual(
            fix_quotes.fix_quotes_at(lines), (['他说："你好"\n', "我们走吧。\n"], [1])
        )

    def test_quote_stays_when_the_line_before_is_balanced(self):
        lines = ['他说："你好"\n', '"我们走吧。"\n']

        self.assertEqual(fix_quotes.fix_quotes_at(lines), (lines, []))

    def test_indent_and_line_endings_are_kept(self):
        lines = ['"一\r\n', '  "二\r', "三"]

        self.assertEqual(fix_quotes.fix_quotes_at(lines)[0], ['"一"\r\n', "  二\r", "三"])

    def test_input_list_is_not_changed(self):
        lines = ['"一\n', '"二\n']

        fix_quotes.fix_quotes_at(lines)

        self.assertEqual(lines, ['"一\n', '"二\n'])

    def test_default_output_path_accepts_text_or_path(self):
        self.assertEqual(
            fix_quotes.default_output_path("dir/书.txt"), Path("dir/书_fixed.txt")
        )
        self.assertEqual(fix_quotes.default_output_path(Path("dir/书")), Path("dir/书_fixed.txt"))


class ProcessFileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        self.input = os.path.join(self.directory, "书.txt")

    def process(self, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return fix_quotes.process_file(*args, **kwargs)

    def test_writes_utf8_with_the_original_line_endings(self):
        with open(self.input, "wb") as f:
            f.write('他说："你好\r\n"走吧\r\n'.encode("utf-8"))

        result = self.process(self.input)

        self.assertEqual(result.output_path, Path(self.directory, "书_fixed.txt"))
        self.assertEqual((result.lines, result.fixed, result.replaced), (2, 1, 0))
        with open(result.output_path, "rb") as f:
            self.assertEqual(f.read(), '他说："你好"\r\n走吧\r\n'.encode("utf-8"))

    def test_gb18030_input_is_detected(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        with open(self.input, "wb") as f:
            f.write((body + '朱镕基说："好\n"\n').encode("gb18030"))
        output = os.path.join(self.directory, "out.txt")

        result = self.process(self.input, output)

        with open(output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), body + '朱镕基说："好"\n\n')
        self.assertEqual(result.fixed, 1)

    def test_named_encoding_is_used(self):
        with open(self.input, "wb") as f:
            f.write('說："好\n"\n'.encode("big5"))

        result = self.process(self.input, encoding="big5")

        with open(result.output_path, encoding="utf-8") as f:
            self.assertEqual(f.read(), '說："好"\n\n')

    def test_output_cannot_be_the_input(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write("x\n")

        with self.assertRaises(ValueError):
            self.process(self.input, self.input)

    def test_main_reports_a_missing_file(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(fix_quotes.main([self.input]), 1)
        self.assertIn("找不到文件", err.getvalue())

    def test_main_rejects_two_outputs(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            fix_quotes.main([self.input, "a.txt", "-o", "b.txt"])


if __name__ == "__main__":
    unittest.main()
