#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 标题缩进 tool of the 文本工具 window, for title_indent.py.

Run with ``uv run title_indent_gui.py`` to open the window at this tool.
Reading a file lists the chapter titles found with their indents, works out
the indent most of them use (which may be none) and shows every title with
that indent. Only title lines change; the text is written as UTF-8, other
lines unchanged. Nothing is written until Save is pressed, an existing output
file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys
import tkinter as tk

import customtkinter as ctk

import gui_panel
import title_indent as core
from gui_common import ACCENT, ACCENT_HOVER, BORDER, TEXT
from gui_panel import ToolPanel, clip_line, clip_rows, encoding_label
from text_io import split_lines, write_lines

TOOL = "title-indent"


def preview_summary(
    encoding: str,
    total: int,
    titles: int,
    indent: str = "",
    uses: int = 0,
    changed: int = 0,
    out_of_sequence: int = 0,
) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if out_of_sequence:
        summary += f"，{out_of_sequence} 个章节号不按顺序，当作正文"
    if not titles:
        return f"{summary}，没有找到章节标题"
    summary += f"，找到 {titles} 个章节标题"
    if not changed:
        return f"{summary}，缩进已一致（{core.describe_indent(indent)}），无需改动"
    return (
        f"{summary}，最常用的缩进：{core.describe_indent(indent)}（{uses} 个），"
        f"将统一 {changed} 个标题"
    )


def titles_text(titles: list, out_of_sequence: list = ()) -> str:
    """Each title with its line number and original indent, then the lines
    left as body text because their number breaks the sequence."""
    text = clip_rows(
        [
            f"{number}\t{core.describe_indent(core.leading_indent(line))}\t{clip_line(line).strip()}"
            for number, line in titles
        ]
    )
    if out_of_sequence:
        text += "\n\n章节号不按顺序、当作正文的行：\n" + clip_rows(
            [f"{number}\t{clip_line(line).strip()}" for number, line in out_of_sequence]
        )
    return text.lstrip("\n")


def changes_text(result: core.IndentResult) -> str:
    """Each title whose indent changes: line number, old → new indent, title."""
    if not result.changed_titles:
        return "没有要改的标题" if result.titles else ""
    new = core.describe_indent(result.indent)
    return clip_rows(
        [
            f"{number}\t{core.describe_indent(core.leading_indent(line))} → {new}"
            f"\t{clip_line(line).strip()}"
            for number, line in result.changed_titles
        ]
    )


def indent_titles(text: str, numbered: bool = False) -> tuple:
    """(line count, indent result) for a document's text."""
    lines = split_lines(text)
    return len(lines), core.standardize_title_indent(lines, numbered)


class Panel(ToolPanel):
    key = TOOL
    title = "标题缩进"
    description = "让所有章节标题的缩进一致，采用原文中最常用的缩进（可以是不缩进）"

    def build(self) -> None:
        self.result: core.IndentResult | None = None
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
        results.grid_columnconfigure(0, weight=1, uniform="panes")
        results.grid_columnconfigure(1, weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.titles_box = gui_panel.pane(
            results, self.fonts, "找到的章节标题（行号、原缩进、内容）", 0
        )
        self.open_lines_from(self.titles_box, gui_panel.line_of_listed)
        self.changes_box = gui_panel.pane(results, self.fonts, "要改的标题（行号、原缩进 → 新缩进、内容）", 1)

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
            lambda: indent_titles(document.text, numbered), "正在查找章节标题…", self._show_preview
        )

    def _show_preview(self, outcome) -> None:
        total, result = outcome
        self.result = result
        gui_panel.set_text(self.titles_box, titles_text(result.titles, result.out_of_sequence))
        gui_panel.set_text(self.changes_box, changes_text(result))
        self.show_summary(
            preview_summary(
                self.document.encoding,
                total,
                len(result.titles),
                result.indent,
                result.uses,
                result.changed,
                len(result.out_of_sequence),
            )
        )
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not result.changed:
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.lines)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: core.IndentResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(
            f"已保存：{path}（{result.changed} 个标题的缩进改为："
            f"{core.describe_indent(result.indent)}）",
            path,
            replaced,
        )

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.titles_box, "")
        gui_panel.set_text(self.changes_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and self.result.changed and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"统一 {self.result.changed} 个标题并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
