#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 正文缩进 tool of the 文本工具 window, for normalize_body_indent.py.

Run with ``uv run normalize_body_indent_gui.py`` to open the window at this
tool. Reading a file lists the title lines, which stay as they are, and shows
the text with every other non-blank line starting with two full-width spaces,
whatever indent it had. Unlike 换行修复, no lines are joined, so it suits text
with one paragraph per line. The text is written as UTF-8 with each line's own
line ending. Nothing is written until Save is pressed, an existing output file
needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys

import gui_panel
import normalize_body_indent as core
from gui_panel import ToolPanel, clip_lines, encoding_label, titles_text
from text_io import split_lines, write_lines

TOOL = "body-indent"


def preview_summary(
    encoding: str,
    total: int,
    titles: int,
    body: int = 0,
    changed: int = 0,
    out_of_sequence: int = 0,
    titles_changed: int = 0,
) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if out_of_sequence:
        summary += f"，{out_of_sequence} 个章节号不按顺序，当作正文"
    if titles:
        summary += f"，保留 {titles} 个标题行"
    if titles_changed:
        summary += f"，将调整 {titles_changed} 个标题行的空格"
    if not body:
        return f"{summary}，没有正文行"
    if not changed:
        if titles_changed:
            return f"{summary}，{body} 个正文行都已是两个全角空格开头"
        return f"{summary}，{body} 个正文行都已是两个全角空格开头，无需改动"
    return f"{summary}，将调整 {changed} 个正文行的缩进"


def lines_changed(result: core.BodyIndentResult) -> int:
    """Lines the save changes: body indents and title spacing."""
    return result.changed + result.titles_changed


def indent_body(text: str) -> tuple:
    """(line count, body indent result) for a document's text."""
    lines = split_lines(text)
    return len(lines), core.indent_body(lines)


def saved_changes(result: core.BodyIndentResult) -> str:
    parts = []
    if result.changed:
        parts.append(f"调整了 {result.changed} 个正文行的缩进")
    if result.titles_changed:
        parts.append(f"调整了 {result.titles_changed} 个标题行的空格")
    return "，".join(parts)


class Panel(ToolPanel):
    key = TOOL
    title = "正文缩进"
    description = "每个正文行都以两个全角空格开头；标题中的半角空格改为全角，空行保持不变，也不合并行"

    def build(self) -> None:
        self.result: core.BodyIndentResult | None = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure(0, weight=2, uniform="panes")
        results.grid_columnconfigure(1, weight=3, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.titles_box = gui_panel.pane(results, self.fonts, "标题行（行号和原内容）", 0)
        self.open_lines_from(self.titles_box, gui_panel.line_of_listed)
        self.indented_box = gui_panel.pane(results, self.fonts, "调整缩进后", 1)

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
        self.compute(lambda: indent_body(document.text), "正在查找标题…", self._show_preview)

    def _show_preview(self, outcome) -> None:
        total, result = outcome
        self.result = result
        gui_panel.set_text(self.titles_box, titles_text(result.titles, result.out_of_sequence))
        gui_panel.set_text(self.indented_box, clip_lines(result.lines))
        self.show_summary(
            preview_summary(
                self.document.encoding,
                total,
                len(result.titles),
                result.body,
                result.changed,
                len(result.out_of_sequence),
                result.titles_changed,
            )
        )
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not lines_changed(result):
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.lines)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: core.BodyIndentResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(
            f"已保存：{path}（{saved_changes(result)}）", path, replaced
        )

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.titles_box, "")
        gui_panel.set_text(self.indented_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and lines_changed(self.result) and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"调整 {lines_changed(self.result)} 行并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
