#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.9"
# dependencies = ["chardet>=5,<6"]
# ///
"""按章节拆分：把一个文本文件按章节拆成多个文件。

章节标题由 title_classifier 找出，与“标题前后空行”相同：第一章、第3回、卷二、
楔子、Chapter 12 等，加上 --numbered 时也包括“2024 大事记”这样的编号标题。
章节号不按顺序的行（正文里提到的章节）不拆分。第一个章节之前的内容单独存为
“开头”；下面没有正文的标题（如紧接着第一章的“第一卷”）并入下一个文件。
每个文件的内容与原文完全相同，把它们依次合并就得到原文件。

无参数运行时浏览目录并选择 TXT 文件，默认输出到 <文件名>_chapters 文件夹，
文件名如“001 第一章　初见.txt”。也支持 input.txt -o 文件夹 和 --per-file 章数。
输入编码自动检测（--encoding 可指定），输出为 UTF-8，换行符保持不变。
输入文件保持不变，文件夹里的同名文件会被覆盖。
"""

import argparse
import os
import sys
from pathlib import Path
from typing import List, NamedTuple, Optional

from text_io import read_decoded, split_lines, write_lines
from title_classifier import CHAPTER, CHAPTER_WITH_BODY, NUMBERED, OUT_OF_SEQUENCE, classify
from util_common import configure_console, pick_txt_file

OUTPUT_SUFFIX = "_chapters"
FRONT_MATTER_NAME = "开头"
# A file name keeps this many characters of its titles at most.
MAX_TITLE_CHARS = 80
# Characters Windows doesn't allow in a file name, and the full-width ones used instead.
NAME_REPLACEMENTS = str.maketrans({
    "\\": "＼", "/": "／", ":": "：", "*": "＊", "?": "？",
    '"': "＂", "<": "＜", ">": "＞", "|": "｜",
})


class Part(NamedTuple):
    start: int  # Index of the part's first line.
    end: int  # Index after its last line.
    titles: List[str]  # The chapter titles it holds; empty for the front matter.


class SplitResult(NamedTuple):
    parts: List[Part]
    names: List[str]  # A file name for each part.
    chapters: int  # Chapter titles found.
    out_of_sequence: List[int]  # Indexes of chapter titles left in the body.


class SplitFileResult(NamedTuple):
    output_dir: Path
    encoding: str
    lines: int
    chapters: int
    paths: List[Path]
    replaced: int  # 无法解码、已标记为 U+FFFD 的字符数


def split_kinds(numbered: bool = False) -> set:
    kinds = {CHAPTER, CHAPTER_WITH_BODY}
    return kinds | {NUMBERED} if numbered else kinds


def find_chapters(lines: List[str], numbered: bool = False) -> tuple:
    """([(first, last, title)] of each chapter title, [indexes out of sequence]).

    first and last are the title's line indexes: a chapter number alone runs
    to its name on the next line.
    """
    kinds = split_kinds(numbered)
    chapters = []
    rejected = []
    for title in classify([line.rstrip("\r\n") for line in lines]):
        if title is None:
            continue
        if title.kind in kinds:
            chapters.append((title.first, title.last, title.text))
        elif title.kind == OUT_OF_SEQUENCE:
            rejected.append(title.first)
    return chapters, rejected


def has_text(lines: List[str], start: int, end: int) -> bool:
    return any(line.strip() for line in lines[start:end])


def split_parts(lines: List[str], numbered: bool = False, per_file: int = 1) -> SplitResult:
    """Cut lines into parts at the chapter titles, per_file chapters to a part.

    A title with nothing under it before the next title, such as a volume
    heading, joins the next chapter, and does not count toward per_file. Lines
    before the first chapter make a part of their own if they hold any text;
    otherwise they go with the first chapter.
    """
    if per_file < 1:
        raise ValueError("每个文件至少要有 1 章。")
    chapters, rejected = find_chapters(lines, numbered)
    if not chapters:
        return SplitResult([], [], 0, rejected)

    # Sections: (start, titles) for each chapter, with bodiless titles joined on.
    sections = []
    pending: List[str] = []
    pending_start = None
    for number, (first, last, text) in enumerate(chapters):
        next_start = chapters[number + 1][0] if number + 1 < len(chapters) else len(lines)
        start = first if pending_start is None else pending_start
        if not has_text(lines, last + 1, next_start) and number + 1 < len(chapters):
            pending.append(text)
            pending_start = start
            continue
        sections.append((start, pending + [text]))
        pending, pending_start = [], None

    parts = []
    front_end = sections[0][0]
    if has_text(lines, 0, front_end):
        parts.append(Part(0, front_end, []))
    else:
        sections[0] = (0, sections[0][1])
    for group in range(0, len(sections), per_file):
        chunk = sections[group : group + per_file]
        after = group + per_file
        end = sections[after][0] if after < len(sections) else len(lines)
        parts.append(Part(chunk[0][0], end, [t for _, titles in chunk for t in titles]))
    return SplitResult(parts, file_names(parts, per_file), len(chapters), rejected)


