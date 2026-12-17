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
letters, digits, kana, hangul, and line endings. Japanese kanji are the same Unicode characters
as Chinese ones, so they are replaced too.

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
import os
import re
import sys

from text_io import read_decoded, split_lines, suffixed_path
from title_spacing import find_chapter_titles
from util_common import configure_console, pick_txt_file, same_file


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
    if output_path is None:
        output_path = default_output_path(input_path)
    if same_file(input_path, output_path):
        raise ValueError("输入与输出必须是不同文件，原文件需要保留。")

    text, _, _ = read_decoded(input_path, encoding)
    replaced_text, count, kept = replace_outside_titles(text)
    # newline="" keeps LF, CRLF, and CR as they were.
    with open(output_path, "w", encoding="utf-8", newline="") as output_file:
        output_file.write(replaced_text)
    print(f"写入: {output_path} (替换 {count} 个汉字，保留 {kept} 个章节标题行)")
    return output_path, count


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="把文本文件中除章节标题行以外的所有汉字替换为“大”。"
    )
    parser.add_argument(
        "input_txt", nargs="?", help="要处理的 TXT 文件；省略时浏览目录并选择文件"
    )
    parser.add_argument(
        "-o", "--output",
        help=f"输出 TXT 路径（默认使用 {OUTPUT_SUFFIX} 后缀）；已有文件会被覆盖",
    )
    parser.add_argument("--encoding", help="输入文件编码，例如 big5（默认自动检测）")
    return parser.parse_args(argv)


def main(argv=None):
    configure_console()
    args = parse_args(argv)
    try:
        input_path = args.input_txt or pick_txt_file()
        if input_path is None:
            return 1
        if not os.path.isfile(input_path):
            print(f"找不到文件: {input_path}", file=sys.stderr)
            return 1
        process_file(input_path, args.output, args.encoding)
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, ValueError) as error:
        print(f"处理失败: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
