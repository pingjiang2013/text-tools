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
"""

import argparse
import os
import sys
from typing import NamedTuple

from text_io import read_decoded, split_lines, suffixed_path, write_lines
from text_title_helpers import LEADING_WS
from title_classifier import (
    OUT_OF_SEQUENCE,
    STRUCTURAL,
    classify,
    classify_text,
    content,
    title_name_separator,
)
from util_common import configure_console, pick_txt_file, same_file


FULL_WIDTH_INDENT = "　　"
OUTPUT_SUFFIX = "_indented"


class BodyIndentResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    # (line number from 1, line as it was) for each title line.
    titles: list
    body: int  # Body lines; every one now starts with FULL_WIDTH_INDENT.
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
    text = line.rstrip("\r\n")
    if title.kind == STRUCTURAL:
        return line
    if title.first == title.last:
        heading = title.text
    else:
        kind = classify_text(content(text))
        heading = kind.title if kind else content(text)
    if title.body:
        heading += title_name_separator(text) + title.body
    leading = text[: len(text) - len(text.lstrip(LEADING_WS))]
    return leading + heading + line[len(text):]


def indent_body(lines):
    """Start every body line with FULL_WIDTH_INDENT and space the headings.

    Blank lines stay. lines keep their own line endings, and so do the new
    lines.
    """
    found = classify([line.rstrip("\r\n") for line in lines])
    title_of = {
        index: title
        for title in found
        if title is not None and title.kind != OUT_OF_SEQUENCE
        for index in range(title.first, title.last + 1)
    }
    new_lines = []
    titles = []
    body = changed = titles_changed = 0
    for index, line in enumerate(lines):
        if not line.strip():
            new_lines.append(line)
        elif index in title_of:
            title = title_of[index]
            new = spaced_heading(line, title) if index == title.first else line
            new_lines.append(new)
            titles.append((index + 1, line))
            titles_changed += new != line
        else:
            new = FULL_WIDTH_INDENT + line.lstrip()
            new_lines.append(new)
            body += 1
            changed += new != line
    out_of_sequence = [
        (title.first + 1, lines[title.first])
        for title in found
        if title is not None and title.kind == OUT_OF_SEQUENCE
    ]
    return BodyIndentResult(new_lines, titles, body, changed, titles_changed, out_of_sequence)


def process_file(input_path, output_path=None):
    """Write the re-indented text. Returns (output path, BodyIndentResult)."""
    output_path = output_path or default_output_path(input_path)
    if same_file(input_path, output_path):
        raise ValueError("输出路径不能与输入文件相同，以免覆盖原文件")

    text, _, _ = read_decoded(input_path)
    result = indent_body(split_lines(text))
    write_lines(output_path, result.lines)
    return output_path, result


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="将非空正文行的行首规范为两个中文全角空格，标题中的半角空格改为全角。"
    )
    parser.add_argument("input_txt", nargs="?", help="要处理的 TXT 路径；省略时浏览目录选择")
    parser.add_argument("-o", "--output", help="输出 TXT 路径（默认使用 _indented 后缀）")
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
        output_path, result = process_file(input_path, args.output)
    except Exception as exc:
        print(f"处理失败: {exc}", file=sys.stderr)
        return 1

    for number, line in result.out_of_sequence:
        print(f"注意：第 {number} 行“{line.strip()}”章节号不按顺序，当作正文", file=sys.stderr)
    print(f"写入: {os.path.abspath(output_path)}")
    spacing = f"，其中 {result.titles_changed} 行调整了空格" if result.titles_changed else ""
    print(
        f"已规范正文 {result.body} 行（改动 {result.changed} 行）；"
        f"保留标题 {len(result.titles)} 行{spacing}，以及空行。"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