def safe_name(text: str) -> str:
    """text as a file name on Windows and the Mac."""
    text = "".join(" " if ord(char) < 32 else char for char in text.translate(NAME_REPLACEMENTS))
    text = " ".join(text.split())
    if len(text) > MAX_TITLE_CHARS:
        text = text[:MAX_TITLE_CHARS].rstrip() + "…"
    return text.rstrip(". ")


def part_label(part: Part, per_file: int) -> str:
    if not part.titles:
        return FRONT_MATTER_NAME
    if per_file == 1 or len(part.titles) == 1:
        return " ".join(part.titles)
    return f"{part.titles[0]} - {part.titles[-1]}"


def file_names(parts: List[Part], per_file: int = 1) -> List[str]:
    """"001 第一章　初见.txt" for each part, numbered from 1; the front matter is 0."""
    first = 0 if parts and not parts[0].titles else 1
    width = max(2, len(str(first + len(parts) - 1)))
    return [
        f"{first + number:0{width}d} {safe_name(part_label(part, per_file))}.txt"
        for number, part in enumerate(parts)
    ]


def default_output_dir(input_path) -> Path:
    path = Path(input_path)
    return path.with_name(path.stem + OUTPUT_SUFFIX)


def existing_names(output_dir, names: List[str]) -> List[str]:
    """The names that would overwrite a file already in output_dir."""
    return [name for name in names if os.path.exists(os.path.join(output_dir, name))]


def write_parts(output_dir, lines: List[str], result: SplitResult) -> List[Path]:
    """Write each part as UTF-8 into output_dir, made if it doesn't exist."""
    output_dir = Path(output_dir)
    output_dir.mkdir(exist_ok=True)
    paths = []
    for part, name in zip(result.parts, result.names):
        path = output_dir / name
        write_lines(path, lines[part.start : part.end])
        paths.append(path)
    return paths


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", type=Path, nargs="?",
        help="输入文本文件；省略时浏览目录并选择文件",
    )
    parser.add_argument(
        "-o", "--output-dir", type=Path,
        help=f"输出文件夹，默认是输入文件旁边的 <文件名>{OUTPUT_SUFFIX}；同名文件会被覆盖",
    )
    parser.add_argument("--per-file", type=int, default=1, help="每个文件的章数（默认 1）")
    parser.add_argument(
        "--numbered", action="store_true", help="编号行也算章节标题，如“2024 大事记”"
    )
    parser.add_argument("--encoding", help="输入文件编码，例如 big5（默认自动检测）")
    args = parser.parse_args(argv)
    if args.per_file < 1:
        parser.error("--per-file 至少为 1。")
    return args


def process_file(
    input_path, output_dir=None, encoding=None, numbered=False, per_file=1
) -> SplitFileResult:
    input_path = Path(input_path)
    output_dir = Path(output_dir) if output_dir else default_output_dir(input_path)
    if output_dir.exists() and not output_dir.is_dir():
        raise ValueError(f"输出路径不是文件夹：{output_dir}")
    if not output_dir.parent.is_dir():
        raise ValueError(f"输出文件夹所在的文件夹不存在：{output_dir.parent}")

    text, used, replaced = read_decoded(input_path, encoding)
    lines = split_lines(text)
    result = split_parts(lines, numbered, per_file)
    if not result.parts:
        raise ValueError("没有找到章节标题，无法拆分。")
    paths = write_parts(output_dir, lines, result)
    print(f"写入: {output_dir} ({len(lines)} 行，{result.chapters} 个章节，{len(paths)} 个文件)")
    return SplitFileResult(output_dir, used, len(lines), result.chapters, paths, replaced)


def main(argv=None) -> int:
    configure_console()
    args = parse_args(argv)
    try:
        input_path = args.input or pick_txt_file()
        if input_path is None:
            return 1
        if not Path(input_path).is_file():
            print(f"找不到文件: {input_path}", file=sys.stderr)
            return 1
        process_file(input_path, args.output_dir, args.encoding, args.numbered, args.per_file)
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, ValueError) as error:
        print(f"处理失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
