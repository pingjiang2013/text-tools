# -*- coding: utf-8 -*-
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path

import fix_text_linebreaks
import normalize_quotes as nq


def normalize(lines, style=nq.DEFAULT_STYLE):
    return nq.normalize_quotes(lines, style)


class StrayQuoteTests(unittest.TestCase):
    def test_quote_at_line_start_moves_back_when_the_line_before_is_open(self):
        lines = ['他说："你好\n', '"我们走吧。\n']

        self.assertEqual(
            nq.fix_stray_quotes(lines), (['他说："你好"\n', "我们走吧。\n"], [1])
        )

    def test_quote_stays_when_the_line_before_is_balanced(self):
        lines = ['他说："你好"\n', '"我们走吧。"\n']

        self.assertEqual(nq.fix_stray_quotes(lines), (lines, []))

    def test_indent_and_line_endings_are_kept(self):
        lines = ['"一\r\n', '  "二\r', "三"]

        self.assertEqual(nq.fix_stray_quotes(lines)[0], ['"一"\r\n', "  二\r", "三"])

    def test_input_list_is_not_changed(self):
        lines = ['"一\n', '"二\n']

        nq.fix_stray_quotes(lines)
        normalize(lines)

        self.assertEqual(lines, ['"一\n', '"二\n'])

    def test_moved_quote_is_then_curled(self):
        result = normalize(['他说："你好\n', '"我们走吧。\n'])

        self.assertEqual(result.lines, ["他说：“你好”\n", "我们走吧。\n"])
        self.assertEqual(result.moved, [1])


class StyleTests(unittest.TestCase):
    def test_straight_quotes_alternate(self):
        result = normalize(['"你好，"他说："走吧。"\n'])

        self.assertEqual(result.lines, ["“你好，”他说：“走吧。”\n"])
        self.assertEqual((result.changed, result.changed_lines, result.unresolved), (4, [0], []))

    def test_quote_after_a_sentence_end_still_opens(self):
        self.assertEqual(normalize(['他站起来。"走吧。"\n']).lines, ["他站起来。“走吧。”\n"])

    def test_corner_quotes_become_curly_with_their_nesting(self):
        self.assertEqual(normalize(["「他说『好』」\n"]).lines, ["“他说‘好’”\n"])

    def test_corner_style(self):
        result = normalize(['“他说‘好’”\n', '"好"\n'], "corner")

        self.assertEqual(result.lines, ["「他说『好』」\n", "「好」\n"])

    def test_fullwidth_straight_quotes(self):
        self.assertEqual(normalize(["＂好＂，＇对＇\n"]).lines, ["“好”，‘对’\n"])

    def test_single_quotes_become_the_inner_pair(self):
        self.assertEqual(normalize(["他说：'好'\n"]).lines, ["他说：‘好’\n"])

    def test_apostrophes_in_latin_words_stay(self):
        result = normalize(["don't 和 '90s 和 James' 书\n"])

        self.assertEqual(result.lines, ["don't 和 '90s 和 James' 书\n"])
        self.assertEqual(result.changed, 0)

    def test_curly_apostrophes_in_latin_words_stay(self):
        for style, quotes in (("curly", "“”‘’"), ("corner", "「」『』")):
            opening, closing, inner_opening, inner_closing = quotes
            for text in ("don’t 和 it’s", "l’été et l’école", "rock’n’roll", "Hawai‘i"):
                with self.subTest(text, style=style):
                    result = normalize([f"他说：“‘{text}’，对。”\n"], style)

                    self.assertEqual(result.lines, [
                        f"他说：{opening}{inner_opening}{text}{inner_closing}，对。{closing}\n"
                    ])
                    self.assertEqual(result.unresolved, [])

    def test_a_straight_quote_after_an_accented_letter_is_an_apostrophe(self):
        result = normalize(["café' 和 'été\n"])

        self.assertEqual((result.lines, result.unresolved), (["café' 和 'été\n"], []))

    def test_text_already_in_style_is_unchanged(self):
        result = normalize(["“你好，”他说。\n"])

        self.assertEqual((result.changed, result.changed_lines), (0, []))

    def test_line_endings_are_kept(self):
        self.assertEqual(normalize(['"好"\r\n', '"走"\r']).lines, ["“好”\r\n", "“走”\r"])


