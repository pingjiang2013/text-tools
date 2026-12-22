# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.9"
# dependencies = ["chardet>=5,<6"]
# ///
"""
Repair hard line breaks while preserving document structure.

Chapter titles, metadata lines, and decorative separators remain on their own
lines; title_classifier, shared with the 标题前后空行 tool, decides which they
are.  A chapter number standing alone ("第一章", "楔子") takes the short name
on the next line, so "第一章" and "初见" become "第一章　初见".  A heading line
standing alone keeps its whole title, even a long or questioning one.  A
chapter number that breaks the sequence, such as "第九章" between 第三章 and
第四章, is a mention in the body and is reflowed with it.  Consecutive body
lines are reflowed into paragraphs using indentation,
line width, and sentence-ending punctuation. Text that isn't hard-wrapped
but was broken anywhere, with indents even on lines that go on a sentence,
is joined by punctuation alone, as --simple does, with the unified indent.
In every mode a line ending in a colon and the line after it, when that one
opens with a double quote, become one line: 他说： / “走吧。” → 他说：“走吧。”.

With --simple the titles are found the same way, but a body line is joined to
the next one just when it ends with no punctuation mark, or with a comma,
semicolon or colon. Blank lines and each paragraph's own indent stay as they
were.

Usage:
    python fix_text_linebreaks.py input.txt
    python fix_text_linebreaks.py input.txt -o output.txt
    python fix_text_linebreaks.py input.txt --encoding big5
    python fix_text_linebreaks.py input.txt --simple
    python fix_text_linebreaks.py

Default output path is <input>_fixed<ext>, or <input>_joined<ext> with
--simple. The input file is never modified.
Omitting input.txt starts the shared interactive file picker.
Run with ``uv run fix_text_linebreaks.py`` to get chardet, which is needed to
recognise encodings other than UTF-8 and GB18030.
"""
import argparse
import os
import sys
import unicodedata
from collections import namedtuple

from text_io import read_text, suffixed_path, write_lines
from text_title_helpers import CONTINUATION_END, LEADING_WS, SENTENCE_END
from title_classifier import (
    LEAD_IN_PUNCTUATION,
    OUT_OF_SEQUENCE,
    STRUCTURAL,
    chapters_out_of_sequence,
    classify,
    content,
    display_width,
    ends_sentence,
    full_line_threshold,
    detect_wrap_width,
    has_leading_indent,
    most_common_width,
)
from util_common import configure_console, pick_txt_file, same_file


OUTPUT_SUFFIX = "_fixed"
SIMPLE_OUTPUT_SUFFIX = "_joined"
CLOSING_PUNCTUATION = set("」』】）》”’\"'")
OPEN_TO_CLOSE = {
    "「": "」",
    "『": "』",
    "《": "》",
    "【": "】",
    "（": "）",
    "“": "”",
    "‘": "’",
}
INDENT = "　　"
# A line opening with one of these after a line ending in a colon is the
# speech that colon introduces, so it is joined to that line.
OPENING_DOUBLE_QUOTES = set("“＂\"")
STRAIGHT_QUOTE = '"'
# Fewer indented lines than this can't show that indents mark the paragraphs.
MIN_INDENTED_PARAGRAPHS = 2
# Fewer indented continuation lines than this could be chance, not indented wrapping.
MIN_INDENTED_CONTINUATIONS = 3
# Text that isn't hard-wrapped joins by punctuation alone when at least this
# share of its body lines end unfinished: few are in text broken only at
# paragraph ends, as poems and 未完待续 are.
MIN_BROKEN_LINE_SHARE = 0.1
# An opening quote left unclosed can't hold a paragraph open for longer than this.
MAX_OPEN_DELIMITER_LINES = 40

FixResult = namedtuple(
    "FixResult", "output_path encoding input_lines output_lines replaced_chars"
)
# Input lines first to last (indexes from 0) and the output lines they became.
LineGroup = namedtuple("LineGroup", "first last output")


def default_output_path(input_path, simple=False):
    return suffixed_path(input_path, SIMPLE_OUTPUT_SUFFIX if simple else OUTPUT_SUFFIX)


def strip_line_break(line):
    return line.rstrip("\r\n")


def is_closing_punctuation_only(line):
    text = content(line).strip()
    return bool(text) and all(char in CLOSING_PUNCTUATION for char in text)


def update_delimiter_stack(stack, line):
    """Track unmatched paired delimiters in a physical line."""
    for char in content(line).strip():
        closer = OPEN_TO_CLOSE.get(char)
        if closer is not None:
            stack.append(closer)
        elif stack and char == stack[-1]:
            stack.pop()


