#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 统一引号 tool of the 文本工具 window, for normalize_quotes.py.

Run with ``uv run normalize_quotes_gui.py`` to open the window at this tool.
Reading a file lists each line whose quotes change: straight double quotes
moved back from the start of a line, then every quote given one paired style,
“” ‘’ or, with the box ticked, 「」 『』. A second list shows the lines left
unchanged because their quotes can't be paired with confidence. Nothing is
written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import sys
import tkinter as tk

import gui_panel
import normalize_quotes as core
from gui_panel import (
    PreviewPanel,
    checkbox_row,
    file_summary,
    line_of_listed,
    list_text,
    listed,
    set_text,
)

TOOL = "quotes"


def preview_summary(encoding: str, total: int, result: core.Normalized) -> str:
    summary = file_summary(encoding, total)
    if result.moved:
        summary += f"，将移回 {len(result.moved)} 处引号"
    if result.changed:
        summary += f"，将统一 {result.changed} 个引号"
    if not (result.moved or result.changed):
        summary += "，没有需要统一的引号"
    if result.unresolved:
        summary += f"，{len(result.unresolved)} 行无法确定、保持原样"
    return summary


def touched_lines(result: core.Normalized) -> list:
    """Indexes of the lines that change, in order."""
    touched = set(result.changed_lines)
    for index in result.moved:
        touched.update((index - 1, index))
    return sorted(touched)


def lines_text(result: core.Normalized, indexes: list) -> str:
    """Lines as they will be saved, numbered from 1."""
    return list_text([listed(index + 1, result.lines[index]) for index in indexes])


class Panel(PreviewPanel):
    key = TOOL
    title = "统一引号"
    description = "把各种引号统一为成对的“” ‘’ 或「」『』，并把误放在行首的英文双引号移回上一行"
    working = "正在查找引号…"
    default_output = staticmethod(core.default_output_path)

    def build_form(self, form) -> None:
        self.output_row(form, 0)
        self.corner = tk.BooleanVar(value=False)
        self.corner_box = checkbox_row(
            form, self.fonts, "使用直角引号「」『』", self.corner, 1, self.refresh
        )

    def busy_widgets(self) -> list:
        return [*super().busy_widgets(), self.corner_box]

    def options(self) -> tuple:
        return ("corner" if self.corner.get() else "curly",)

    def make(self, document, style: str) -> core.Normalized:
        return core.normalize_quotes(document.lines, style)

    def build_results(self, results) -> None:
        self.changes_box, self.unresolved_box = self.text_boxes(
            results,
            ("要改的行（行号、修改后的内容）", line_of_listed),
            ("无法确定、保持原样的行（行号、内容）", line_of_listed),
        )

    def fill_boxes(self, result: core.Normalized) -> None:
        set_text(self.changes_box, lines_text(result, touched_lines(result)))
        set_text(self.unresolved_box, lines_text(result, result.unresolved))

    def summary(self, result: core.Normalized) -> str:
        return preview_summary(self.document.encoding, len(self.document.lines), result)

    def save_text(self, result: core.Normalized) -> str:
        touched = len(touched_lines(result))
        return f"修改 {touched} 行并保存" if touched else ""

    def saved_note(self, result: core.Normalized) -> str:
        note = f"移回 {len(result.moved)} 处，统一 {result.changed} 个引号"
        if result.unresolved:
            note += f"，{len(result.unresolved)} 行保持原样"
        return note


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