class BackwardsQuoteTests(unittest.TestCase):
    def test_backwards_quotes_are_turned_when_the_line_pairs_up(self):
        result = normalize(["”你好”\n", "“你好“\n"])

        self.assertEqual(result.lines, ["“你好”\n", "“你好”\n"])
        self.assertEqual(result.unresolved, [])

    def test_a_turned_quote_left_open_keeps_the_line_unchanged(self):
        result = normalize(["他说：”好\n", "走吧\n"])

        self.assertEqual(result.lines, ["他说：”好\n", "走吧\n"])
        self.assertEqual(result.unresolved, [0])


class LinesTests(unittest.TestCase):
    def test_quote_runs_on_across_a_hard_wrap(self):
        result = normalize(['他说："今天\n', '天气很好。"\n'])

        self.assertEqual(result.lines, ["他说：“今天\n", "天气很好。”\n"])

    def test_quote_closed_on_an_indented_line_runs_on(self):
        lines = ["　　她点点头：「好的。\n", "　　我去拿伞。」\n"]

        self.assertEqual(normalize(lines).lines, ["　　她点点头：“好的。\n", "　　我去拿伞。”\n"])
        straight = ['　　她点点头："好的。\n', '　　我去拿伞。"\n']
        self.assertEqual(normalize(straight).lines, ["　　她点点头：“好的。\n", "　　我去拿伞。”\n"])

    def test_speech_reopened_in_the_next_paragraph_is_accepted(self):
        result = normalize(['　　"第一段。\n', "\n", "　　“第二段。”\n"])

        self.assertEqual(result.lines, ["　　“第一段。\n", "\n", "　　“第二段。”\n"])
        self.assertEqual(result.unresolved, [])

    def test_speech_reopened_on_the_next_line_is_accepted(self):
        result = normalize(["「第一段。\n", "「第二段。」\n"])

        self.assertEqual(result.lines, ["“第一段。\n", "“第二段。”\n"])
        self.assertEqual(result.unresolved, [])

    def test_quote_left_open_at_a_new_paragraph_keeps_its_line(self):
        result = normalize(['　　"第一段。\n', '　　第二段。"好"\n'])

        self.assertEqual(result.lines, ['　　"第一段。\n', "　　第二段。“好”\n"])
        self.assertEqual(result.unresolved, [0])

    def test_line_starting_with_a_quote_opens_a_new_one(self):
        result = normalize(['他说："第一\n', "第二\n", '"第三"\n'])

        self.assertEqual(result.lines, ['他说："第一\n', "第二\n", "“第三”\n"])
        self.assertEqual(result.unresolved, [0])

    def test_quote_open_at_the_end_keeps_its_line(self):
        result = normalize(["一\n", '他说："好\n'])

        self.assertEqual(result.lines, ["一\n", '他说："好\n'])
        self.assertEqual(result.unresolved, [1])

    def test_quote_open_too_long_keeps_its_line(self):
        lines = ['他说："好\n'] + ["正文\n"] * (nq.MAX_OPEN_LINES + 1) + ['"结束"\n']

        result = normalize(lines)

        self.assertEqual(result.unresolved, [0])
        self.assertEqual(result.lines[-1], "“结束”\n")

    def test_an_unchanged_line_keeps_its_partner_line_unchanged(self):
        # The second line closes the first one's quote but leaves a turned quote open.
        lines = ['他说："今天\n', '天气好。"她说：”走\n']

        result = normalize(lines)

        self.assertEqual(result.lines, lines)
        self.assertEqual(result.unresolved, [0, 1])


