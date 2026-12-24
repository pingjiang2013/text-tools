# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.9"
# dependencies = ["chardet>=5,<6"]
# ///
"""
Replace every Chinese character in a text file with "大".

Chapter title lines stay as they were: a line counts as a title when the
标题前后空行 tool (title_spacing.find_chapter_titles) finds it, so "第一章 初见"
or "楔子" is kept, while a chapter number mentioned out of sequence in the body
is not. Everything else stays as it was too, including punctuation, Latin
letters, digits, kana, hangul, and line endings. Japanese kanji are the same
Unicode characters as Chinese ones, so they are replaced too.

Usage:
    python replace_chinese_chars.py input.txt
    python replace_chinese_chars.py input.txt -o output.txt
    python replace_chinese_chars.py input.txt --encoding big5
    python replace_chinese_chars.py

Default output path is <input>_da<ext>, written as UTF-8. The input file is
never modified. Omitting input.txt starts the shared interactive file picker.
Run with ``uv run replace_chinese_chars.py`` to get chardet, which is needed to
recognise encodings other than UTF-8 and GB18030.
"""
import argparse
import re
import sys

from text_io import read_decoded, split_lines, suffixed_path, write_lines
from title_spacing import find_chapter_titles
from util_common import (
    add_input_arguments,
    add_output_argument,
    check_output_path,
    configure_console,
    run_file_tool,
)


REPLACEMENT = "大"
OUTPUT_SUFFIX = "_da"
# Unicode's Han script, up to CJK Extension J (Unicode 17).
HAN_PATTERN = re.compile(
    "["
    "⺀-⺙⺛-⻳⼀-⿕"  # radicals
    "々〇〡-〩〸-〻"  # 々, 〇, Suzhou numerals
    "㐀-䶿一-鿿"  # Extension A, the main block
    "豈-舘並-龎"  # compatibility ideographs
    "\U00016fe2\U00016fe3\U00016ff0\U00016ff1"  # old Chinese marks
    "\U00020000-\U0002a6df\U0002a700-\U0002ebe0\U0002ebf0-\U0002ee5d"  # B to I
    "\U0002f800-\U0002fa1d"  # compatibility supplement
    "\U00030000-\U0003347f"  # G, H, J
    "]"
)


def replace_chinese(text):
    """Return (new text, number of Chinese characters found)."""
    return HAN_PATTERN.subn(REPLACEMENT, text)


def replace_outside_titles(text):
    """Replace Chinese characters on every line but the chapter titles.

    Returns (new text, characters replaced, title lines kept).
    """
    lines = split_lines(text)
    titles = set(find_chapter_titles(lines)[0])
    count = 0
    for index, line in enumerate(lines):
        if index not in titles:
            lines[index], found = replace_chinese(line)
            count += found
    return "".join(lines), count, len(titles)


def default_output_path(input_path):
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def process_file(input_path, output_path=None, encoding=None):
    """Write the replaced text. Returns (output path, characters replaced)."""
    output_path = output_path or default_output_path(input_path)
    check_output_path(input_path, output_path)

    text, _, _ = read_decoded(input_path, encoding)
    replaced_text, count, kept = replace_outside_titles(text)
    write_lines(output_path, [replaced_text])
    print(f"写入: {output_path} (替换 {count} 个汉字，保留 {kept} 个章节标题行)")
    return output_path, count


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="把文本文件中除章节标题行以外的所有汉字替换为“大”。"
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
