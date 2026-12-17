#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 全角转半角 tool of the 文本工具 window.

Run with ``uv run fullwidth_to_halfwidth_gui.py`` to open the window at this
tool. Reading a file shows the text before and after its full-width digits and
Latin letters (０-９, Ａ-Ｚ, ａ-ｚ) become half-width ones (0-9, A-Z, a-z).
Everything else, including full-width punctuation, the full-width space and
line endings, stays as it was, and the result is written as UTF-8. Nothing is
written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import sys
from typing import NamedTuple

import gui_panel
from gui_panel import ToolPanel, clip_lines, encoding_label
from text_io import split_lines, suffixed_path, write_lines

TOOL = "fullwidth"
OUTPUT_SUFFIX = "_halfwidth"
# Full-width forms sit 0xFEE0 above their ASCII counterparts.
FULLWIDTH_OFFSET = 0xFEE0
HALFWIDTH_TABLE = {
    code + FULLWIDTH_OFFSET: code
    for first, last in (("0", "9"), ("A", "Z"), ("a", "z"))
    for code in range(ord(first), ord(last) + 1)
}


class HalfwidthResult(NamedTuple):
    lines: list  # Every line of the input, each with its own line ending.
    converted: list  # The same lines with half-width digits and letters.
    count: int  # Characters converted.


def to_halfwidth(text: str) -> tuple:
    """(text with half-width digits and letters, characters converted)."""
    converted = text.translate(HALFWIDTH_TABLE)
    count = sum(1 for char in text if ord(char) in HALFWIDTH_TABLE)
    return converted, count


def convert(text: str) -> HalfwidthResult:
    lines = split_lines(text)
    converted, count = to_halfwidth(text)
    return HalfwidthResult(lines, split_lines(converted), count)


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def preview_summary(encoding: str, total: int, count: int) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if not count:
        return f"{summary}，没有全角数字或字母"
    return f"{summary}，将转换 {count} 个全角数字或字母"


class Panel(ToolPanel):
    key = TOOL
    title = "全角转半角"
    description = "把全角数字和英文字母转换为半角，标点、全角空格和换行不变"

    def build(self) -> None:
        self.result: HalfwidthResult | None = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.original_box = gui_panel.pane(results, self.fonts, "原文", 0)
        self.open_lines_from(self.original_box, gui_panel.line_of_original)
        self.converted_box = gui_panel.pane(results, self.fonts, "转换后", 1)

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
            lambda: convert(document.text), "正在查找全角数字和字母…", self._show_preview
        )

    def _show_preview(self, result: HalfwidthResult) -> None:
        self.result = result
        gui_panel.set_text(self.original_box, clip_lines(result.lines))
        gui_panel.set_text(self.converted_box, clip_lines(result.converted))
        self.show_summary(
            preview_summary(self.document.encoding, len(result.lines), result.count)
        )
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not result.count:
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.converted)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: HalfwidthResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(f"已保存：{path}（转换 {result.count} 个字符）", path, replaced)

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.original_box, "")
        gui_panel.set_text(self.converted_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and self.result.count and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"转换 {self.result.count} 个字符并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
