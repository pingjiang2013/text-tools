#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 全角转半角 tool of the 文本工具 window.

Run with ``uv run fullwidth_to_halfwidth_gui.py`` to open the window at this
tool. Reading a file lists each line that would change, as it is now, and
beside it the same lines with their full-width digits and Latin letters (０-９,
Ａ-Ｚ, ａ-ｚ) made half-width (0-9, A-Z, a-z). Everything else, including
full-width punctuation, the full-width space and line endings, stays as it was,
and the result is written as UTF-8. Nothing is written until Save is pressed,
an existing output file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys
from typing import NamedTuple

import gui_panel
from gui_panel import (
    PreviewPanel,
    clip_rows,
    file_summary,
    line_of_listed,
    listed,
    set_text,
)
from text_io import split_lines, suffixed_path

TOOL = "fullwidth"
OUTPUT_SUFFIX = "_halfwidth"
# Full-width forms sit 0xFEE0 above their ASCII counterparts.
FULLWIDTH_OFFSET = 0xFEE0
HALFWIDTH_TABLE = {
    code + FULLWIDTH_OFFSET: code
    for first, last in (("0", "9"), ("A", "Z"), ("a", "z"))
    for code in range(ord(first), ord(last) + 1)
}


class HalfwidthResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    # (line number from 1, line as it was, line as it will be) for each line
    # that changes.
    changes: list
    count: int  # Characters converted.


def to_halfwidth(text: str) -> tuple:
    """(text with half-width digits and letters, characters converted)."""
    converted = text.translate(HALFWIDTH_TABLE)
    count = sum(1 for char in text if ord(char) in HALFWIDTH_TABLE)
    return converted, count


def convert(text: str) -> HalfwidthResult:
    converted, count = to_halfwidth(text)
    lines = split_lines(converted)
    changes = [
        (number, old, new)
        for number, (old, new) in enumerate(zip(split_lines(text), lines), 1)
        if old != new
    ]
    return HalfwidthResult(lines, changes, count)


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def preview_summary(encoding: str, total: int, count: int) -> str:
    summary = file_summary(encoding, total)
    if not count:
        return f"{summary}，没有全角数字或字母"
    return f"{summary}，将转换 {count} 个全角数字或字母"


def changes_text(result: HalfwidthResult, after: bool = False) -> str:
    """Each line to change as "line number, text", before the change or, with
    after, after it.

    The two panes show the same rows in the same order, so each row of 转换后
    is the row of the left pane once converted.
    """
    return clip_rows(
        [listed(number, new if after else old) for number, old, new in result.changes], "行"
    )


class Panel(PreviewPanel):
    key = TOOL
    title = "全角转半角"
    description = "把全角数字和英文字母转换为半角，标点、全角空格和换行不变"
    working = "正在查找全角数字和字母…"
    default_output = staticmethod(default_output_path)

    def make(self, document) -> HalfwidthResult:
        return convert(document.text)

    def build_results(self, results) -> None:
        self.original_box, self.converted_box = self.text_boxes(
            results,
            ("将修改的行（行号和原内容）", line_of_listed),
            ("转换后（行号和新内容）", line_of_listed),
        )

    def fill_boxes(self, result: HalfwidthResult) -> None:
        set_text(self.original_box, changes_text(result))
        set_text(self.converted_box, changes_text(result, after=True))

    def summary(self, result: HalfwidthResult) -> str:
        return preview_summary(self.document.encoding, len(result.lines), result.count)

    def save_text(self, result: HalfwidthResult) -> str:
        return f"转换 {result.count} 个字符并保存" if result.count else ""

    def saved_note(self, result: HalfwidthResult) -> str:
        return f"转换 {result.count} 个字符"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
