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
tool. Reading a file lists the title lines, which stay as they are but for
half-width spaces made full-width, and shows the text with every other
non-blank line starting with two full-width spaces, whatever indent it had.
Unlike 换行修复, no lines are joined, so it suits text with one paragraph per
line. The text is written as UTF-8 with each line's own line ending. Nothing is
written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import sys

import gui_panel
import normalize_body_indent as core
from gui_panel import (
    PreviewPanel,
    clip_lines,
    file_summary,
    line_of_listed,
    set_text,
    titles_text,
)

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
    summary = file_summary(encoding, total, out_of_sequence)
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


def saved_changes(result: core.BodyIndentResult) -> str:
    parts = []
    if result.changed:
        parts.append(f"调整了 {result.changed} 个正文行的缩进")
    if result.titles_changed:
        parts.append(f"调整了 {result.titles_changed} 个标题行的空格")
    return "，".join(parts)


class Panel(PreviewPanel):
    key = TOOL
    title = "正文缩进"
    description = "每个正文行都以两个全角空格开头；标题中的半角空格改为全角，空行保持不变，也不合并行"
    working = "正在查找标题…"
    default_output = staticmethod(core.default_output_path)
    saved_note = staticmethod(saved_changes)

    def make(self, document) -> core.BodyIndentResult:
        return core.indent_body(document.lines)

    def build_results(self, results) -> None:
        self.titles_box, self.indented_box = self.text_boxes(
            results,
            ("标题行（行号和原内容）", line_of_listed),
            ("调整缩进后", None),
            weights=(2, 3),
        )

    def fill_boxes(self, result: core.BodyIndentResult) -> None:
        set_text(self.titles_box, titles_text(result.titles, result.out_of_sequence))
        set_text(self.indented_box, clip_lines(result.lines))

    def summary(self, result: core.BodyIndentResult) -> str:
        return preview_summary(
            self.document.encoding,
            len(self.document.lines),
            len(result.titles),
            result.body,
            result.changed,
            len(result.out_of_sequence),
            result.titles_changed,
        )

    def save_text(self, result: core.BodyIndentResult) -> str:
        changed = lines_changed(result)
        return f"调整 {changed} 行并保存" if changed else ""


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
