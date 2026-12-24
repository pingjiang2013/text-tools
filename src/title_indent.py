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
tools. The input file is never modified.

Usage examples:
    python title_indent.py input.txt
    python title_indent.py input.txt -o output.txt --numbered
    python title_indent.py
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from typing import NamedTuple

from text_io import is_blank, read_lines, suffixed_path, write_lines
from text_title_helpers import leading_indent
from title_spacing import find_chapter_title_spans
from util_common import (
    add_input_arguments,
    add_output_argument,
    check_output_path,
    configure_console,
    print_out_of_sequence,
    run_file_tool,
)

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
    # (line number from 1, original line) for each title whose indent changes. Of a
    # title on two lines, a number and its name, it is the first that changes.
    changed_titles: list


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
    return Counter(indents).most_common(1)[0][0] if indents else ""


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
        changed = [
            index
            for index in range(first, last + 1)
            if not is_blank(lines[index]) and leading_indent(lines[index]) != indent
        ]
        for index in changed:
            result[index] = indent + lines[index][len(leading_indent(lines[index])):]
        if changed:
            changed_titles.append((changed[0] + 1, lines[changed[0]]))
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
    add_input_arguments(parser)
    add_output_argument(parser, f"{OUTPUT_SUFFIX} 后缀")
    parser.add_argument(
        "--numbered", action="store_true", help="编号行也算标题，如“2024 大事记”"
    )
    return parser.parse_args(argv)


def process_file(input_path, output_path=None, encoding=None, numbered=False) -> int:
    """Write the text with its titles' indents changed, if any do. Returns the exit code."""
    output_path = output_path or default_output_path(input_path)
    check_output_path(input_path, output_path)

    lines, _, _ = read_lines(input_path, encoding)
    result = standardize_title_indent(lines, numbered)
    print_out_of_sequence(result.out_of_sequence)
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
    write_lines(output_path, result.lines)
    print(f"{summary}，已统一 {result.changed} 个标题 → {output_path}")
    return 0


def main(argv=None) -> int:
    configure_console()
    args = parse_args(argv)
    return run_file_tool(
        args.input_txt,
        lambda path: process_file(path, args.output, args.encoding, args.numbered),
    )


if __name__ == "__main__":
    sys.exit(main())
