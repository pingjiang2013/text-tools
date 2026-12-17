#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 汉字替换为大 tool of the 文本工具 window, for replace_chinese_chars.py.

Run with ``uv run replace_chinese_chars_gui.py`` to open the window at this
tool. Reading a file shows the original and replaced text side by side, with
chapter title lines left as they were. Nothing is written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import sys

import gui_panel
import replace_chinese_chars as core
from gui_panel import ToolPanel, clip_lines, encoding_label, quietly
from text_io import split_lines

TOOL = "replace-han"


def preview_summary(encoding: str, total: int, count: int, titles: int = 0) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if not titles:
        return f"{summary}，没有汉字" if not count else f"{summary}，将替换 {count} 个汉字"
    kept = f"保留 {titles} 个章节标题行"
    if not count:
        return f"{summary}，没有要替换的汉字，{kept}"
    return f"{summary}，将替换 {count} 个汉字，{kept}"


def replace(text: str) -> tuple:
    """(lines, replaced lines, characters replaced, title lines kept)."""
    replaced, count, titles = core.replace_outside_titles(text)
    return split_lines(text), split_lines(replaced), count, titles


class Panel(ToolPanel):
    key = TOOL
    title = "汉字替换为大"
    description = f"把每个汉字替换为“{core.REPLACEMENT}”，章节标题行、其他字符和换行不变"

    def build(self) -> None:
        self.count = 0

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.original_box = gui_panel.pane(results, self.fonts, "原文", 0)
        self.open_lines_from(self.original_box, gui_panel.line_of_original)
        self.replaced_box = gui_panel.pane(results, self.fonts, "替换后", 1)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.clear()
        self.hide_continue()
        self.fill_output(document.path, core.default_output_path(document.path))
        self.compute(lambda: replace(document.text), "正在查找汉字…", self._show_preview)

    def _show_preview(self, result) -> None:
        lines, replaced, count, titles = result
        self.count = count
        gui_panel.set_text(self.original_box, clip_lines(lines))
        gui_panel.set_text(self.replaced_box, clip_lines(replaced))
        self.show_summary(preview_summary(self.document.encoding, len(lines), count, titles))
        self.update_action()

    def save(self) -> None:
        if self.app.busy or not self.count:
            return
        path = self.output_target()
        if path is None:
            return
        document = self.document

        def work():
            with quietly():
                return core.process_file(document.path, path, document.encoding)

        self.app.run(work, "正在保存…", self._saved)

    def _saved(self, result) -> None:
        path, count = result
        replaced = self.document.replaced if self.document else 0
        self.show_saved(f"已保存：{path}（替换 {count} 个汉字）", path, replaced)

    def clear(self) -> None:
        self.count = 0
        gui_panel.set_text(self.original_box, "")
        gui_panel.set_text(self.replaced_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.count and not self.app.busy:
            gui_panel.set_primary(self.main_button, True, f"替换 {self.count} 个汉字并保存")
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