def closes_open_delimiter(stack, line):
    """Return whether a line closes the open delimiter before opening another."""
    if not stack:
        return False
    for char in content(line).strip():
        if char in OPEN_TO_CLOSE:
            return False
        if char == stack[-1]:
            return True
    return False


def count_straight_quotes(line):
    return content(line).count(STRAIGHT_QUOTE)


def closes_open_straight_quote(open_quote, line):
    """Return whether a line closes an open straight quote before opening anything.

    A straight " looks the same at both ends, so an odd count of them in the
    paragraph so far is what shows one is still open.
    """
    if not open_quote:
        return False
    for char in content(line).strip():
        if char in OPEN_TO_CLOSE:
            return False
        if char == STRAIGHT_QUOTE:
            return True
    return False


def make_paragraph(lines):
    """Join one paragraph's physical lines and apply the unified paragraph indent."""
    body = "".join(line.strip(LEADING_WS).strip() for line in lines)
    return INDENT + body if body else ""


def reflow_indent_block(lines):
    """Use indented lines as paragraph starts; following plain lines continue them."""
    paragraphs = []
    current = []
    delimiter_stack = []
    straight_quotes = 0
    for line in lines:
        starts_new_paragraph = (
            has_leading_indent(line)
            and current
            # An unclosed quote alone must not hold this back: speech running
            # over several paragraphs and typos would merge all that follow.
            and not closes_open_delimiter(delimiter_stack, line)
            and not closes_open_straight_quote(straight_quotes % 2 == 1, line)
            and not is_closing_punctuation_only(line)
        )
        if starts_new_paragraph:
            if current:
                paragraphs.append(make_paragraph(current))
            current = [line]
            delimiter_stack = []
            straight_quotes = 0
        else:
            current.append(line)
        update_delimiter_stack(delimiter_stack, line)
        straight_quotes += count_straight_quotes(line)
    if current:
        paragraphs.append(make_paragraph(current))
    return paragraphs


def reflow_width_block(lines):
    """Use the dominant physical-line width to distinguish hard wraps from paragraph ends."""
    common = most_common_width(lines)
    if common is None:
        return []

    threshold = full_line_threshold(common[0])

    paragraphs = []
    current = []
    delimiter_stack = []
    straight_quotes = 0
    for line in lines:
        current.append(line)
        update_delimiter_stack(delimiter_stack, line)
        straight_quotes += count_straight_quotes(line)
        # A straight " can't show which end it is, so an odd count holds the
        # paragraph open only across a line that leaves its sentence unfinished.
        open_quote = straight_quotes % 2 == 1 and not ends_sentence(line)
        if (
            (display_width(line) < threshold or ends_sentence(line))
            and (
                not (delimiter_stack or open_quote)
                or len(current) >= MAX_OPEN_DELIMITER_LINES
            )
        ):
            paragraphs.append(make_paragraph(current))
            current = []
            delimiter_stack = []
            straight_quotes = 0
    if current:
        paragraphs.append(make_paragraph(current))
    return paragraphs


def is_indented_speech_after_lead_in(line, previous):
    """Return whether an indent only sets off speech introduced by "他说：".

    Such an indent can appear in text that indents nothing else, so it says
    nothing about how the text marks its paragraphs.
    """
    text = content(line).strip()
    return (
        bool(previous)
        and content(previous).rstrip()[-1:] in LEAD_IN_PUNCTUATION
        and text[:1] in OPEN_TO_CLOSE
    )


def indents_mark_paragraphs(lines):
    """Return whether indents, rather than line widths, show where paragraphs start.

    A few stray indents don't: most paragraph starts must have one, compared with
    unindented lines right after a short line that finished a sentence. At a tie,
    indents would merge half the paragraphs, while widths still find both kinds.

    Nor do indents on every line. A line after a full line left unfinished
    continues a paragraph, so if such lines are mostly indented, the indents
    can't be telling paragraphs apart.
    """
    common = most_common_width(lines)
    if common is None:
        return False
    threshold = full_line_threshold(common[0])

    indented = 0
    unindented = 0
    indented_continuations = 0
    unindented_continuations = 0
    previous = ""
    for line in lines:
        finished = ends_sentence(previous)
        follows_full_line = bool(previous) and display_width(previous) >= threshold
        if has_leading_indent(line):
            if not is_indented_speech_after_lead_in(line, previous):
                indented += 1
                if follows_full_line and not finished:
                    indented_continuations += 1
        elif follows_full_line and not finished:
            unindented_continuations += 1
        elif previous and not follows_full_line and finished:
            unindented += 1
        previous = line
    if (
        indented_continuations >= MIN_INDENTED_CONTINUATIONS
        and indented_continuations > unindented_continuations
    ):
        return False
    return indented >= MIN_INDENTED_PARAGRAPHS and indented > unindented


