#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 标题缩进 tool of the 文本工具 window, for title_indent.py.

Run with ``uv run title_indent_gui.py`` to open the window at this tool.
Reading a file lists the chapter titles found with their indents, works out
the indent most of them use (which may be none) and shows every title with
that indent. Only title lines change; the text is written as UTF-8, other
lines unchanged. Nothing is written until Save is pressed, an existing output
file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import sys

import gui_panel
import title_indent as core
from gui_panel import (
    OUT_OF_SEQUENCE,
    TitlesPanel,
    file_summary,
    line_of_listed,
    list_text,
    listed,
    listed_titles,
    set_text,
)
from text_title_helpers import leading_indent

TOOL = "title-indent"


def preview_summary(
    encoding: str,
    total: int,
    titles: int,
    indent: str = "",
    uses: int = 0,
    changed: int = 0,
    out_of_sequence: int = 0,
) -> str:
    summary = file_summary(encoding, total, out_of_sequence)
    if not titles:
        return f"{summary}，没有找到章节标题"
    summary += f"，找到 {titles} 个章节标题"
    if not changed:
        return f"{summary}，缩进已一致（{core.describe_indent(indent)}），无需改动"
    return (
        f"{summary}，最常用的缩进：{core.describe_indent(indent)}（{uses} 个），"
        f"将统一 {changed} 个标题"
    )


def indented_titles(titles: list, new_indent: str = "") -> list:
    """A row "line number, indent, title" for each title, with " → new indent"
    after the indent if there is one."""
    return [
        listed(
            number,
            f"{core.describe_indent(leading_indent(line))}{new_indent}\t{line.strip()}",
        )
        for number, line in titles
    ]


def titles_text(titles: list, out_of_sequence: list = ()) -> str:
    """Each title with its line number and original indent, then the lines
    left as body text because their number breaks the sequence."""
    return list_text(
        indented_titles(titles), (OUT_OF_SEQUENCE, listed_titles(out_of_sequence))
    )


def changes_text(result: core.IndentResult) -> str:
    """Each title whose indent changes: line number, old → new indent, title."""
    if not result.changed_titles:
        return "没有要改的标题" if result.titles else ""
    return list_text(
        indented_titles(result.changed_titles, f" → {core.describe_indent(result.indent)}")
    )


class Panel(TitlesPanel):
    key = TOOL
    title = "标题缩进"
    description = "让所有章节标题的缩进一致，采用原文中最常用的缩进（可以是不缩进）"
    default_output = staticmethod(core.default_output_path)

    def make(self, document, numbered: bool) -> core.IndentResult:
        return core.standardize_title_indent(document.lines, numbered)

    def build_results(self, results) -> None:
        self.titles_box, self.changes_box = self.text_boxes(
            results,
            ("找到的章节标题（行号、原缩进、内容）", line_of_listed),
            ("要改的标题（行号、原缩进 → 新缩进、内容）", line_of_listed),
        )

    def fill_boxes(self, result: core.IndentResult) -> None:
        set_text(self.titles_box, titles_text(result.titles, result.out_of_sequence))
        set_text(self.changes_box, changes_text(result))

    def summary(self, result: core.IndentResult) -> str:
        return preview_summary(
            self.document.encoding,
            len(self.document.lines),
            len(result.titles),
            result.indent,
            result.uses,
            result.changed,
            len(result.out_of_sequence),
        )

    def save_text(self, result: core.IndentResult) -> str:
        return f"统一 {result.changed} 个标题并保存" if result.changed else ""

    def saved_note(self, result: core.IndentResult) -> str:
        return f"{result.changed} 个标题的缩进改为：{core.describe_indent(result.indent)}"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
