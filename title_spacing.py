# -*- coding: utf-8 -*-
"""Put an empty line above and below each chapter title.

The titles come from title_classifier, which 换行修复 uses too. This tool
spaces only the CHAPTER kind: a line numbered as a chapter (第一章, 第3回,
卷二, 二十章, Chapter 12 and the like) or named as one (楔子, 序章, 后记,
Prologue and the like), with nothing after it on the line but its name, and
with the name on the next line when the number stands alone. Numbered
headings such as "2024 大事记" (the NUMBERED kind)
count only when asked for, since in a novel such lines are more often list
items. A title with body text after it on the same line, a bare number
(unless such numbers are the book's chapters: 01, 02, 03 or 一, 二, 三), a structural line such as "作者：张三", and a chapter number that breaks the
sequence ("第九章" between 第三章 and 第四章) get no empty lines: this tool
only adds lines, so it can't split a line, and a wrong title would fill the
book with blank lines. Existing empty lines are kept and never doubled, and
nothing is added above the first line or below the last.
"""

from __future__ import annotations

from typing import NamedTuple

from text_io import suffixed_path
from title_classifier import (
    CHAPTER,
    NUMBERED,
    OUT_OF_SEQUENCE,
    classify,
    title_name_separator,
)


class SpacingResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    titles: list  # (line number from 1, line) for each chapter title.
    added: int  # Empty lines added.
    # (line number from 1, line) for each chapter title left as body text
    # because its number breaks the sequence: a mention in the body.
    out_of_sequence: list


def is_blank(line: str) -> bool:
    return not line.strip()


def spaced_kinds(numbered: bool = False) -> set:
    """The title kinds this tool spaces; numbered adds headings like "2024 大事记"."""
    return {CHAPTER, NUMBERED} if numbered else {CHAPTER}


def _line_ending(line: str) -> str:
    return line[len(line.rstrip("\r\n")):]


def find_chapter_title_spans(lines: list, numbered: bool = False) -> tuple:
    """([(first, last) index of each title spaced], indexes out of sequence).

    A chapter number alone, such as "第一章", runs to its name on the next
    line, so the span covers both. numbered adds headings like "2024 大事记".
    """
    kinds = spaced_kinds(numbered)
    spans = []
    rejected = []
    for title in classify([line.rstrip("\r\n") for line in lines]):
        if title is None:
            continue
        if title.kind in kinds:
            spans.append((title.first, title.last))
        elif title.kind == OUT_OF_SEQUENCE:
            rejected.append(title.first)
    return spans, rejected


def find_chapter_titles(lines: list, numbered: bool = False) -> tuple:
    """(indexes of chapter title lines, indexes of titles out of sequence).

    The lines of each span from find_chapter_title_spans, so a chapter's name
    on the line after its number counts as a title line too.
    """
    spans, rejected = find_chapter_title_spans(lines, numbered)
    return [index for first, last in spans for index in range(first, last + 1)
            if not is_blank(lines[index])], rejected


def _title_text(lines: list, first: int, last: int) -> str:
    """A title as one line: "第一章" and "初见" read "第一章　初见"."""
    if first == last:
        return lines[first]
    number = lines[first].rstrip("\r\n")
    return number + title_name_separator(number) + lines[last].strip() + _line_ending(lines[last])


def add_title_spacing(lines: list, numbered: bool = False) -> SpacingResult:
    """lines keep their own line endings. An added empty line takes the
    ending used next to it. numbered is as for find_chapter_title_spans."""
    fallback = next((_line_ending(line) for line in lines if _line_ending(line)), "\n")
    spans, rejected = find_chapter_title_spans(lines, numbered)
    above = {first for first, _ in spans if first > 0 and not is_blank(lines[first - 1])}
    below = {
        last for _, last in spans if last < len(lines) - 1 and not is_blank(lines[last + 1])
    }
    result = []
    added = 0
    for index, line in enumerate(lines):
        # Two titles in a row share one empty line between them.
        if index in above and (index - 1) not in below:
            result.append(_line_ending(lines[index - 1]) or fallback)
            added += 1
        result.append(line)
        if index in below:
            result.append(_line_ending(line) or fallback)
            added += 1
    return SpacingResult(
        result,
        [(first + 1, _title_text(lines, first, last)) for first, last in spans],
        added,
        [(index + 1, lines[index]) for index in rejected],
    )


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, "_spaced")
