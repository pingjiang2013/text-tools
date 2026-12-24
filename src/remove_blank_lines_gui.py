#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 删除空行 tool of the 文本工具 window.

Run with ``uv run remove_blank_lines_gui.py`` to open the window at this tool.
Reading a file lists each empty line with the lines above and below it, and
beside them the same lines without the empty ones. A line that holds only
whitespace, such as spaces, tabs or full-width spaces, counts as empty. The
other lines are written unchanged, with their own line endings, as UTF-8.
Nothing is written until Save is pressed, an existing output file needs
confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys
from typing import NamedTuple

import gui_panel
from gui_panel import (
    PREVIEW_LINES,
    PreviewPanel,
    file_summary,
    left_out,
    line_of_listed,
    listed,
    set_text,
)
from text_io import is_blank, split_lines, suffixed_path

TOOL = "remove-blank"
OUTPUT_SUFFIX = "_noblank"
UNCHANGED = "……"  # Stands for the lines between two places that change.


class BlankResult(NamedTuple):
    lines: list  # Every line of the input, each with its own line ending.
    kept: list  # The lines that aren't empty.

    @property
    def removed(self) -> int:
        return len(self.lines) - len(self.kept)


def remove_blank_lines(text: str) -> BlankResult:
    lines = split_lines(text)
    return BlankResult(lines, [line for line in lines if not is_blank(line)])


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def preview_summary(encoding: str, total: int, removed: int) -> str:
    summary = file_summary(encoding, total)
    if not removed:
        return f"{summary}，没有空行"
    return f"{summary}，将删除 {removed} 个空行，保留 {total - removed} 行"


def changes_texts(lines: list) -> tuple:
    """The text of the two panes: the places with empty lines, before and after.

    An empty line leaves nothing behind, so it is listed with the line above it
    and the line below it. Each row is "line number, text", with the number the
    line has in the file, so both panes show the same number for the same line.
    An empty line shows its number alone: Tk would give each full-width space in
    it a row of its own. Both panes stop at the same line, after the first
    PREVIEW_LINES empty ones.
    """
    empty = [index for index, line in enumerate(lines) if is_blank(line)]
    end = empty[PREVIEW_LINES] if len(empty) > PREVIEW_LINES else len(lines)
    shown = {
        near
        for index in empty[:PREVIEW_LINES]
        for near in (index - 1, index, index + 1)
        if 0 <= near < end
    }
    before, after = [], []
    for index in sorted(shown):
        if before and index - 1 not in shown:
            before.append(UNCHANGED)
            after.append(UNCHANGED)
        blank = is_blank(lines[index])
        row = listed(index + 1, "" if blank else lines[index])
        before.append(row)
        if not blank:
            after.append(row)
    note = left_out(len(empty), "个空行")
    return "\n".join(before) + note, "\n".join(after) + note


class Panel(PreviewPanel):
    key = TOOL
    title = "删除空行"
    description = "删除所有空行，只有空格或制表符的行也算空行，其他行不变"
    working = "正在查找空行…"
    default_output = staticmethod(default_output_path)

    def make(self, document) -> BlankResult:
        return remove_blank_lines(document.text)

    def output_lines(self, result: BlankResult) -> list:
        return result.kept

    def build_results(self, results) -> None:
        self.original_box, self.kept_box = self.text_boxes(
            results,
            ("空行及其上下行（行号和内容）", line_of_listed),
            ("删除空行后（行号和内容）", line_of_listed),
        )

    def fill_boxes(self, result: BlankResult) -> None:
        before, after = changes_texts(result.lines)
        set_text(self.original_box, before)
        set_text(self.kept_box, after)

    def summary(self, result: BlankResult) -> str:
        return preview_summary(self.document.encoding, len(result.lines), result.removed)

    def save_text(self, result: BlankResult) -> str:
        return f"删除 {result.removed} 个空行并保存" if result.removed else ""

    def saved_note(self, result: BlankResult) -> str:
        return f"删除 {result.removed} 个空行，保留 {len(result.kept)} 行"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
