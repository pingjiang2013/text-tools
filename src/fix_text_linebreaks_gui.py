#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 换行修复 tool of the 文本工具 window, for fix_text_linebreaks.py.

Run with ``uv run fix_text_linebreaks_gui.py`` to open the window at this tool.
Reading a file lists only what changes: the lines as they are now, and beside
them the lines they become. The summary names any chapter number left in the
body because it breaks the sequence. Nothing is written until Save is pressed,
an existing output file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys
from typing import NamedTuple

import fix_text_linebreaks as core
import gui_panel
from gui_panel import (
    PREVIEW_LINES,
    PreviewPanel,
    clip_line,
    encoding_label,
    line_of_listed,
    listed,
    set_text,
)
from text_io import translated_lines

TOOL = "linebreaks"


# How many chapter numbers left in the body the summary names.
SHOWN_SEQUENCE_NOTES = 3


def preview_summary(
    encoding: str, input_lines: int, output_lines: int, changes: int, left_in_body: list = ()
) -> str:
    """left_in_body holds (line number, text) for chapter numbers out of sequence."""
    summary = f"将修改 {changes} 处" if changes else "没有需要修改的行"
    summary += f"。编码 {encoding_label(encoding)}，{input_lines} 行 → {output_lines} 行"
    if left_in_body:
        named = "、".join(
            f"第 {number} 行“{clip_line(text)}”"
            for number, text in left_in_body[:SHOWN_SEQUENCE_NOTES]
        )
        more = len(left_in_body) - SHOWN_SEQUENCE_NOTES
        summary += f"。{len(left_in_body)} 个章节号不按顺序，留在正文：{named}"
        if more > 0:
            summary += f" 等，另有 {more} 个"
    return summary


class Repair(NamedTuple):
    lines: list
    fixed: list
    left_in_body: list  # (line number from 1, text) for each chapter number.
    changes: list  # The core.LineGroups that differ from their input lines.


def repair(text: str, simple: bool = False) -> Repair:
    """Repair text as fix_text_linebreaks.process_file does."""
    lines = translated_lines(text)
    groups = core.fix_line_groups(lines, simple)
    fixed = [line for group in groups for line in group.output]
    return Repair(
        lines, fixed, core.chapters_left_in_body(lines), core.changed_groups(lines, groups)
    )


def changes_texts(lines: list, changes: list) -> tuple:
    """The text of the two panes: the changes before and after.

    Each row is "line number, text", and a blank row parts one change from the
    next. A repaired line has the number of the first line it came from. Both
    panes stop at the same change, once PREVIEW_LINES lines are listed.
    """
    before = []
    after = []
    shown = 0
    for change in changes:
        if shown >= PREVIEW_LINES:
            break
        old = lines[change.first : change.last + 1]
        shown += len(old)
        rows = [
            listed(number, line)
            for number, line in enumerate(old[:PREVIEW_LINES], change.first + 1)
        ]
        if len(old) > PREVIEW_LINES:
            rows.append(f"…… 这一处共 {len(old)} 行")
        before.append("\n".join(rows))
        after.append("\n".join(listed(change.first + 1, line) for line in change.output))
    if len(before) < len(changes):
        note = f"…… 仅显示前 {len(before)} 处，共 {len(changes)} 处"
        before.append(note)
        after.append(note)
    return "\n\n".join(before), "\n\n".join(after)


class Panel(PreviewPanel):
    key = TOOL
    title = "换行修复"
    description = "把被硬换行拆开的段落接起来，章节标题保持独立"
    working = "正在修复换行…"
    simple = False  # Which of fix_text_linebreaks' two ways to join body lines.

    def default_output(self, input_path: str) -> str:
        return core.default_output_path(input_path, self.simple)

    def make(self, document) -> Repair:
        return repair(document.text, self.simple)

    def output_lines(self, result: Repair) -> list:
        return [line + "\n" for line in result.fixed]

    def build_results(self, results) -> None:
        self.original_box, self.fixed_box = self.text_boxes(
            results,
            ("将修改的行（行号和原内容）", line_of_listed),
            ("修复后（行号和新内容）", line_of_listed),
        )

    def fill_boxes(self, result: Repair) -> None:
        original, fixed = changes_texts(result.lines, result.changes)
        set_text(self.original_box, original)
        set_text(self.fixed_box, fixed)

    def summary(self, result: Repair) -> str:
        return preview_summary(
            self.document.encoding,
            len(result.lines),
            len(result.fixed),
            len(result.changes),
            result.left_in_body,
        )

    def save_text(self, result: Repair) -> str:
        return gui_panel.SAVE  # Even when nothing changes.

    def saved_note(self, result: Repair) -> str:
        return f"{len(result.fixed)} 行"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
