#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 标题前后空行 tool of the 文本工具 window, for title_spacing.py.

Run with ``uv run title_spacing_gui.py`` to open the window at this tool.
Reading a file lists the chapter titles found, each with the lines above and
below it, and beside them the same lines with the empty ones to add. Lines
already empty are not doubled. The text is written as UTF-8, other lines
unchanged. Nothing is written until Save is pressed, an existing output file
needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys

import gui_panel
import title_spacing as core
from gui_panel import (
    OUT_OF_SEQUENCE,
    PREVIEW_LINES,
    UNCHANGED,
    TitlesPanel,
    file_summary,
    left_out,
    line_of_listed,
    list_text,
    listed,
    listed_titles,
    set_text,
)
from text_io import is_blank

TOOL = "title-spacing"
ADDED = "+\t"  # An added empty line, where other rows have a line number.


def preview_summary(
    encoding: str, total: int, titles: int, added: int, out_of_sequence: int = 0
) -> str:
    summary = file_summary(encoding, total, out_of_sequence)
    if not titles:
        return f"{summary}，没有找到章节标题"
    if not added:
        return f"{summary}，找到 {titles} 个章节标题，前后都已有空行"
    return f"{summary}，找到 {titles} 个章节标题，将添加 {added} 个空行"


def changes_texts(lines: list, result: core.SpacingResult) -> tuple:
    """The text of the two panes: the titles, before and after spacing.

    Each title is listed with the line above it and the line below it. Rows are
    "line number, text", with the number the line has in the file. An added
    empty line is an ADDED row on the right and a row left empty on the left, so
    that both panes have the same line on the same row. A line of the file that
    is empty shows its number alone.
    """
    shown = {
        near
        for first, last in result.spans[:PREVIEW_LINES]
        for near in range(first - 1, last + 2)
        if 0 <= near < len(lines)
    }
    before, after = [], []
    for index in sorted(shown):
        if before and index - 1 not in shown:
            before.append(UNCHANGED)
            after.append(UNCHANGED)
        if index in result.gaps:
            before.append("")
            after.append(ADDED)
        row = listed(index + 1, "" if is_blank(lines[index]) else lines[index])
        before.append(row)
        after.append(row)
    note = left_out(len(result.spans), "个章节标题")
    rejected = list_text([], (OUT_OF_SEQUENCE, listed_titles(result.out_of_sequence)))
    if rejected:
        note += f"\n\n{rejected}" if before else rejected
    return "\n".join(before) + note, "\n".join(after) + note


class Panel(TitlesPanel):
    key = TOOL
    title = "标题前后空行"
    description = "在每个章节标题的上方和下方各加一个空行，已有的空行不会重复"
    default_output = staticmethod(core.default_output_path)

    def make(self, document, numbered: bool) -> core.SpacingResult:
        return core.add_title_spacing(document.lines, numbered)

    def build_results(self, results) -> None:
        self.titles_box, self.spaced_box = self.text_boxes(
            results,
            ("章节标题及其上下行（行号和内容）", line_of_listed),
            ("添加空行后（+ 是添加的空行）", line_of_listed),
        )

    def fill_boxes(self, result: core.SpacingResult) -> None:
        before, after = changes_texts(self.document.lines, result)
        set_text(self.titles_box, before)
        set_text(self.spaced_box, after)

    def summary(self, result: core.SpacingResult) -> str:
        return preview_summary(
            self.document.encoding,
            len(self.document.lines),
            len(result.titles),
            result.added,
            len(result.out_of_sequence),
        )

    def save_text(self, result: core.SpacingResult) -> str:
        return f"添加 {result.added} 个空行并保存" if result.added else ""

    def saved_note(self, result: core.SpacingResult) -> str:
        return f"{len(result.titles)} 个章节标题，添加 {result.added} 个空行"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