class SegmentationTests(unittest.TestCase):
    CLEAN = [
        "　　他说：“今天的天气真是非常好，我\n",
        "们一起出去走走吧。”\n",
        "　　她点点头：“好的。\n",
        "　　我去拿伞。”\n",
        "　　他们出门了，街上的人很多很\n",
        "多。\n",
    ]

    def test_mixed_quotes_segment_like_clean_ones_after_normalizing(self):
        mixed = [line.replace("“", '"').replace("”", '"') for line in self.CLEAN]
        mixed[2] = mixed[2].replace('"', "「")
        mixed[3] = mixed[3].replace('"', "」")

        result = normalize(mixed)

        self.assertEqual(result.unresolved, [])
        self.assertEqual(
            fix_text_linebreaks.fix_linebreaks(result.lines),
            fix_text_linebreaks.fix_linebreaks(self.CLEAN),
        )


class ProcessFileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        self.input = os.path.join(self.directory, "书.txt")

    def process(self, *args, **kwargs):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return nq.process_file(*args, **kwargs)

    def test_writes_utf8_with_the_original_line_endings(self):
        with open(self.input, "wb") as f:
            f.write('他说："你好\r\n"走吧\r\n'.encode("utf-8"))

        result = self.process(self.input)

        self.assertEqual(result.output_path, Path(self.directory, "书_fixed.txt"))
        self.assertEqual(
            (result.lines, result.moved, result.changed, result.unresolved, result.replaced),
            (2, 1, 2, [], 0),
        )
        with open(result.output_path, "rb") as f:
            self.assertEqual(f.read(), "他说：“你好”\r\n走吧\r\n".encode("utf-8"))

    def test_corner_style_and_named_encoding(self):
        with open(self.input, "wb") as f:
            f.write('說："好"\n'.encode("big5"))

        result = self.process(self.input, encoding="big5", style="corner")

        with open(result.output_path, encoding="utf-8") as f:
            self.assertEqual(f.read(), "說：「好」\n")

    def test_gb18030_input_is_detected(self):
        body = "这是一段用来检测编码的中文内容。\n" * 40
        with open(self.input, "wb") as f:
            f.write((body + '朱镕基说："好"\n').encode("gb18030"))
        output = os.path.join(self.directory, "out.txt")

        self.process(self.input, output)

        with open(output, encoding="utf-8", newline="") as f:
            self.assertEqual(f.read(), body + "朱镕基说：“好”\n")

    def test_unresolved_lines_are_reported(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write('一\n他说："好\n')

        with contextlib.redirect_stdout(io.StringIO()) as out:
            result = nq.process_file(self.input)

        self.assertEqual(result.unresolved, [1])
        self.assertIn("保持原样的行（1 行）: 2", out.getvalue())

    def test_output_cannot_be_the_input(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write("x\n")

        with self.assertRaises(ValueError):
            self.process(self.input, self.input)

    def test_main_reports_a_missing_file(self):
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertEqual(nq.main([self.input]), 1)
        self.assertIn("找不到文件", err.getvalue())

    def test_main_rejects_two_outputs(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            nq.main([self.input, "a.txt", "-o", "b.txt"])

    def test_main_takes_a_style(self):
        with open(self.input, "w", encoding="utf-8") as f:
            f.write('"好"\n')
        output = os.path.join(self.directory, "out.txt")

        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(nq.main([self.input, "-o", output, "--style", "corner"]), 0)

        with open(output, encoding="utf-8") as f:
            self.assertEqual(f.read(), "「好」\n")

    def test_default_output_path_accepts_text_or_path(self):
        self.assertEqual(nq.default_output_path("dir/书.txt"), Path("dir/书_fixed.txt"))
        self.assertEqual(nq.default_output_path(Path("dir/书")), Path("dir/书_fixed.txt"))


if __name__ == "__main__":
    unittest.main()
