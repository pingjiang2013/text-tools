# -*- coding: utf-8 -*-
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import patch

from fix_text_linebreaks import (
    changed_groups,
    default_output_path,
    display_width,
    fix_line_groups,
    fix_linebreaks,
    main,
    parse_args,
    process_file,
    reflow_body_block,
)
from text_title_helpers import PARAGRAPH_INDENT as INDENT


class FixTextLinebreaksTests(unittest.TestCase):
    def test_parse_args_accepts_input_and_output(self):
        args = parse_args(["source.txt", "-o", "result.txt"])

        self.assertEqual(args.input_txt, "source.txt")
        self.assertEqual(args.output, "result.txt")

    def test_main_without_input_uses_shared_interactive_picker(self):
        with (
            patch("util_common.pick_txt_file", return_value="selected.txt") as picker,
            patch("util_common.os.path.isfile", return_value=True),
            patch("fix_text_linebreaks.process_file") as process_file,
        ):
            exit_code = main([])

        self.assertEqual(exit_code, 0)
        picker.assert_called_once_with()
        process_file.assert_called_once_with(
            "selected.txt", None, encoding=None, simple=False
        )

    def test_chapter_title_stays_on_its_own_line(self):
        result = fix_linebreaks([
            "前一段。\n",
            "第一章 初见\n",
            "她推开\n",
            "门。\n",
        ])

        self.assertEqual(
            result, [INDENT + "前一段。", "第一章　初见", INDENT + "她推开门。"]
        )

    def test_chapter_number_out_of_sequence_stays_in_its_paragraph(self):
        result = fix_linebreaks([
            "第一章 风起\n",
            "　　她推开门，屋里没有人。\n",
            "　　桌上摊着那本书，翻到\n",
            "第九章\n",
            "那一页，字迹已经模糊。\n",
            "　　她坐了下来。\n",
            "第二章 云涌\n",
            "　　正文。\n",
        ])

        self.assertEqual(
            result,
            [
                "第一章　风起",
                INDENT + "她推开门，屋里没有人。",
                INDENT + "桌上摊着那本书，翻到第九章那一页，字迹已经模糊。",
                INDENT + "她坐了下来。",
                "第二章　云涌",
                INDENT + "正文。",
            ],
        )

    def test_chapters_left_in_body_are_noted_on_the_command_line(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "书.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("第一章 风起\n　　正文。\n　　第九章\n　　正文。\n第二章 云涌\n　　正文。\n")
            err = io.StringIO()
            with redirect_stdout(io.StringIO()), redirect_stderr(err):
                process_file(path)

        self.assertEqual(err.getvalue(), "注意: 第 3 行章节号不按顺序，留在正文：第九章\n")

    def test_chapters_in_sequence_stay_titles(self):
        result = fix_linebreaks([
            "第一章 风起\n", "　　正文一。\n", "第二章 云涌\n", "　　正文二。\n",
            "第三章 雨落\n", "　　正文三。\n",
        ])

        self.assertEqual(
            result,
            ["第一章　风起", INDENT + "正文一。", "第二章　云涌", INDENT + "正文二。",
             "第三章　雨落", INDENT + "正文三。"],
        )

    def test_inline_title_and_body_are_split(self):
        result = fix_linebreaks([
            "第一章 初见 她推开门，\n",
            "走了出去。\n",
        ])

        self.assertEqual(result, ["第一章　初见", INDENT + "她推开门，走了出去。"])

    def test_pattern_blacklist_keeps_false_title_as_body(self):
        result = fix_linebreaks([
            "第一回合 开始\n",
            "吧。\n",
        ])

        self.assertEqual(result, [INDENT + "第一回合 开始吧。"])

    def test_special_and_existing_title_types_stay_separate(self):
        result = fix_linebreaks([
            "序章\n",
            "正文第一行\n",
            "正文第二行。\n",
            "# 附录\n",
            "作者：张三\n",
            "***\n",
        ])

        self.assertEqual(
            result,
            ["序章", INDENT + "正文第一行正文第二行。", "# 附录", "作者：张三", "***"],
        )

    def test_blank_lines_and_short_standalone_titles_are_preserved(self):
        result = fix_linebreaks([
            "\n",
            "书名\n",
            "\n",
            "这一段正文的第一行包含足够多的文字以避免被识别为短标题\n",
            "第二行。\n",
        ])

        self.assertEqual(
            result,
            ["", "书名", "", INDENT + "这一段正文的第一行包含足够多的文字以避免被识别为短标题第二行。"],
        )

    def test_width_mode_joins_hard_wraps_but_keeps_short_lines_as_paragraphs(self):
        result = reflow_body_block([
            "abcdefghi",
            "jklmnopq!",
            "x",
            "yz!",
        ])

        self.assertEqual(
            result,
            [INDENT + "abcdefghijklmnopq!", INDENT + "x", INDENT + "yz!"],
        )

    def test_first_lines_narrowed_by_a_stripped_indent_still_join(self):
        # Full lines outnumber first lines, so the most common width is the
        # wider one, whichever paragraph is longest.
        first = "春夏秋冬风花雪月山水云天日星春夏秋"
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        result = reflow_body_block([
            first,
            full,
            full,
            "第一段结束。",
            first,
            full,
            full,
            full,
            "第二段结束。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + first + full * 2 + "第一段结束。",
                INDENT + first + full * 3 + "第二段结束。",
            ],
        )

    def test_clearly_short_line_without_punctuation_still_ends_a_paragraph(self):
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        result = reflow_body_block([full, full, "短行", full, "结束。"])

        self.assertEqual(
            result, [INDENT + full * 2 + "短行", INDENT + full + "结束。"]
        )

    def test_tilde_ending_line_is_reflowed_with_paragraph_indent(self):
        for marker in ("~", "～"):
            with self.subTest(marker=marker):
                result = fix_linebreaks([
                    "　　明明水龙头上还挂着水滴，正一滴滴掉落在地板上，芳子夫人对液体的渴望\n",
                    "是如此强烈啊" + marker + "\n",
                ])

                self.assertEqual(
                    result,
                    [
                        INDENT
                        + "明明水龙头上还挂着水滴，正一滴滴掉落在地板上，芳子夫人对液体的渴望是如此强烈啊"
                        + marker
                    ],
                )

    def test_indented_body_lines_start_new_paragraphs(self):
        result = reflow_body_block([
            "　　第一段开头",
            "续行",
            "　　第二段开头",
            "续行。",
        ])

        self.assertEqual(
            result,
            [INDENT + "第一段开头续行", INDENT + "第二段开头续行。"],
        )

    def test_stray_indents_do_not_override_unindented_paragraphs(self):
        # Hard-wrapped text whose indents were stripped, except on two quotes.
        first = "春夏秋冬风花雪月山水云天日星春夏秋"
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        lead_in = "春夏秋冬风花雪月山水云天日星春夏秋冬："
        result = reflow_body_block([
            first,
            full,
            "第一段结束。",
            first,
            lead_in,
            "　　“他说的第一句话……",
            "说完了。”",
            first,
            full,
            "第三段结束。",
            first,
            full,
            "第四段结束。",
            first,
            lead_in,
            "　　“他说的第二句话……",
            "说完了。”",
        ])

        self.assertEqual(
            result,
            [
                INDENT + first + full + "第一段结束。",
                INDENT + first + lead_in + "“他说的第一句话……说完了。”",
                INDENT + first + full + "第三段结束。",
                INDENT + first + full + "第四段结束。",
                INDENT + first + lead_in + "“他说的第二句话……说完了。”",
            ],
        )

    def test_unindented_paragraphs_outvote_indents_not_after_a_lead_in(self):
        first = "春夏秋冬风花雪月山水云天日星春夏秋"
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        result = reflow_body_block([
            first,
            full,
            "第一段结束。",
            first,
            full,
            "第二段结束。",
            "　　" + first,
            full,
            "第三段结束。",
            first,
            full,
            "第四段结束。",
            "　　" + first,
            full,
            "第五段结束。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + first + full + f"第{number}段结束。"
                for number in "一二三四五"
            ],
        )

    def test_indents_after_lead_ins_are_not_paragraph_evidence(self):
        # Counted as paragraph starts, these indents would select indent mode,
        # which cuts each colon from its speech and merges what follows into it.
        result = reflow_body_block([
            "他开口说：",
            "　　“第一句话。”",
            "她听完了。",
            "接着又说：",
            "　　“第二句话。”",
        ])

        self.assertEqual(
            result,
            [
                INDENT + "他开口说：“第一句话。”",
                INDENT + "她听完了。",
                INDENT + "接着又说：“第二句话。”",
            ],
        )

    def test_indented_paragraphs_survive_a_stray_unindented_one(self):
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        result = reflow_body_block([
            "　　" + full,
            full,
            "第一段结束。",
            "没有缩进的一段。",
            "　　第三段开头",
            full,
            "第三段结束。",
            "　　第四段。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + full + full + "第一段结束。没有缩进的一段。",
                INDENT + "第三段开头" + full + "第三段结束。",
                INDENT + "第四段。",
            ],
        )

    def test_indents_on_every_wrapped_line_do_not_split_paragraphs(self):
        first = "    春夏秋冬风花雪月山水云天日星春夏秋"
        full = "    春夏秋冬风花雪月山水云天日星春夏秋冬风"
        result = reflow_body_block([
            first,
            full,
            full,
            "    第一段结束。",
            first,
            full,
            "    第二段结束。",
            first,
            full,
            "    第三段结束。",
        ])

        body = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        start = "春夏秋冬风花雪月山水云天日星春夏秋"
        self.assertEqual(
            result,
            [
                INDENT + start + body * 2 + "第一段结束。",
                INDENT + start + body + "第二段结束。",
                INDENT + start + body + "第三段结束。",
            ],
        )

    def test_indented_lines_that_each_finish_a_sentence_stay_separate(self):
        # Every line is indented and equally wide, as above, but none is left
        # unfinished, so this is one paragraph per line. Speech running over
        # several paragraphs shows it: width mode would hold the open quote.
        line = "　　“春夏秋冬风花雪月山水云天日星春夏秋冬。"
        self.assertEqual(
            reflow_body_block([line] * 6),
            [INDENT + line.strip("　")] * 6,
        )

    def test_a_few_unfinished_lines_do_not_cancel_indented_paragraphs(self):
        # Every paragraph is indented and its wrapped lines aren't, even though
        # some paragraphs happen to end on a full line with no punctuation.
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        result = reflow_body_block([
            "　　" + full,
            full,
            full,
            "　　" + full,
            full,
            full,
            "　　" + full,
            full,
            full,
            "　　" + full,
            full,
            full,
        ])

        self.assertEqual(result, [INDENT + full * 3] * 4)

    def test_chinese_punctuation_measures_as_full_width(self):
        for char in "…“”‘’—":
            with self.subTest(char=char):
                self.assertEqual(display_width(char), 2)
        self.assertEqual(display_width("a「"), 3)

    def test_full_line_with_many_ellipses_is_not_a_paragraph_end(self):
        full = "春夏秋冬风花雪月山水云天日星春夏秋冬风"
        ellipses = "春夏秋冬风花雪月山水" + "…" * 8
        self.assertEqual(len(ellipses), len(full) - 1)
        result = reflow_body_block([full, full, ellipses + "风", "结束。"])

        self.assertEqual(result, [INDENT + full * 2 + ellipses + "风结束。"])

    def test_standalone_closing_punctuation_joins_previous_paragraph(self):
        for marker in ("」", "』", "】", "）", "》", "”", "’", '"', "'"):
            with self.subTest(marker=marker):
                result = reflow_body_block([
                    "　　前文",
                    INDENT + marker,
                ])

                self.assertEqual(result, [INDENT + "前文" + marker])

    def test_unclosed_dialogue_quote_keeps_wrapped_lines_together(self):
        result = fix_linebreaks([
            "　　川野芳子缓缓向我走来，途中路过摆着他们一家合照的书桌，随即在我的面\n",
            "前停了下来，有些不自信道:「指导员先生…我已经按您说的准备了…但…我这\n",
            "种老太婆，真的能体验…与指导员的性爱吗？」\n",
        ])

        self.assertEqual(
            result,
            [
                INDENT
                + "川野芳子缓缓向我走来，途中路过摆着他们一家合照的书桌，随即在我的面前停了下来，有些不自信道:「指导员先生…我已经按您说的准备了…但…我这种老太婆，真的能体验…与指导员的性爱吗？」"
            ],
        )

    def test_closing_quote_on_indented_line_stays_with_dialogue(self):
        result = fix_linebreaks([
            "　　还在思考要不要离开时，没注意到老板娘已经走了出来。「唉？荒吉小弟？\n",
            "」\n",
        ])

        self.assertEqual(
            result,
            [
                INDENT
                + "还在思考要不要离开时，没注意到老板娘已经走了出来。「唉？荒吉小弟？」"
            ],
        )

    def test_unclosed_quote_does_not_merge_following_indented_paragraphs(self):
        result = reflow_body_block([
            "　　他说：“第一段话没有收尾",
            "　　“第二段话结束了。”",
            "　　旁白。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + "他说：“第一段话没有收尾",
                INDENT + "“第二段话结束了。”",
                INDENT + "旁白。",
            ],
        )

    def test_indented_line_that_closes_a_quote_stays_with_it(self):
        result = reflow_body_block(["　　他说：“前半句", "　　后半句。”", "　　旁白。"])

        self.assertEqual(result, [INDENT + "他说：“前半句后半句。”", INDENT + "旁白。"])

    def test_indented_line_that_closes_a_straight_quote_stays_with_it(self):
        result = reflow_body_block([
            '　　" 哈哈哈，你可不能再说了，咱们的饭还吃不吃',
            '　　了，哈哈哈" 老李笑翻在凳子上。',
            "　　旁白。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + '" 哈哈哈，你可不能再说了，咱们的饭还吃不吃了，哈哈哈" 老李笑翻在凳子上。',
                INDENT + "旁白。",
            ],
        )

    def test_short_line_inside_a_straight_quote_continues_by_width(self):
        full = "一边，捂着嘴直笑，眼睛弯成了月牙，头发简单的砸在后边，随着轻"
        result = reflow_body_block([
            '   " 哈哈哈，你可不能再说了，咱们的饭还吃不吃',
            '了，哈哈哈" 老李笑翻在凳子上，嘴边还沾着饭粒，笑声爽朗连续',
            full,
            "住颤抖着。",
            "下一段。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + '" 哈哈哈，你可不能再说了，咱们的饭还吃不吃了，哈哈哈" '
                "老李笑翻在凳子上，嘴边还沾着饭粒，笑声爽朗连续" + full + "住颤抖着。",
                INDENT + "下一段。",
            ],
        )

    def test_straight_quote_left_open_does_not_hold_past_a_finished_sentence(self):
        full = "一边，捂着嘴直笑，眼睛弯成了月牙，头发简单的砸在后边，随着轻"
        result = reflow_body_block([
            full,
            '他量了一下，有 5" 长。',
            "下一段。",
        ])

        self.assertEqual(
            result,
            [INDENT + full + '他量了一下，有 5" 长。', INDENT + "下一段。"],
        )

    def test_closed_straight_quotes_do_not_hold_the_next_paragraph(self):
        result = reflow_body_block([
            '　　他说："第一句。"',
            '　　"第二句。"',
            "　　旁白。",
        ])

        self.assertEqual(
            result,
            [INDENT + '他说："第一句。"', INDENT + '"第二句。"', INDENT + "旁白。"],
        )

    def test_unclosed_straight_quote_does_not_merge_a_line_that_opens_first(self):
        result = reflow_body_block([
            '　　他说："第一段话没有收尾',
            '　　“第二段话"结束了。',
            "　　旁白。",
        ])

        self.assertEqual(
            result,
            [
                INDENT + '他说："第一段话没有收尾',
                INDENT + '“第二段话"结束了。',
                INDENT + "旁白。",
            ],
        )

    def test_unclosed_quote_stops_holding_unindented_text_together(self):
        lines = ["开头“没有收尾。"] + ["后面的正文一句。"] * 45

        result = reflow_body_block(lines)

        self.assertEqual(result[0], INDENT + "开头“没有收尾。" + "后面的正文一句。" * 39)
        self.assertEqual(result[1:], [INDENT + "后面的正文一句。"] * 6)

    def test_indented_short_first_line_of_wrapped_paragraph_is_not_a_title(self):
        result = fix_linebreaks([
            "第一章 开始\n",
            "\n",
            "　　这是第一段的第一行，它被硬换\n",
            "行切开了。\n",
            "　　第二段。\n",
        ])

        self.assertEqual(
            result,
            [
                "第一章　开始",
                "",
                INDENT + "这是第一段的第一行，它被硬换行切开了。",
                INDENT + "第二段。",
            ],
        )

    def test_full_width_short_first_line_without_indent_is_not_a_title(self):
        wrapped = ["春夏秋冬风花雪月山水云天日星\n"] * 4
        result = fix_linebreaks(["\n", *wrapped, "完。\n"])

        self.assertEqual(result, ["", INDENT + "春夏秋冬风花雪月山水云天日星" * 4 + "完。"])

    def test_unfinished_last_line_of_wrapped_paragraph_is_not_a_title(self):
        result = fix_linebreaks(["　　这一段写到这里，\n", "还没有结束\n", "\n"])

        self.assertEqual(result, [INDENT + "这一段写到这里，还没有结束", ""])

    def test_short_titles_still_stay_separate(self):
        cases = {
            "isolated": (["\n", "书名\n", "\n"], ["", "书名", ""]),
            "directly above body": (
                ["\n", "书名\n", "正文第一行。\n"],
                ["", "书名", INDENT + "正文第一行。"],
            ),
            "centred above body": (
                ["\n", "　　　　书名\n", "正文第一行。\n"],
                ["", "　　　　书名", INDENT + "正文第一行。"],
            ),
            "two stacked titles": (
                ["书名\n", "副标题\n", "\n"],
                ["书名", "副标题", ""],
            ),
            "after a finished sentence": (
                ["上一段结束。\n", "下一部分\n", "\n"],
                [INDENT + "上一段结束。", "下一部分", ""],
            ),
            "indented above a chapter": (
                ["\n", "　　书名\n", "第一章 开始\n"],
                ["", "　　书名", "第一章　开始"],
            ),
        }
        for name, (lines, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(fix_linebreaks(lines), expected)

    def test_chapter_name_on_next_line_joins_its_number(self):
        cases = {
            "next line": (
                ["第一章\n", "初见\n", "　　她推开门。\n"],
                ["第一章　初见", "　　她推开门。"],
            ),
            "across one blank line": (
                ["第一章\n", "\n", "初见\n", "\n", "　　她推开门。\n"],
                ["第一章　初见", "", "　　她推开门。"],
            ),
            "special title": (
                ["楔子\n", "风起\n", "　　正文。\n"],
                ["楔子　风起", "　　正文。"],
            ),
            "parenthesised number": (
                ["（一）\n", "开端\n", "　　正文。\n"],
                ["（一）　开端", "　　正文。"],
            ),
            "keeps the number line's indent": (
                ["　第五章\n", "　夜色\n"],
                ["　第五章　夜色"],
            ),
        }
        for name, (lines, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(fix_linebreaks(lines), expected)

    def test_chapter_number_does_not_take_a_non_name_line(self):
        cases = {
            "bare page number": ["1\n", "今天\n"],
            "sentence": ["第一章\n", "她推开门。\n"],
            "comma": ["第一章\n", "她说，好\n"],
            "another chapter": ["第一章\n", "第二章\n"],
            "two blank lines": ["第一章\n", "\n", "\n", "初见\n"],
            "already named": ["第一章 初见\n", "别处\n"],
        }
        for name, lines in cases.items():
            with self.subTest(name):
                output = fix_linebreaks(lines)
                self.assertNotIn("　" + lines[-1].strip(), output[0])

    def test_wrapped_paragraph_start_is_not_a_chapter_name(self):
        wide = "她推开门走进房间看见桌上放着一封信件"  # Short enough for a name.
        lines = ["第一章\n"] + [wide + "\n"] * 3 + ["结束。\n"]

        self.assertEqual(fix_linebreaks(lines)[0], "第一章")

    def test_standalone_heading_keeps_a_long_or_punctuated_name(self):
        cases = {
            "ten characters": (
                ["第04章 大大大大大大大大大大\n", "\n", "　　正文。\n"],
                ["第04章　大大大大大大大大大大", "", "　　正文。"],
            ),
            "question": (
                ["第06章 大大，大大大大，大大大？\n", "\n", "　　正文。\n"],
                ["第06章　大大，大大大大，大大大？", "", "　　正文。"],
            ),
            "indented next line": (
                ["第07章 大大大大大大大大大大大大大大\n", "　　正文。\n"],
                ["第07章　大大大大大大大大大大大大大大", "　　正文。"],
            ),
            "at the end of the file": (
                ["第07章 大大大大大大大大大大大大大大\n"],
                ["第07章　大大大大大大大大大大大大大大"],
            ),
        }
        for name, (lines, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(fix_linebreaks(lines), expected)

    def test_heading_with_its_first_sentence_still_splits(self):
        cases = {
            "full stop": (
                ["第一章 她推开门。\n", "\n"],
                ["第一章", INDENT + "她推开门。", ""],
            ),
            "continued on the next line": (
                ["第一章 她推开门走进了房间里面看见\n", "桌上的信。\n"],
                ["第一章", INDENT + "她推开门走进了房间里面看见桌上的信。"],
            ),
            "quoted speech": (
                ["第一章 他说：“走吧”\n", "\n"],
                ["第一章", INDENT + "他说：“走吧”", ""],
            ),
            "over the length limit": (
                ["第一章 " + "大" * 31 + "\n", "\n"],
                ["第一章", INDENT + "大" * 31, ""],
            ),
        }
        for name, (lines, expected) in cases.items():
            with self.subTest(name):
                self.assertEqual(fix_linebreaks(lines), expected)


class ProcessFileTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = os.path.join(directory.name, "书.txt")

    def write(self, raw):
        with open(self.path, "wb") as f:
            f.write(raw)

    def test_process_file_reports_result_and_keeps_input(self):
        original = "　　第一段。\n".encode("gb18030")
        self.write(original)

        with patch("text_io._detect_encoding", None):
            result = process_file(self.path)

        self.assertEqual(result.output_path, default_output_path(self.path))
        self.assertEqual(result.encoding, "gb18030")
        self.assertEqual((result.input_lines, result.output_lines), (1, 1))
        with open(self.path, "rb") as f:
            self.assertEqual(f.read(), original)
        with open(result.output_path, encoding="utf-8") as f:
            self.assertEqual(f.read(), INDENT + "第一段。\n")

    def test_simple_joins_only_lines_without_final_punctuation(self):
        result = fix_linebreaks([
            "　　夜深了。\n",
            "　　她轻轻推开\n",
            "　　门，\n",
            "屋里没有人 \n",
            "。\n",
            "“你好\n",
            "吗？\n",
            "好～\n",
            "最后一行\n",
        ], simple=True)

        self.assertEqual(
            result,
            [
                "　　夜深了。",
                "　　她轻轻推开门，屋里没有人。",
                "“你好吗？",
                "好～",
                "最后一行",
            ]
        )

    def test_simple_joins_after_commas_semicolons_and_colons(self):
        for mark in "，、；：,;:":
            with self.subTest(mark):
                self.assertEqual(
                    fix_linebreaks(
                        ["夜深了。\n", f"她说{mark}\n", "　　“走吧。”\n", "他走了。\n"],
                        simple=True,
                    ),
                    ["夜深了。", f"她说{mark}“走吧。”", "他走了。"],
                )

    def test_colon_takes_the_double_quoted_line_after_it_in_every_mode(self):
        indented = [
            "　　夜深了。\n",
            "　　她说：\n",
            "　　“走吧。”\n",
            "　　他走了。\n",
        ]
        widths = ["夜深了。\n", "她说：\n", "“走吧。”\n", "他走了。\n"]
        for name, lines, simple in (
            ("indents", indented, False),
            ("widths", widths, False),
            ("simple", indented, True),
        ):
            with self.subTest(name):
                indent = "　　" if lines is indented or not simple else ""
                self.assertEqual(
                    fix_linebreaks(lines, simple=simple),
                    [indent + "夜深了。", indent + "她说：“走吧。”", indent + "他走了。"],
                )

    def test_colon_takes_straight_and_fullwidth_double_quotes(self):
        for colon in "：:":
            for quote in '"＂':
                with self.subTest(colon=colon, quote=quote):
                    self.assertEqual(
                        fix_linebreaks([
                            "　　夜深了。\n",
                            f"　　她说{colon}\n",
                            f"　　{quote}走吧。{quote}\n",
                            "　　他走了。\n",
                        ]),
                        [INDENT + "夜深了。", INDENT + f"她说{colon}{quote}走吧。{quote}", INDENT + "他走了。"],
                    )

    def test_colon_keeps_other_lines_and_blank_lines_apart(self):
        for after in ("　　「走吧。」\n", "　　‘走吧。’\n", "　　走吧。\n"):
            with self.subTest(after):
                result = fix_linebreaks(
                    ["　　夜深了。\n", "　　她说如下：\n", after, "　　他走了。\n"]
                )
                self.assertEqual(result[1], INDENT + "她说如下：")
        self.assertEqual(
            fix_linebreaks(["　　她说：\n", "\n", "　　“走吧。”\n"]),
            [INDENT + "她说：", "", INDENT + "“走吧。”"],
        )

    def test_simple_keeps_blank_lines_and_titles_apart(self):
        result = fix_linebreaks([
            "前面没有标点\n",
            "\n",
            "第一章\n",
            "初见\n",
            "\n",
            "　　她推开\n",
            "门\n",
            "第二章 再会\n",
            "他来了。\n",
        ], simple=True)

        self.assertEqual(
            result,
            ["前面没有标点", "", "第一章　初见", "", "　　她推开门", "第二章　再会", "他来了。"],
        )

    def test_simple_keeps_a_line_of_other_white_space_blank(self):
        for blank in ("\xa0", "\u2003", "\x0b", "\x85"):
            with self.subTest(blank):
                self.assertEqual(
                    fix_linebreaks(
                        ["　　夜深了。\n", blank + "\n", "　　她推开门，\n", "走了。\n"], simple=True
                    ),
                    ["　　夜深了。", "", "　　她推开门，走了。"],
                )

    def test_line_groups_cover_every_line_and_name_what_changed(self):
        lines = [
            "第一章", "初见", "　　夜深了。", "　　她推开门，", "\xa0", "走了。", "", "　　完。  ",
        ]
        for simple in (False, True):
            with self.subTest(simple=simple):
                groups = fix_line_groups(lines, simple)
                covered = [n for g in groups for n in range(g.first, g.last + 1)]
                self.assertEqual(covered, list(range(len(lines))))
        self.assertEqual(
            changed_groups(lines, groups),
            [(0, 1, ["第一章　初见"]), (3, 5, ["　　她推开门，走了。"])],
        )

    def test_simple_command_line_uses_its_own_suffix(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "book.txt")
            with open(path, "w", encoding="utf-8") as f:
                f.write("夜深了。\n她轻轻推开\n门，\n走了。\n")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(main([path, "--simple"]), 0)
            with open(os.path.join(directory, "book_joined.txt"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "夜深了。\n她轻轻推开门，走了。\n")

    def test_process_file_refuses_the_input_as_output(self):
        self.write("第一段。\n".encode("utf-8"))
        alias = self.path + ".link"
        try:
            os.symlink(self.path, alias)
        except OSError:  # Windows needs a privilege or developer mode for this.
            os.link(self.path, alias)

        for output in (self.path, alias):
            with self.subTest(output=output):
                with self.assertRaises(ValueError):
                    process_file(self.path, output)


    # A chapter broken anywhere, as 30da.txt was: every line indented, even the
    # ones that go on a sentence, a word alone on a line ("见", "一"), and no
    # wrap width.
    BROKEN_ANYWHERE = [
        "第三十章\n",
        "　　天还没亮，她就醒了。\n",
        "　　她轻轻坐起来，看了看窗外，又躺了回去。\n",
        "　　风吹着窗帘，一下一下地拍着窗框。\n",
        "　　见\n",
        "　　他也起来了，她赶紧闭上眼睛。\n",
        "\n",
        "　　他无奈地摇摇头，帮她把被子往上拉了拉，在她额头上轻轻亲了一下，她嗯了一声，翻了个身\n",
        "　　又睡着了。门外传来脚步声，她静静地听着院子里\n",
        "　　的动静，直到一切都安静下来。\n",
        "　　她跑进卫生间，找出藏好的盒子，打开\n",
        "一\n",
        "　　看，那个小东西还在不紧不慢地闪着绿光。\n",
        "　　她走到镜子前，看了又看，深吸一口气\n",
        "　　，好像下了很大的决心。\n",
    ]
    BROKEN_ANYWHERE_FIXED = [
        "第三十章",
        INDENT + "天还没亮，她就醒了。",
        INDENT + "她轻轻坐起来，看了看窗外，又躺了回去。",
        INDENT + "风吹着窗帘，一下一下地拍着窗框。",
        INDENT + "见他也起来了，她赶紧闭上眼睛。",
        "",
        INDENT
        + "他无奈地摇摇头，帮她把被子往上拉了拉，在她额头上轻轻亲了一下，她嗯了一声，翻了个身"
        + "又睡着了。门外传来脚步声，她静静地听着院子里的动静，直到一切都安静下来。",
        INDENT + "她跑进卫生间，找出藏好的盒子，打开一看，那个小东西还在不紧不慢地闪着绿光。",
        INDENT + "她走到镜子前，看了又看，深吸一口气，好像下了很大的决心。",
    ]

    def test_text_broken_anywhere_joins_by_punctuation(self):
        result = fix_linebreaks(self.BROKEN_ANYWHERE)

        self.assertEqual(result, self.BROKEN_ANYWHERE_FIXED)

    def test_simple_mode_rejoins_text_broken_anywhere_too(self):
        result = fix_linebreaks(self.BROKEN_ANYWHERE, simple=True)

        self.assertIn(
            "　　她跑进卫生间，找出藏好的盒子，打开一看，那个小东西还在不紧不慢地闪着绿光。",
            result,
        )
        self.assertIn("　　见他也起来了，她赶紧闭上眼睛。", result)

    def test_a_word_alone_without_an_indent_gets_the_paragraph_indent(self):
        lines = [line for line in self.BROKEN_ANYWHERE if line != "　　见\n"]
        lines.insert(4, "她\n")
        lines[5] = "　　看见他也起来了，赶紧闭上眼睛。\n"

        result = fix_linebreaks(lines)

        self.assertIn(INDENT + "她看见他也起来了，赶紧闭上眼睛。", result)

    def test_few_unfinished_lines_keep_indented_paragraphs_apart(self):
        # One paragraph per line, indented, and two that end without
        # punctuation (a line of verse, a sign-off): far too few to say the
        # text was broken anywhere, so indents still mark the paragraphs.
        lines = [f"　　第{n}段写完了，她放下笔。\n" for n in range(1, 16)]
        lines[3] = "　　床前明月光\n"
        lines[9] = "　　未完待续\n"

        result = fix_linebreaks(lines)

        self.assertEqual(result, [INDENT + line.strip() for line in lines])

if __name__ == "__main__":
    unittest.main()