def reflow_body_block(lines):
    """Reflow a consecutive body block without crossing a title or blank-line boundary."""
    if indents_mark_paragraphs(lines):
        return reflow_indent_block(lines)
    return reflow_width_block(lines)


def breaks_by_punctuation(blocks):
    """Return whether the body blocks were broken anywhere, indents and all.

    They were when the text isn't hard-wrapped, the lines left unfinished
    are many, and most of the lines after them are indented anyway, as in
    "翻了个身" / "　　不理他". Neither indents nor widths then show where a
    paragraph ends; only the punctuation at the end of each line does. The
    whole text decides, since a block between two titles may be a few lines.
    """
    body = [line for block in blocks for line in block]
    if not body or detect_wrap_width(body) is not None:
        return False
    unfinished = 0
    indented = 0
    unindented = 0
    for block in blocks:
        for previous, line in zip(block, block[1:]):
            if ends_with_final_punctuation(previous):
                continue
            unfinished += 1
            if is_indented_speech_after_lead_in(line, previous):
                continue  # 他说： / 　　“…” says nothing about breaking.
            if has_leading_indent(line):
                indented += 1
            else:
                unindented += 1
    return (
        unfinished >= MIN_BROKEN_LINE_SHARE * len(body)
        and indented >= MIN_INDENTED_CONTINUATIONS
        and indented > unindented
    )


def reflow_by_punctuation(lines):
    """Join each line without final punctuation to the next, with the paragraph indent."""
    paragraphs = []
    current = []
    for line in lines:
        current.append(line)
        if ends_with_final_punctuation(line):
            paragraphs.append(make_paragraph(current))
            current = []
    if current:
        paragraphs.append(make_paragraph(current))
    return paragraphs


def ends_with_final_punctuation(line):
    """Return whether a line ends with punctuation other than ，、；： and the like."""
    last = content(line).rstrip()[-1:]
    if last in CONTINUATION_END:
        return False
    # Unicode calls ～ and ~ symbols, but they end sentences here.
    return bool(last) and (
        last in SENTENCE_END or unicodedata.category(last).startswith("P")
    )


def join_unfinished_lines(lines):
    """Join each line without final punctuation to the line after it.

    A paragraph keeps the indent of its first line, whatever that is.
    """
    paragraphs = []
    joining = False
    for line in lines:
        if joining:
            paragraphs[-1] += content(line).strip()
        else:
            paragraphs.append(line.rstrip())
        joining = not ends_with_final_punctuation(line)
    return paragraphs


def join_speech_after_colons(paragraphs):
    """Join each paragraph that opens with a double quote to one ending in a
    colon just before it: 他说： / “走吧。” become 他说：“走吧。”.

    Whatever reflow chose, a colon right before a quote introduces it.
    """
    joined = []
    for paragraph in paragraphs:
        text = content(paragraph).strip()
        if (
            joined
            and content(joined[-1]).rstrip()[-1:] in LEAD_IN_PUNCTUATION
            and text[:1] in OPENING_DOUBLE_QUOTES
        ):
            joined[-1] = joined[-1].rstrip() + text
        else:
            joined.append(paragraph)
    return joined


def chapters_left_in_body(lines):
    """(line number from 1, text) for each chapter number out of sequence.

    fix_linebreaks reflows these with the body text around them; reporting
    them is the same note txt-to-epub gives.
    """
    clean_lines = [strip_line_break(line) for line in lines]
    return [
        (idx + 1, content(clean_lines[idx]).strip())
        for idx in sorted(chapters_out_of_sequence(clean_lines))
    ]


def sequence_note(number, text):
    return f"第 {number} 行章节号不按顺序，留在正文：{text}"


def visible_length(text):
    return len("".join(text.split()))


def group_paragraphs(sources, paragraphs):
    """Return a LineGroup for each paragraph a body block was reflowed into.

    sources holds (line index, text) for each line of the block. Reflowing
    joins lines in order and drops only white space, so counting the other
    characters shows which lines each paragraph came from.
    """
    groups = []
    position = 0
    for paragraph in paragraphs:
        start = position
        missing = visible_length(paragraph)
        while position < len(sources) and (position == start or missing > 0):
            missing -= visible_length(sources[position][1])
            position += 1
        groups.append(LineGroup(sources[start][0], sources[position - 1][0], [paragraph]))
    if position < len(sources):  # Lines of odd white space that left nothing.
        last = sources[-1][0]
        if groups:
            groups[-1] = groups[-1]._replace(last=last)
        else:
            groups.append(LineGroup(sources[0][0], last, []))
    return groups


