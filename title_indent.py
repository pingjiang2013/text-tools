# -*- coding: utf-8 -*-
"""Give every chapter title the same indent: the one most titles already have.

The titles are the ones the 标题前后空行 tool spaces (title_spacing, from
title_classifier): chapter numbers and names such as 第一章, 第3回 or 楔子,
with numbered headings such as "2024 大事记" only when asked for. A title's indent
is its leading half-width spaces, full-width spaces and tabs, counted exactly,
so "　　" (two full-width spaces) and "    " (four half-width spaces) are
different conventions. The indent most titles use wins, with ties going to the
one that appears first; no indent at all is a convention like any other. Every
title then gets that indent, including a chapter's name on the line after its
number. Body text, line endings and anything after the indent are unchanged,
and a chapter number that breaks the sequence stays body text, as in the other
tools.

Usage examples:
    python title_indent.py input.txt
    python title_indent.py input.txt -o output.txt --numbered
"""

from __future__ import annotations

import argparse
import sys
from typing import NamedTuple

from text_io import read_decoded, split_lines, suffixed_path, write_lines
from text_title_helpers import LEADING_WS
from title_spacing import find_chapter_title_spans, is_blank
from util_common import configure_console

OUTPUT_SUFFIX = "_title_indent"
_WS_NAMES = {"　": "全角空格", " ": "半角空格", "\t": "制表符"}


class IndentResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    indent: str  # The indent every title now has.
    # (line number from 1, original line) for each title, in order.
    titles: list
    changed: int  # Titles whose indent changes.
    uses: int  # Titles that already had the chosen indent.
    # (line number from 1, line) for each chapter number left as body text
    # because it breaks the sequence.
    out_of_sequence: list
    # (line number from 1, original line) for each title whose indent changes.
    changed_titles: list


def leading_indent(line: str) -> str:
    """The run of half-width spaces, full-width spaces and tabs a line starts with."""
    text = line.rstrip("\r\n")
    return text[: len(text) - len(text.lstrip(LEADING_WS))]


def describe_indent(indent: str) -> str:
    """'　　' -> '2 个全角空格'; '' -> '无缩进'; ' 　' -> '1 个半角空格、1 个全角空格'."""
    if not indent:
        return "无缩进"
    runs = []
    for char in indent:
        if runs and runs[-1][0] == char:
            runs[-1][1] += 1
        else:
            runs.append([char, 1])
    return "、".join(f"{count} 个{_WS_NAMES.get(char, repr(char))}" for char, count in runs)


def most_common_indent(indents: list) -> str:
    """The indent used most often; a tie goes to the one seen first."""
    counts = {}
    for indent in indents:
        counts[indent] = counts.get(indent, 0) + 1
    return max(counts, key=counts.get) if counts else ""


def _reindent(line: str, indent: str) -> str:
    return indent + line[len(leading_indent(line)):]


def standardize_title_indent(lines: list, numbered: bool = False) -> IndentResult:
    """lines keep their own line endings. numbered also counts headings such
    as "2024 大事记", as in title_spacing."""
    spans, rejected = find_chapter_title_spans(lines, numbered)
    indent = most_common_indent([leading_indent(lines[first]) for first, _ in spans])
    result = list(lines)
    changed_titles = []
    uses = 0
    for first, last in spans:
        if leading_indent(lines[first]) == indent:
            uses += 1
        title_changed = False
        for index in range(first, last + 1):
            if is_blank(lines[index]):
                continue
            new = _reindent(lines[index], indent)
            if new != lines[index]:
                result[index] = new
                title_changed = True
        if title_changed:
            changed_titles.append((first + 1, lines[first]))
    return IndentResult(
        result,
        indent,
        [(first + 1, lines[first]) for first, _ in spans],
        len(changed_titles),
        uses,
        [(index + 1, lines[index]) for index in rejected],
        changed_titles,
    )


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="统一章节标题的缩进：采用原文中标题最常用的缩进（可以是不缩进）"
    )
    parser.add_argument("input", help="输入文本文件")
    parser.add_argument("-o", "--output", help=f"输出文件（默认 <输入>{OUTPUT_SUFFIX}.txt）")
    parser.add_argument(
        "--numbered", action="store_true", help="编号行也算标题，如“2024 大事记”"
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    configure_console()
    args = parse_args(argv)
    text, _, _ = read_decoded(args.input)
    # Split only at LF, CRLF and CR, keeping each, as the 文本工具 window does.
    lines = split_lines(text)
    result = standardize_title_indent(lines, args.numbered)
    for number, line in result.out_of_sequence:
        print(f"注意：第 {number} 行“{line.strip()}”章节号不按顺序，当作正文", file=sys.stderr)
    if not result.titles:
        print("没有找到章节标题，未写出文件。")
        return 1
    summary = (
        f"找到 {len(result.titles)} 个章节标题，最常用的缩进："
        f"{describe_indent(result.indent)}（{result.uses} 个）"
    )
    if not result.changed:
        print(f"{summary}，标题缩进已一致，未写出文件。")
        return 0
    output = args.output or default_output_path(args.input)
    write_lines(output, result.lines)
    print(f"{summary}，已统一 {result.changed} 个标题 → {output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
