#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 按章节拆分 tool of the 文本工具 window, for split_chapters.py.

Run with ``uv run split_chapters_gui.py`` to open the window at this tool.
Reading a file lists the files it would be split into, each with the line it
starts at, then the chapter numbers left in the body because they break the
sequence. The chapters per file and whether numbered headings count can be
changed. Nothing is written until Save is pressed, files already in the output
folder are only replaced after confirming, and the input file is never
modified.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog

import customtkinter as ctk

import gui_panel
import split_chapters as core
from gui_common import SUCCESS, TEXT, entry, form_label
from gui_panel import (
    PreviewPanel,
    checkbox,
    check_input,
    file_summary,
    line_of_listed,
    list_text,
    listed_titles,
    set_text,
    typed_path,
)
from util_common import FormError

TOOL = "split-chapters"


def check_output_dir(input_path: str, output_dir: str) -> str:
    """The folder to write into. A bare name goes next to the input file."""
    check_input(input_path)
    path = typed_path(os.path.dirname(input_path), output_dir, "请选择输出文件夹")
    core.check_output_dir(path)
    return path


def parse_per_file(text: str) -> int:
    try:
        number = int(text.strip())
    except ValueError:
        raise FormError("每个文件的章数要填一个正整数") from None
    if number < 1:
        raise FormError("每个文件的章数要填一个正整数")
    return number


def preview_summary(encoding: str, total: int, result: core.SplitResult) -> str:
    summary = file_summary(encoding, total)
    if not result.parts:
        return f"{summary}，没有找到章节标题，无法拆分"
    return f"{summary}，找到 {result.chapters} 个章节，将拆分为 {len(result.parts)} 个文件"


def files_text(lines: list, result: core.SplitResult) -> str:
    """Each file: the line it starts at, numbered from 1, and its name; then
    the chapter numbers left in the body."""
    return list_text(
        [f"{part.start + 1}\t{name}" for part, name in zip(result.parts, result.names)],
        (
            "章节号不按顺序、没有拆分的行",
            listed_titles([(index + 1, lines[index]) for index in result.out_of_sequence]),
        ),
    )


class Panel(PreviewPanel):
    key = TOOL
    title = "按章节拆分"
    description = "把一个文件按章节拆成多个文件，每个文件一章或几章"
    working = "正在查找章节…"
    default_output = staticmethod(core.default_output_dir)

    def build_form(self, form) -> None:
        self.output_row(form, 0, "输出文件夹", "浏览…")
        form_label(form, self.fonts, "每个文件", 1)
        options = ctk.CTkFrame(form, fg_color="transparent")
        options.grid(row=1, column=1, columnspan=2, sticky="w", pady=(6, 14))
        self.per_file = tk.StringVar(value="1")
        self.per_file_entry = entry(options, self.fonts, self.per_file, width=60)
        self.per_file_entry.pack(side="left")
        self.per_file_entry.bind("<Return>", lambda _event: self.refresh())
        self.per_file_entry.bind("<FocusOut>", lambda _event: self.refresh_if_changed())
        ctk.CTkLabel(options, text="章", font=self.fonts.body, text_color=TEXT).pack(
            side="left", padx=(6, 24)
        )
        self.numbered = tk.BooleanVar(value=False)
        self.numbered_box = checkbox(
            options, self.fonts, "编号行也算章节，如“2024 大事记”", self.numbered, self.refresh
        )
        self.numbered_box.pack(side="left")

    def ask_output(self, current: str) -> str:
        return filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            initialdir=current if os.path.isdir(current) else os.path.dirname(current) or None,
        )

    def busy_widgets(self) -> list:
        return [*super().busy_widgets(), self.per_file_entry, self.numbered_box]

    def options(self) -> tuple:
        return self.numbered.get(), parse_per_file(self.per_file.get())

    def refresh_if_changed(self) -> bool:
        """Make the preview again if it isn't the one for the number typed."""
        try:
            changed = self.options() != self.shown_options
        except FormError:
            changed = True
        if changed:
            self.refresh()
        return changed

    def make(self, document, numbered: bool, per_file: int) -> core.SplitResult:
        return core.split_parts(document.lines, numbered, per_file)

    def build_results(self, results) -> None:
        [self.files_box] = self.text_boxes(
            results, ("拆分出的文件（起始行号、文件名）", line_of_listed)
        )

    def fill_boxes(self, result: core.SplitResult) -> None:
        set_text(self.files_box, files_text(self.document.lines, result))

    def summary(self, result: core.SplitResult) -> str:
        return preview_summary(self.document.encoding, len(self.document.lines), result)

    def save_text(self, result: core.SplitResult) -> str:
        return f"拆分为 {len(result.parts)} 个文件并保存" if result.parts else ""

    def save(self) -> None:
        # Pressing the button doesn't take the focus from the entry, so a number
        # just typed is only applied here: show what it does before saving it.
        if not self.refresh_if_changed():
            super().save()

    def check_target(self) -> str:
        path = check_output_dir(self.document.path, self.output_path.get())
        core.check_names(self.document.path, path, self.result.names)
        return path

    def confirm_target(self, path: str) -> bool:
        existing = core.existing_names(path, self.result.names)
        return not existing or self.app.confirm_overwrite_files(path, len(existing))

    def write(self, path: str, document, result: core.SplitResult) -> None:
        core.write_parts(path, document.lines, result)

    def show_saved(self, path: str, document, result: core.SplitResult) -> None:
        # No 用结果继续: there is no one file to go on with.
        message = f"已保存到：{path}（{len(result.parts)} 个文件）"
        self.show_message(message, SUCCESS, document.replaced)


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