def fix_linebreaks(lines, simple=False):
    """Return the repaired lines; fix_line_groups says how they are made."""
    return [line for group in fix_line_groups(lines, simple) for line in group.output]


def changed_groups(lines, groups):
    """Return the groups whose output differs from their input lines.

    White space dropped from the end of a line doesn't count, since it can't
    be seen.
    """
    return [
        group
        for group in groups
        if [line.rstrip() for line in lines[group.first : group.last + 1]]
        != [line.rstrip() for line in group.output]
    ]


def fix_line_groups(lines, simple=False):
    """Rejoin hard-wrapped paragraphs, keeping each title on a line of its own.

    Returns LineGroups in order, which together cover every input line once.

    title_classifier decides the titles. Every kind but a chapter number out
    of sequence stays on its own line; text after a title that belongs to the
    body is split off into the paragraph below it. simple joins body lines by
    their last character alone, as join_unfinished_lines does; so does the
    default when breaks_by_punctuation finds the text broken anywhere. In
    every mode a line ending in a colon takes a double-quoted line after it.
    """
    clean_lines = [strip_line_break(line) for line in lines]
    titles = classify(clean_lines)
    # LineGroups, and between them the body blocks: lists of (index, text).
    pieces = []
    body_block = []
    skip_until = -1

    def end_body_block():
        nonlocal body_block
        if body_block:
            pieces.append(body_block)
            body_block = []

    for idx, line in enumerate(clean_lines):
        if idx <= skip_until:
            continue  # Already joined to the chapter number above it.
        if content(line) == "":
            end_body_block()
            pieces.append(LineGroup(idx, idx, [""]))
            continue

        title = titles[idx]
        if title is None or title.kind == OUT_OF_SEQUENCE:
            body_block.append((idx, line))
            continue

        end_body_block()
        if title.kind == STRUCTURAL:
            pieces.append(LineGroup(idx, idx, [line.rstrip()]))
            continue
        leading = line[: len(line) - len(line.lstrip(LEADING_WS))]
        pieces.append(LineGroup(idx, title.last, [leading + title.text]))
        skip_until = title.last
        if title.body:
            body_block.append((idx, title.body))

    end_body_block()

    blocks = [
        [text for _, text in piece] for piece in pieces if isinstance(piece, list)
    ]
    if simple:
        reflow = join_unfinished_lines
    elif breaks_by_punctuation(blocks):
        reflow = reflow_by_punctuation
    else:
        reflow = reflow_body_block
    groups = []
    for piece in pieces:
        if not isinstance(piece, list):
            groups.append(piece)
            continue
        paragraphs = join_speech_after_colons(reflow([text for _, text in piece]))
        for group in group_paragraphs(piece, paragraphs):
            if groups and group.first <= groups[-1].last:
                # Body text split off the title on the same line.
                title = groups.pop()
                group = LineGroup(title.first, group.last, title.output + group.output)
            groups.append(group)
    return groups


def process_file(input_path, output_path=None, encoding=None, simple=False):
    if output_path is None:
        output_path = default_output_path(input_path, simple)
    if same_file(input_path, output_path):
        raise ValueError("output path must be different from input path")

    lines, used_encoding, replaced = read_text(input_path, encoding)
    fixed = fix_linebreaks(lines, simple)
    write_lines(output_path, [line + "\n" for line in fixed])
    print(f"写入: {output_path} ({len(fixed)} 行)")
    for number, text in chapters_left_in_body(lines):
        print(f"注意: {sequence_note(number, text)}", file=sys.stderr)
    return FixResult(output_path, used_encoding, len(lines), len(fixed), replaced)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="合并正文硬换行，同时保留标题、元数据和分隔符等结构行。"
    )
    parser.add_argument(
        "input_txt",
        nargs="?",
        help="要处理的 TXT 文件；省略时浏览目录并选择文件",
    )
    parser.add_argument(
        "-o", "--output", help="输出 TXT 路径（默认使用 _fixed 后缀，--simple 时为 _joined）"
    )
    parser.add_argument(
        "--encoding", help="输入文件编码，例如 big5（默认自动检测）"
    )
    parser.add_argument(
        "--simple",
        action="store_true",
        help="简化模式：行尾没有标点或是逗号、顿号、分号、冒号的正文行直接接到下一行，不看缩进、行宽和引号",
    )
    return parser.parse_args(argv)


def main(argv=None):
    configure_console()
    args = parse_args(argv)
    input_path = args.input_txt or pick_txt_file()
    if input_path is None:
        return 1

    if not os.path.isfile(input_path):
        print(f"找不到文件: {input_path}", file=sys.stderr)
        return 1

    try:
        process_file(
            input_path, args.output, encoding=args.encoding, simple=args.simple
        )
    except Exception as exc:
        print(f"处理失败: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
