#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 删除空行 tool of the 文本工具 window.

Run with ``uv run remove_blank_lines_gui.py`` to open the window at this tool.
Reading a file shows the text before and after its empty lines are removed. A
line that holds only whitespace, such as spaces, tabs or full-width spaces,
counts as empty. The other lines are written unchanged, with their own line
endings, as UTF-8. Nothing is written until Save is pressed, an existing output
file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys
from typing import NamedTuple

import gui_panel
from gui_panel import ToolPanel, clip_lines, encoding_label
from text_io import split_lines, suffixed_path, write_lines

TOOL = "remove-blank"
OUTPUT_SUFFIX = "_noblank"


class BlankResult(NamedTuple):
    lines: list  # Every line of the input, each with its own line ending.
    kept: list  # The lines that aren't empty.

    @property
    def removed(self) -> int:
        return len(self.lines) - len(self.kept)


def is_blank(line: str) -> bool:
    # str.isspace is False for "", and covers \r, \n and the full-width space.
    return not line or line.isspace()


def remove_blank_lines(text: str) -> BlankResult:
    lines = split_lines(text)
    return BlankResult(lines, [line for line in lines if not is_blank(line)])


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def preview_summary(encoding: str, total: int, removed: int) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if not removed:
        return f"{summary}，没有空行"
    return f"{summary}，将删除 {removed} 个空行，保留 {total - removed} 行"


class Panel(ToolPanel):
    key = TOOL
    title = "删除空行"
    description = "删除所有空行，只有空格或制表符的行也算空行，其他行不变"

    def build(self) -> None:
        self.result: BlankResult | None = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.original_box = gui_panel.pane(results, self.fonts, "原文", 0)
        self.open_lines_from(self.original_box, gui_panel.line_of_original)
        self.kept_box = gui_panel.pane(results, self.fonts, "删除空行后", 1)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.clear()
        self.hide_continue()
        self.fill_output(document.path, default_output_path(document.path))
        self.compute(
            lambda: remove_blank_lines(document.text), "正在查找空行…", self._show_preview
        )

    def _show_preview(self, result: BlankResult) -> None:
        self.result = result
        gui_panel.set_text(self.original_box, clip_lines(result.lines))
        gui_panel.set_text(self.kept_box, clip_lines(result.kept))
        self.show_summary(
            preview_summary(self.document.encoding, len(result.lines), result.removed)
        )
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not result.removed:
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.kept)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: BlankResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(
            f"已保存：{path}（删除 {result.removed} 个空行，保留 {len(result.kept)} 行）",
            path,
            replaced,
        )

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.original_box, "")
        gui_panel.set_text(self.kept_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and self.result.removed and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"删除 {self.result.removed} 个空行并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
