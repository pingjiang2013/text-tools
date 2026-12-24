# -*- coding: utf-8 -*-
"""Normalize non-title text lines to start with two full-width spaces.

Titles come from title_classifier, as in the 换行修复 and 标题前后空行 tools,
and keep their own indent. Their headings are spaced as 换行修复 writes them:
"第一章 初见" becomes "第一章　初见", with a full-width space between the
number and the name, and trailing spaces go. A chapter's name on the line
after its number and other title lines, such as "作者：张三", stay as they
were. A chapter number out of sequence ("第九章" between 第一章 and 第二章)
is body text and gets the indent. Unlike 换行修复, no lines are joined or
split. The output is UTF-8 with each line's own line ending; the input
file is never modified. The 正文缩进 tool of the 文本工具 window does the same.

Usage examples:
    python normalize_body_indent.py input.txt
    python normalize_body_indent.py input.txt -o indented.txt
    python normalize_body_indent.py
"""

import argparse
import os
import sys
from typing import NamedTuple

from text_io import (
    is_blank,
    line_ending,
    read_lines,
    suffixed_path,
    without_ending,
    write_lines,
)
from text_title_helpers import PARAGRAPH_INDENT, leading_indent
from title_classifier import (
    STRUCTURAL,
    classify_text,
    content,
    find_titles,
    title_name_separator,
)
from util_common import (
    add_input_arguments,
    add_output_argument,
    check_output_path,
    configure_console,
    print_out_of_sequence,
    run_file_tool,
)


OUTPUT_SUFFIX = "_indented"


class BodyIndentResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    # (line number from 1, line as it was) for each title line.
    titles: list
    body: int  # Body lines; every one now starts with PARAGRAPH_INDENT.
    changed: int  # Body lines whose indent changes.
    titles_changed: int  # Title lines whose spacing changes.
    # (line number from 1, line) for each chapter number indented as body text
    # because it breaks the sequence.
    out_of_sequence: list


def default_output_path(input_path):
    """Return the default indented-file path next to *input_path*."""
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def spaced_heading(line, title):
    """Return the first line of *title* spaced as 换行修复 writes its heading.

    line is that line with its line ending. Its indent and line ending stay;
    the heading is the title's own text, but only from this line: a name
    on the next line stays on its own line. Body text after the heading
    stays on the line, after a separator.
    """
    if title.kind == STRUCTURAL:
        return line
    text = without_ending(line)
    if title.first == title.last:
        heading = title.text
    else:
        kind = classify_text(content(text))
        heading = kind.title if kind else content(text)
    if title.body:
        heading += title_name_separator(text) + title.body
    return leading_indent(line) + heading + line_ending(line)


def indent_body(lines):
    """Start every body line with PARAGRAPH_INDENT and space the headings.

    Blank lines stay. lines keep their own line endings, and so do the new
    lines.
    """
    found, rejected = find_titles(lines)
    title_of = {
        index: title for title in found for index in range(title.first, title.last + 1)
    }
    new_lines = []
    titles = []
    body = changed = titles_changed = 0
    for index, line in enumerate(lines):
        if is_blank(line):
            new_lines.append(line)
        elif index in title_of:
            title = title_of[index]
            new = spaced_heading(line, title) if index == title.first else line
            new_lines.append(new)
            titles.append((index + 1, line))
            titles_changed += new != line
        else:
            new = PARAGRAPH_INDENT + line.lstrip()
            new_lines.append(new)
            body += 1
            changed += new != line
    return BodyIndentResult(
        new_lines,
        titles,
        body,
        changed,
        titles_changed,
        [(index + 1, lines[index]) for index in rejected],
    )


def process_file(input_path, output_path=None, encoding=None):
    """Write the re-indented text. Returns the BodyIndentResult."""
    output_path = output_path or default_output_path(input_path)
    check_output_path(input_path, output_path)

    lines, _, _ = read_lines(input_path, encoding)
    result = indent_body(lines)
    write_lines(output_path, result.lines)
    print_out_of_sequence(result.out_of_sequence)
    print(f"写入: {os.path.abspath(output_path)}")
    spacing = f"，其中 {result.titles_changed} 行调整了空格" if result.titles_changed else ""
    print(
        f"已规范正文 {result.body} 行（改动 {result.changed} 行）；"
        f"保留标题 {len(result.titles)} 行{spacing}，以及空行。"
    )
    return result


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="将非空正文行的行首规范为两个中文全角空格，标题中的半角空格改为全角。"
    )
    add_input_arguments(parser)
    add_output_argument(parser, f"{OUTPUT_SUFFIX} 后缀")
    return parser.parse_args(argv)


def main(argv=None):
    configure_console()
    args = parse_args(argv)

    def work(input_path):
        process_file(input_path, args.output, args.encoding)

    return run_file_tool(args.input_txt, work)


if __name__ == "__main__":
    sys.exit(main())
