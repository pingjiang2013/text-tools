# -*- coding: utf-8 -*-
"""Remove lines containing a specified text fragment from a text file.

Usage examples:
    python remove_lines_by_content.py input.txt -k "keyword"
    python remove_lines_by_content.py input.txt -k "keyword" -o cleaned.txt
    python remove_lines_by_content.py
"""

import argparse
import os
import sys
from typing import NamedTuple

from text_io import read_lines, suffixed_path, write_lines
from util_common import (
    add_input_arguments,
    add_output_argument,
    check_output_path,
    configure_console,
    run_file_tool,
)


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
    check_output_path(input_path, output_path)

    lines, encoding, replaced = read_lines(input_path, encoding)
    filtered_lines, removed_count = remove_matching_lines(lines, keyword)
    write_lines(output_path, filtered_lines)
    return FilterResult(output_path, removed_count, len(filtered_lines), encoding, replaced)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="删除文本文件中包含指定内容的整行。")
    add_input_arguments(parser)
    parser.add_argument("-k", "--keyword", help="删除所有包含此普通文本的行（区分大小写）")
    add_output_argument(parser, f"{OUTPUT_SUFFIX} 后缀")
    return parser.parse_args(argv)


def main(argv=None):
    configure_console()
    args = parse_args(argv)

    def work(input_path):
        keyword = args.keyword if args.keyword is not None else ask_keyword()
        result = process_file(input_path, keyword, args.output, args.encoding)
        print(f"写入: {os.path.abspath(result.output_path)}")
        print(f"已删除 {result.removed} 行，保留 {result.kept} 行。")

    return run_file_tool(args.input_txt, work)


if __name__ == "__main__":
    sys.exit(main())
