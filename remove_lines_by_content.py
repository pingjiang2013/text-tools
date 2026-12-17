# -*- coding: utf-8 -*-
"""Remove lines containing a specified text fragment from a text file.

Usage examples:
    python remove_lines_by_content.py input.txt -k "keyword"
    python remove_lines_by_content.py input.txt -k "keyword" -o cleaned.txt
"""

import argparse
import os
import sys
from typing import NamedTuple

from text_io import read_decoded, split_lines, suffixed_path, write_lines
from util_common import configure_console, pick_txt_file, same_file


OUTPUT_SUFFIX = "_filtered"


class FilterResult(NamedTuple):
    output_path: str
    removed: int
    kept: int
    encoding: str
    replaced: int


def default_output_path(input_path):
    """Return the default filtered-file path next to *input_path*."""
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def ask_keyword():
    """Prompt until the user supplies a non-empty text fragment."""
    while True:
        keyword = input("请输入要删除的行中包含的内容: ")
        if keyword:
            return keyword
        print("内容不能为空，请重新输入。")


def read_lines(input_path, encoding=None):
    """Read a file as lines. Returns (lines, encoding, replaced_chars).

    Each line keeps its own line ending, so the lines left are written unchanged.
    encoding=None detects it.
    """
    text, encoding, replaced = read_decoded(input_path, encoding)
    return split_lines(text), encoding, replaced


def remove_matching_lines(lines, keyword):
    """Return lines that do not contain *keyword* and the number removed."""
    filtered_lines = [line for line in lines if keyword not in line]
    return filtered_lines, len(lines) - len(filtered_lines)


def find_matching_lines(lines, keyword):
    """Return (line number from 1, line) for the lines that contain *keyword*."""
    return [(number, line) for number, line in enumerate(lines, 1) if keyword in line]


def process_file(input_path, keyword, output_path=None, encoding=None):
    if not keyword:
        raise ValueError("要匹配的内容不能为空")

    output_path = output_path or default_output_path(input_path)
    if same_file(input_path, output_path):
        raise ValueError("输出路径不能与输入文件相同，以免覆盖原文件")

    lines, encoding, replaced = read_lines(input_path, encoding)
    filtered_lines, removed_count = remove_matching_lines(lines, keyword)
    write_lines(output_path, filtered_lines)
    return FilterResult(output_path, removed_count, len(filtered_lines), encoding, replaced)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="删除文本文件中包含指定内容的整行。")
    parser.add_argument("input_txt", nargs="?", help="要处理的 TXT 路径；省略时浏览目录选择")
    parser.add_argument("-k", "--keyword", help="删除所有包含此普通文本的行（区分大小写）")
    parser.add_argument("-o", "--output", help="输出 TXT 路径（默认使用 _filtered 后缀）")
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

    keyword = args.keyword if args.keyword is not None else ask_keyword()
    if not keyword:
        print("要匹配的内容不能为空。", file=sys.stderr)
        return 1

    try:
        result = process_file(input_path, keyword, args.output)
    except Exception as exc:
        print(f"处理失败: {exc}", file=sys.stderr)
        return 1

    print(f"写入: {os.path.abspath(result.output_path)}")
    print(f"已删除 {result.removed} 行，保留 {result.kept} 行。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
