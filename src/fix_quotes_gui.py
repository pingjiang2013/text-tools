#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 引号修复 tool of the 文本工具 window, for fix_quotes.py.

Run with ``uv run fix_quotes_gui.py`` to open the window at this tool. Reading
a file lists each place where a straight double quote at the start of a line is
moved back to the end of the line before. Nothing is written until Save is
pressed, an existing output file needs confirming, and the input file is never
modified.
"""

from __future__ import annotations

import sys

import customtkinter as ctk

import fix_quotes as core
import gui_panel
from gui_common import MUTED
from gui_panel import ToolPanel, clip_line, encoding_label, quietly
from text_io import split_lines

TOOL = "quotes"
PREVIEW_FIXES = 250  # Two lines each, like the other tools' 500-line previews.


def preview_summary(encoding: str, total: int, fixed: int) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if not fixed:
        return f"{summary}，没有需要修复的引号"
    return f"{summary}，将修复 {fixed} 处引号"


def preview_text(fixed_lines: list, moved: list) -> str:
    """Show each fix as the two lines it touched, numbered from 1, after fixing."""
    blocks = []
    for index in moved[:PREVIEW_FIXES]:
        blocks.append(
            f"{index}\t{clip_line(fixed_lines[index - 1])}\n"
            f"{index + 1}\t{clip_line(fixed_lines[index])}"
        )
    text = "\n\n".join(blocks)
    if len(moved) > PREVIEW_FIXES:
        text += f"\n\n…… 仅显示前 {PREVIEW_FIXES} 处，共 {len(moved)} 处"
    return text


def find_fixes(text: str) -> tuple:
    lines = split_lines(text)
    fixed, moved = core.fix_quotes_at(lines)
    return len(lines), fixed, moved


class Panel(ToolPanel):
    key = TOOL
    title = "引号修复"
    description = "把误放在下一行开头的英文双引号 \" 移回上一行末尾"

    def build(self) -> None:
        self.moved = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_rowconfigure(2, weight=1)
        ctk.CTkLabel(
            results,
            text="修复后的位置（行号和内容），只在上一行的引号没有配对时才移动",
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

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.clear()
        self.hide_continue()
        self.fill_output(document.path, str(core.default_output_path(document.path)))
        self.compute(lambda: find_fixes(document.text), "正在查找引号…", self._show_preview)

    def _show_preview(self, result) -> None:
        total, fixed_lines, moved = result
        self.moved = moved
        gui_panel.set_text(self.preview_box, preview_text(fixed_lines, moved))
        self.show_summary(preview_summary(self.document.encoding, total, len(moved)))
        self.update_action()

    def save(self) -> None:
        if self.app.busy or not self.moved:
            return
        path = self.output_target()
        if path is None:
            return
        document = self.document

        def work():
            with quietly():
                return core.process_file(document.path, path, encoding=document.encoding)

        self.app.run(work, "正在保存…", self._saved)

    def _saved(self, result) -> None:
        self.show_saved(
            f"已保存：{result.output_path}（修复 {result.fixed} 处引号）",
            str(result.output_path),
            result.replaced,
        )

    def clear(self) -> None:
        self.moved = None
        gui_panel.set_text(self.preview_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.moved and not self.app.busy:
            gui_panel.set_primary(self.main_button, True, f"修复 {len(self.moved)} 处并保存")
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
