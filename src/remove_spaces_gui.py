#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 删除半角空格 tool of the 文本工具 window.

Run with ``uv run remove_spaces_gui.py`` to open the window at this tool.
Reading a file lists each line that would change, as it is now, and beside it
the same lines as they would be, each list followed by the title lines, which
stay as they are. The half-width spaces (U+0020) go from the body, except those
between English words or numbers, as in "Hello, world" or "iPhone 15". A body
line indented with half-width spaces, however many, starts with two full-width
spaces instead. Titles come from title_classifier, as in 换行修复; when body
text follows a title on its line, only that text loses its spaces. Full-width
spaces, tabs and line endings stay. The result is written as UTF-8. Nothing is
written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from typing import NamedTuple

import gui_panel
from gui_panel import (
    OUT_OF_SEQUENCE,
    PreviewPanel,
    file_summary,
    line_of_listed,
    list_text,
    listed,
    listed_titles,
    set_text,
)
from text_io import is_blank, split_lines, suffixed_path
from text_title_helpers import PARAGRAPH_INDENT, leading_indent
from title_classifier import find_titles

TOOL = "remove-spaces"
OUTPUT_SUFFIX = "_nospace"
SPACE = " "


class SpacesResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    # (line number from 1, line as it was, line as it will be) for each line
    # that changes.
    changes: list
    titles: list  # (line number from 1, line as it was) for each title line.
    count: int  # Half-width spaces removed, apart from those in indents.
    indents: int  # Body lines whose half-width indent became PARAGRAPH_INDENT.
    # (line number from 1, line) for each chapter number treated as body text
    # because it breaks the sequence.
    out_of_sequence: list


def body_start(line: str, body: str) -> int:
    """Where the body text after a title starts in its line.

    body is the classifier's copy, whose spacing can differ from the line's,
    so its other characters are counted back from the line's end.
    """
    left = len("".join(body.split()))
    start = len(line)
    while left and start:
        start -= 1
        left -= not line[start].isspace()
    return start


def ends_word(chars) -> bool:
    """Whether the nearest letter or digit in chars is an English one.

    chars run away from a space. Punctuation and more spaces between the two
    are passed over, but not full-width punctuation, which needs no space.
    """
    for char in chars:
        if unicodedata.east_asian_width(char) in ("W", "F", "H"):
            return False
        if char.isalnum():
            return True
        if char != SPACE and unicodedata.category(char)[0] not in "PSM":
            return False
    return False


def strip_spaces(text: str) -> str:
    """text without its half-width spaces, except between English words."""

    def replacement(match):
        before = (text[i] for i in range(match.start() - 1, -1, -1))
        after = (text[i] for i in range(match.end(), len(text)))
        return match.group() if ends_word(before) and ends_word(after) else ""

    return re.sub(f"{SPACE}+", replacement, text)


def has_spaces_in_indent(line: str) -> bool:
    """Whether a line with text on it is indented with any half-width space."""
    return not is_blank(line) and SPACE in leading_indent(line)


def remove_spaces(text: str) -> SpacesResult:
    lines = split_lines(text)
    found, rejected = find_titles(lines)
    kept = {}  # Index of each title line: how much of its start stays as it is.
    titles = []
    for title in found:
        for index in range(title.first, title.last + 1):
            kept[index] = len(lines[index])
            if not is_blank(lines[index]):
                titles.append((index + 1, lines[index]))
        if title.body:
            kept[title.first] = body_start(lines[title.first], title.body)

    new_lines = []
    changes = []
    count = indents = 0
    for index, line in enumerate(lines):
        start = kept.get(index, 0)
        if index not in kept and has_spaces_in_indent(line):
            # The whole indent goes, so that a mixed one doesn't end up wider.
            line = PARAGRAPH_INDENT + line[len(leading_indent(line)):]
            indents += 1
        new = line[:start] + strip_spaces(line[start:])
        count += len(line) - len(new)
        new_lines.append(new)
        if new != lines[index]:
            changes.append((index + 1, lines[index], new))
    return SpacesResult(
        new_lines,
        changes,
        titles,
        count,
        indents,
        [(index + 1, lines[index]) for index in rejected],
    )


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def preview_summary(
    encoding: str,
    total: int,
    titles: int,
    count: int,
    indents: int = 0,
    out_of_sequence: int = 0,
) -> str:
    summary = file_summary(encoding, total, out_of_sequence)
    if titles:
        summary += f"，保留 {titles} 个标题行"
    if not count and not indents:
        return f"{summary}，正文没有要删除的半角空格"
    if indents:
        summary += f"，将把 {indents} 行的行首空格改为两个全角空格"
    if count:
        summary += f"，将删除正文中的 {count} 个半角空格"
    return summary


def changes_text(result: SpacesResult, after: bool = False) -> str:
    """Each line to change as "line number, text", before the change or, with
    after, after it; then the title lines and the chapter numbers out of
    sequence, both left as they are.

    The two panes show the same rows in the same order, so each row of 处理后
    is the row of the left pane once processed. A line keeps its indent, since
    the indent may be what changes.
    """
    return list_text(
        [listed(number, new if after else old) for number, old, new in result.changes],
        ("标题（保持不变）", listed_titles(result.titles)),
        (OUT_OF_SEQUENCE, listed_titles(result.out_of_sequence)),
    )


def saved_changes(result: SpacesResult) -> str:
    parts = []
    if result.indents:
        parts.append(f"调整了 {result.indents} 行的行首空格")
    if result.count:
        parts.append(f"删除了 {result.count} 个半角空格")
    return "，".join(parts)


class Panel(PreviewPanel):
    key = TOOL
    title = "删除半角空格"
    description = "删除正文中的半角空格，保留英文单词之间的；行首的改为两个全角空格，标题不变"
    working = "正在查找标题和空格…"
    default_output = staticmethod(default_output_path)
    saved_note = staticmethod(saved_changes)

    def make(self, document) -> SpacesResult:
        return remove_spaces(document.text)

    def build_results(self, results) -> None:
        self.changes_box, self.result_box = self.text_boxes(
            results,
            ("将修改的行（行号和原内容）", line_of_listed),
            ("处理后（行号和新内容）", line_of_listed),
        )

    def fill_boxes(self, result: SpacesResult) -> None:
        set_text(self.changes_box, changes_text(result))
        set_text(self.result_box, changes_text(result, after=True))

    def summary(self, result: SpacesResult) -> str:
        return preview_summary(
            self.document.encoding,
            len(result.lines),
            len(result.titles),
            result.count,
            result.indents,
            len(result.out_of_sequence),
        )

    def save_text(self, result: SpacesResult) -> str:
        return "删除空格并保存" if result.changes else ""


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
