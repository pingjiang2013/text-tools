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

import customtkinter as ctk

import gui_panel
import normalize_quotes as core
from gui_common import ACCENT, ACCENT_HOVER, BORDER, TEXT
from gui_panel import ToolPanel, clip_line, clip_rows, encoding_label
from text_io import split_lines, write_lines

TOOL = "quotes"


def preview_summary(encoding: str, total: int, result: core.Normalized) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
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


def changes_text(result: core.Normalized) -> str:
    """Each line that changes, numbered from 1, as it will be saved."""
    return clip_rows(
        [f"{index + 1}\t{clip_line(result.lines[index])}" for index in touched_lines(result)]
    )


def unresolved_text(result: core.Normalized) -> str:
    """Each line left unchanged, numbered from 1."""
    return clip_rows(
        [f"{index + 1}\t{clip_line(result.lines[index])}" for index in result.unresolved]
    )


def normalize_text(text: str, style: str = core.DEFAULT_STYLE) -> tuple:
    """(line count, result) for a document's text."""
    lines = split_lines(text)
    return len(lines), core.normalize_quotes(lines, style)


class Panel(ToolPanel):
    key = TOOL
    title = "统一引号"
    description = "把各种引号统一为成对的“” ‘’ 或「」『』，并把误放在行首的英文双引号移回上一行"

    def build(self) -> None:
        self.result: core.Normalized | None = None
        self.corner = tk.BooleanVar(value=False)

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        self.corner_box = ctk.CTkCheckBox(
            form,
            text="使用直角引号「」『』",
            variable=self.corner,
            command=self.refresh,
            font=self.fonts.body,
            text_color=TEXT,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            border_color=BORDER,
            checkbox_width=20,
            checkbox_height=20,
            border_width=2,
        )
        self.corner_box.grid(row=1, column=1, columnspan=2, sticky="w", pady=(6, 14))

        results = self.results_card(1)
        results.grid_columnconfigure(0, weight=1, uniform="panes")
        results.grid_columnconfigure(1, weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.changes_box = gui_panel.pane(results, self.fonts, "要改的行（行号、修改后的内容）", 0)
        self.open_lines_from(self.changes_box, gui_panel.line_of_listed)
        self.unresolved_box = gui_panel.pane(
            results, self.fonts, "无法确定、保持原样的行（行号、内容）", 1
        )
        self.open_lines_from(self.unresolved_box, gui_panel.line_of_listed)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")

    def style(self) -> str:
        return "corner" if self.corner.get() else "curly"

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button, self.corner_box]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.fill_output(document.path, str(core.default_output_path(document.path)))
        self.refresh()

    def refresh(self) -> None:
        document = self.document
        if document is None or self.app.busy:
            return
        style = self.style()
        self.clear()
        self.hide_continue()
        self.compute(
            lambda: normalize_text(document.text, style), "正在查找引号…", self._show_preview
        )

    def _show_preview(self, outcome) -> None:
        total, result = outcome
        self.result = result
        gui_panel.set_text(self.changes_box, changes_text(result))
        gui_panel.set_text(self.unresolved_box, unresolved_text(result))
        self.show_summary(preview_summary(self.document.encoding, total, result))
        self.update_action()

    def has_changes(self) -> bool:
        return bool(self.result and (self.result.moved or self.result.changed))

    def save(self) -> None:
        result = self.result
        if self.app.busy or not self.has_changes():
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.lines)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: core.Normalized) -> None:
        replaced = self.document.replaced if self.document else 0
        message = f"已保存：{path}（移回 {len(result.moved)} 处，统一 {result.changed} 个引号"
        if result.unresolved:
            message += f"，{len(result.unresolved)} 行保持原样"
        self.show_saved(message + "）", path, replaced)

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.changes_box, "")
        gui_panel.set_text(self.unresolved_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.has_changes() and not self.app.busy:
            count = len(touched_lines(self.result))
            gui_panel.set_primary(self.main_button, True, f"修改 {count} 行并保存")
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
