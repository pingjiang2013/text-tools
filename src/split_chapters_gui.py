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
from gui_common import (
    ACCENT,
    ACCENT_HOVER,
    BORDER,
    MUTED,
    SUCCESS,
    TEXT,
    WARNING,
    FormError,
    entry,
    form_label,
)
from gui_panel import ToolPanel, clip_line, clip_rows, encoding_label, replaced_warning
from text_io import split_lines

TOOL = "split-chapters"


def check_output_dir(input_path: str, output_dir: str) -> str:
    """The folder to write into. A bare name goes next to the input file."""
    gui_panel.check_input(input_path)
    if not output_dir.strip():
        raise FormError("请选择输出文件夹")
    path = os.path.join(os.path.dirname(input_path), output_dir.strip())
    if os.path.exists(path) and not os.path.isdir(path):
        raise FormError("输出路径是文件，请填写文件夹")
    if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
        raise FormError("输出文件夹所在的文件夹不存在")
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
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if not result.parts:
        return f"{summary}，没有找到章节标题，无法拆分"
    return f"{summary}，找到 {result.chapters} 个章节，将拆分为 {len(result.parts)} 个文件"


def files_text(lines: list, result: core.SplitResult) -> str:
    """Each file: the line it starts at, numbered from 1, and its name; then
    the chapter numbers left in the body."""
    text = clip_rows([f"{part.start + 1}\t{name}" for part, name in zip(result.parts, result.names)])
    if result.out_of_sequence:
        text += "\n\n章节号不按顺序、没有拆分的行：\n" + clip_rows(
            [f"{index + 1}\t{clip_line(lines[index]).strip()}" for index in result.out_of_sequence]
        )
    return text.lstrip("\n")


def split_text(text: str, numbered: bool = False, per_file: int = 1) -> tuple:
    """(lines, result) for a document's text."""
    lines = split_lines(text)
    return lines, core.split_parts(lines, numbered, per_file)


class Panel(ToolPanel):
    key = TOOL
    title = "按章节拆分"
    description = "把一个文件按章节拆成多个文件，每个文件一章或几章"

    def build(self) -> None:
        self.lines: list | None = None
        self.result: core.SplitResult | None = None
        self.numbered = tk.BooleanVar(value=False)
        self.per_file = tk.StringVar(value="1")

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_path = ctk.StringVar()
        self.output_entry, self.output_button = gui_panel.path_row(
            form, self.fonts, "输出文件夹", self.output_path, "浏览…", self.browse_output, 0
        )
        form_label(form, self.fonts, "每个文件", 1)
        options = ctk.CTkFrame(form, fg_color="transparent")
        options.grid(row=1, column=1, columnspan=2, sticky="w", pady=(6, 14))
        self.per_file_entry = entry(options, self.fonts, self.per_file, width=60)
        self.per_file_entry.pack(side="left")
        self.per_file_entry.bind("<Return>", lambda _event: self.refresh())
        self.per_file_entry.bind("<FocusOut>", lambda _event: self.refresh_if_changed())
        ctk.CTkLabel(options, text="章", font=self.fonts.body, text_color=TEXT).pack(
            side="left", padx=(6, 24)
        )
        self.numbered_box = ctk.CTkCheckBox(
            options,
            text="编号行也算章节，如“2024 大事记”",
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
        self.numbered_box.pack(side="left")

        results = self.results_card(1)
        results.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            results,
            text="拆分出的文件（起始行号、文件名）",
            font=self.fonts.body,
            text_color=MUTED,
            anchor="w",
        ).grid(row=1, column=0, sticky="ew", padx=14)
        self.files_box = gui_panel.textbox(results, self.fonts)
        self.files_box.grid(row=2, column=0, sticky="nsew", padx=14, pady=(0, 14))
        self.open_lines_from(self.files_box, gui_panel.line_of_listed)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")
        self.shown_per_file = 1

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button, self.per_file_entry, self.numbered_box]

    def browse_output(self) -> None:
        base = self.document.path if self.document else self.app.input_path.get()
        current = os.path.join(os.path.dirname(base), self.output_path.get().strip())
        chosen = filedialog.askdirectory(
            parent=self.winfo_toplevel(),
            initialdir=current if os.path.isdir(current) else os.path.dirname(current) or None,
        )
        if chosen:
            self.output_path.set(os.path.normpath(chosen))

    def show_document(self, document) -> None:
        super().show_document(document)
        self.fill_output(document.path, str(core.default_output_dir(document.path)))
        self.refresh()

    def refresh_if_changed(self) -> None:
        if self.per_file.get().strip() != str(self.shown_per_file):
            self.refresh()

    def refresh(self) -> None:
        document = self.document
        if document is None or self.app.busy:
            return
        try:
            per_file = parse_per_file(self.per_file.get())
        except FormError as error:
            self.clear()
            self.set_status(error.args[0], WARNING)
            return
        numbered = self.numbered.get()
        self.shown_per_file = per_file
        self.clear()
        self.hide_continue()
        self.compute(
            lambda: split_text(document.text, numbered, per_file), "正在查找章节…", self._show_preview
        )

    def _show_preview(self, outcome) -> None:
        self.lines, self.result = outcome
        gui_panel.set_text(self.files_box, files_text(self.lines, self.result))
        self.show_summary(preview_summary(self.document.encoding, len(self.lines), self.result))
        self.update_action()

    def output_dir_target(self) -> str | None:
        """The checked output folder, or None after showing why it can't be used."""
        try:
            path = check_output_dir(self.document.path, self.output_path.get())
        except FormError as error:
            self.set_status(error.args[0], WARNING)
            return None
        existing = core.existing_names(path, self.result.names)
        if existing and not self.app.confirm_overwrite_files(path, len(existing)):
            return None
        return path

    def save(self) -> None:
        lines, result = self.lines, self.result
        if self.app.busy or not result or not result.parts:
            return
        path = self.output_dir_target()
        if path is None:
            return
        self.app.run(lambda: core.write_parts(path, lines, result), "正在保存…",
                     lambda paths: self._saved(path, paths))

    def _saved(self, path: str, paths: list) -> None:
        message = f"已保存到：{path}（{len(paths)} 个文件）"
        replaced = self.document.replaced if self.document else 0
        if replaced:
            self.set_status(f"{message}。{replaced_warning(replaced)}", WARNING)
        else:
            self.set_status(message, SUCCESS)

    def clear(self) -> None:
        self.lines = None
        self.result = None
        gui_panel.set_text(self.files_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and self.result.parts and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"拆分为 {len(self.result.parts)} 个文件并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
