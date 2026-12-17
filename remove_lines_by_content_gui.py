#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 按内容删行 tool of the 文本工具 window, for remove_lines_by_content.py.

Run with ``uv run remove_lines_by_content_gui.py`` to open the window at this
tool. Typing the text to look for lists the lines that would be removed.
Nothing is written until Save is pressed, an existing output file needs
confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys
import tkinter as tk

import customtkinter as ctk

import gui_panel
import remove_lines_by_content as core
from gui_common import MUTED
from gui_panel import (
    PREVIEW_LINES,
    ToolPanel,
    clip_line,
    encoding_label,
    quietly,
)
from text_io import split_lines

TOOL = "remove-lines"


def clean_keyword(text: str) -> str:
    """Drop the line break that comes with a copied line, which would match nothing.

    Spaces stay: they can be what the user is looking for.
    """
    return text.strip("\r\n")


def preview_summary(encoding: str, total: int, removed: int, keyword: str) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if not keyword:
        return f"{summary}，请填写要删除的内容"
    if not removed:
        return f"{summary}，没有包含此内容的行"
    return f"{summary}，将删除 {removed} 行，保留 {total - removed} 行"


def preview_text(matches: list) -> str:
    """Show the matching lines with their line numbers, saying when some are left out."""
    text = "\n".join(
        f"{number}\t{clip_line(line)}" for number, line in matches[:PREVIEW_LINES]
    )
    if len(matches) > PREVIEW_LINES:
        text += f"\n\n…… 仅显示前 {PREVIEW_LINES} 行，共 {len(matches)} 行"
    return text


class Panel(ToolPanel):
    key = TOOL
    title = "按内容删行"
    description = "删除包含指定文字的整行"

    def build(self) -> None:
        self.lines = None
        self.matches: list = []
        self.keyword = tk.StringVar()

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        gui_panel.form_label(form, self.fonts, "要删除的内容", 0)
        self.keyword_entry = gui_panel.entry(form, self.fonts, self.keyword)
        self.keyword_entry.grid(
            row=0, column=1, columnspan=2, sticky="ew", padx=(0, 14), pady=(14, 2)
        )
        ctk.CTkLabel(
            form,
            text="包含这段文字的整行都会被删除，区分大小写",
            font=self.fonts.body,
            text_color=MUTED,
        ).grid(row=1, column=1, columnspan=2, sticky="w", pady=(0, 4))
        self.output_row(form, 2)
        form.grid_rowconfigure(3, minsize=8)

        results = self.results_card(1)
        results.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            results,
            text="将被删除的行（行号和内容）",
            font=self.fonts.body,
            text_color=MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=14)
        self.preview_box = gui_panel.textbox(results, self.fonts)
        self.preview_box.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.open_lines_from(self.preview_box, gui_panel.line_of_listed)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")

        self.keyword.trace_add("write", lambda *_: self.refresh())

    def busy_widgets(self) -> list:
        return [self.keyword_entry, self.output_entry, self.output_button]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.hide_continue()
        self.fill_output(document.path, core.default_output_path(document.path))
        self.lines = split_lines(document.text)
        self.refresh()
        self.keyword_entry.focus_set()

    def refresh(self) -> None:
        if self.lines is None:
            return
        keyword = clean_keyword(self.keyword.get())
        self.matches = core.find_matching_lines(self.lines, keyword) if keyword else []
        gui_panel.set_text(self.preview_box, preview_text(self.matches))
        self.show_summary(
            preview_summary(self.document.encoding, len(self.lines), len(self.matches), keyword)
        )
        self.update_action()

    def save(self) -> None:
        keyword = clean_keyword(self.keyword.get())
        if self.app.busy or not self.matches or not keyword:
            return
        path = self.output_target()
        if path is None:
            return
        document = self.document

        def work():
            with quietly():
                return core.process_file(
                    document.path, keyword, path, encoding=document.encoding
                )

        self.app.run(work, "正在保存…", self._saved)

    def _saved(self, result) -> None:
        self.show_saved(
            f"已保存：{result.output_path}（删除 {result.removed} 行，保留 {result.kept} 行）",
            result.output_path,
            result.replaced,
        )

    def clear(self) -> None:
        self.lines = None
        self.matches = []
        gui_panel.set_text(self.preview_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.matches and not self.app.busy:
            gui_panel.set_primary(self.main_button, True, f"删除 {len(self.matches)} 行并保存")
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
