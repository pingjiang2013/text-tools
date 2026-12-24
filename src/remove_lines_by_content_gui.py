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
from typing import NamedTuple

import customtkinter as ctk

import gui_panel
import remove_lines_by_content as core
from gui_common import MUTED, entry, form_label
from gui_panel import (
    PreviewPanel,
    clip_rows,
    file_summary,
    line_of_listed,
    listed,
    set_text,
)
from text_io import write_lines

TOOL = "remove-lines"


class Removal(NamedTuple):
    keyword: str
    matches: list  # (line number from 1, line) for each line to remove.
    kept: int  # How many lines stay.


def clean_keyword(text: str) -> str:
    """Drop the line break that comes with a copied line, which would match nothing.

    Spaces stay: they can be what the user is looking for.
    """
    return text.strip("\r\n")


def find_lines(lines: list, keyword: str) -> Removal:
    matches = core.find_matching_lines(lines, keyword) if keyword else []
    return Removal(keyword, matches, len(lines) - len(matches))


def preview_summary(encoding: str, total: int, removed: int, keyword: str) -> str:
    summary = file_summary(encoding, total)
    if not keyword:
        return f"{summary}，请填写要删除的内容"
    if not removed:
        return f"{summary}，没有包含此内容的行"
    return f"{summary}，将删除 {removed} 行，保留 {total - removed} 行"


def preview_text(matches: list) -> str:
    """Show the matching lines with their line numbers, saying when some are left out."""
    return clip_rows([listed(number, line) for number, line in matches], "行")


class Panel(PreviewPanel):
    key = TOOL
    title = "按内容删行"
    description = "删除包含指定文字的整行"
    default_output = staticmethod(core.default_output_path)

    def build_form(self, form) -> None:
        self.keyword = tk.StringVar()
        form_label(form, self.fonts, "要删除的内容", 0)
        self.keyword_entry = entry(form, self.fonts, self.keyword)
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
        self.keyword.trace_add("write", lambda *_: self.refresh())

    def busy_widgets(self) -> list:
        return [*super().busy_widgets(), self.keyword_entry]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.keyword_entry.focus_set()

    def refresh(self) -> None:
        """Look for the lines at once: this runs for every key typed."""
        if self.document is None:
            return
        self.hide_continue()
        keyword = clean_keyword(self.keyword.get())
        self.show_preview(find_lines(self.document.lines, keyword), (keyword,))

    def write(self, path: str, document, result: Removal) -> None:
        kept, _ = core.remove_matching_lines(document.lines, result.keyword)
        write_lines(path, kept)

    def build_results(self, results) -> None:
        [self.preview_box] = self.text_boxes(
            results, ("将被删除的行（行号和内容）", line_of_listed)
        )

    def fill_boxes(self, result: Removal) -> None:
        set_text(self.preview_box, preview_text(result.matches))

    def summary(self, result: Removal) -> str:
        return preview_summary(
            self.document.encoding,
            len(self.document.lines),
            len(result.matches),
            result.keyword,
        )

    def save_text(self, result: Removal) -> str:
        return f"删除 {len(result.matches)} 行并保存" if result.matches else ""

    def saved_note(self, result: Removal) -> str:
        return f"删除 {len(result.matches)} 行，保留 {result.kept} 行"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
