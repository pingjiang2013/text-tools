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
tool. Reading a file lists the lines whose indent changes and beside them the
same lines as they will be: every non-blank line but the titles starts with two
full-width spaces, whatever indent it had. The title lines follow, which stay
as they are but for half-width spaces made full-width.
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
    OUT_OF_SEQUENCE,
    PreviewPanel,
    file_summary,
    line_of_listed,
    list_text,
    listed,
    listed_titles,
    set_text,
)

TOOL = "body-indent"
TITLES = "标题行（不加缩进）"  # Heads the titles, below the lines to indent.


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


def changes_texts(lines: list, result: core.BodyIndentResult) -> tuple:
    """The text of the two panes: the lines before and after the change.

    Both list the body lines whose indent changes, then every title, then the
    chapter numbers taken as body text, so the same line is on the same row.
    """
    titles = [number for number, _ in result.titles]
    kept = set(titles)
    changed = [
        number
        for number, (old, new) in enumerate(zip(lines, result.lines), 1)
        if old != new and number not in kept
    ]

    def pane(shown: list) -> str:
        return list_text(
            [listed(number, shown[number - 1]) for number in changed],
            (TITLES, listed_titles([(number, shown[number - 1]) for number in titles])),
            (OUT_OF_SEQUENCE, listed_titles(result.out_of_sequence)),
        )

    return pane(lines), pane(result.lines)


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
        self.original_box, self.indented_box = self.text_boxes(
            results,
            ("将调整的行（行号和原内容）", line_of_listed),
            ("调整后（行号和新内容）", line_of_listed),
        )
        # An indent makes a line longer, so wrapped rows would drift apart.
        for box in (self.original_box, self.indented_box):
            box.configure(wrap="none")

    def fill_boxes(self, result: core.BodyIndentResult) -> None:
        before, after = changes_texts(self.document.lines, result)
        set_text(self.original_box, before)
        set_text(self.indented_box, after)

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
