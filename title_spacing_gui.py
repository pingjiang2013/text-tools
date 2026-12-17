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
Reading a file lists the chapter titles found and shows the text with an empty
line above and below each. Lines already empty are not doubled. The text is
written as UTF-8, other lines unchanged. Nothing is written until Save is
pressed, an existing output file needs confirming, and the input file is never
modified.
"""

from __future__ import annotations

import sys
import tkinter as tk

import customtkinter as ctk

import gui_panel
import title_spacing as core
from gui_common import ACCENT, ACCENT_HOVER, BORDER, TEXT
from gui_panel import ToolPanel, clip_lines, encoding_label, titles_text
from text_io import split_lines, write_lines

TOOL = "title-spacing"


def preview_summary(
    encoding: str, total: int, titles: int, added: int, out_of_sequence: int = 0
) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if out_of_sequence:
        summary += f"，{out_of_sequence} 个章节号不按顺序，当作正文"
    if not titles:
        return f"{summary}，没有找到章节标题"
    if not added:
        return f"{summary}，找到 {titles} 个章节标题，前后都已有空行"
    return f"{summary}，找到 {titles} 个章节标题，将添加 {added} 个空行"


def space_titles(text: str, numbered: bool = False) -> tuple:
    """(line count, spacing result) for a document's text."""
    lines = split_lines(text)
    return len(lines), core.add_title_spacing(lines, numbered)


class Panel(ToolPanel):
    key = TOOL
    title = "标题前后空行"
    description = "在每个章节标题的上方和下方各加一个空行，已有的空行不会重复"

    def build(self) -> None:
        self.result: core.SpacingResult | None = None
        self.numbered = tk.BooleanVar(value=False)

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        self.numbered_box = ctk.CTkCheckBox(
            form,
            text="编号行也算标题，如“2024 大事记”",
            variable=self.numbered,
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
        self.numbered_box.grid(row=1, column=1, columnspan=2, sticky="w", pady=(6, 14))

        results = self.results_card(1)
        results.grid_columnconfigure(0, weight=2, uniform="panes")
        results.grid_columnconfigure(1, weight=3, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.titles_box = gui_panel.pane(results, self.fonts, "找到的章节标题（行号和内容）", 0)
        self.open_lines_from(self.titles_box, gui_panel.line_of_listed)
        self.spaced_box = gui_panel.pane(results, self.fonts, "添加空行后", 1)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button, self.numbered_box]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.fill_output(document.path, core.default_output_path(document.path))
        self.refresh()

    def refresh(self) -> None:
        document = self.document
        if document is None or self.app.busy:
            return
        numbered = self.numbered.get()
        self.clear()
        self.hide_continue()
        self.compute(
            lambda: space_titles(document.text, numbered), "正在查找章节标题…", self._show_preview
        )

    def _show_preview(self, outcome) -> None:
        total, result = outcome
        self.result = result
        gui_panel.set_text(self.titles_box, titles_text(result.titles, result.out_of_sequence))
        gui_panel.set_text(self.spaced_box, clip_lines(result.lines))
        self.show_summary(
            preview_summary(
                self.document.encoding,
                total,
                len(result.titles),
                result.added,
                len(result.out_of_sequence),
            )
        )
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not result.added:
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.lines)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: core.SpacingResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(
            f"已保存：{path}（{len(result.titles)} 个章节标题，添加 {result.added} 个空行）",
            path,
            replaced,
        )

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.titles_box, "")
        gui_panel.set_text(self.spaced_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and self.result.added and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"添加 {self.result.added} 个空行并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
