#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 统一章节号 tool of the 文本工具 window, for chapter_numbers.py.

Run with ``uv run chapter_numbers_gui.py`` to open the window at this tool.
Reading a file lists each chapter heading whose number would change, as it
is now, and beside it the same headings in the 第十二章 form, each list
followed by the numbered lines left as they are because they don't fit the
chapters' sequence. Only the number part of a heading changes. The text is
written as UTF-8, other lines unchanged. Nothing is written until Save is
pressed, an existing output file needs confirming, and the input file is never
modified.
"""

from __future__ import annotations

import sys

import chapter_numbers as core
import gui_panel
from gui_panel import (
    PreviewPanel,
    file_summary,
    line_of_listed,
    list_text,
    listed_titles,
    set_text,
)

TOOL = "chapter-numbers"


def preview_summary(encoding: str, result: core.NumbersResult) -> str:
    summary = file_summary(encoding, len(result.lines))
    if not result.chapters:
        summary += "，没有找到带序号的章节标题"
    elif not result.changes:
        summary += f"，{result.chapters} 个章节标题的序号都已统一"
    else:
        summary += f"，{result.chapters} 个章节标题，将统一 {len(result.changes)} 个的序号"
    if result.left:
        summary += f"；{len(result.left)} 个编号行接不上章节顺序，保持不变"
    return summary


def changes_text(result: core.NumbersResult, after: bool = False) -> str:
    """Each heading to change as "line number, text", before the change or,
    with after, after it; then the numbered lines left as they are.

    The two panes show the same rows in the same order, so each row of 统一后
    is the row of the left pane once unified.
    """
    return list_text(
        listed_titles([(number, new if after else old) for number, old, new in result.changes]),
        ("接不上章节顺序、保持不变的编号行", listed_titles(result.left)),
    )


class Panel(PreviewPanel):
    key = TOOL
    title = "统一章节号"
    description = "把各种写法的章节号统一为“第十二章”，标题的其他内容、卷号和正文不变"
    working = "正在查找章节标题…"
    default_output = staticmethod(core.default_output_path)

    def make(self, document) -> core.NumbersResult:
        return core.unify_chapter_numbers(document.lines)

    def build_results(self, results) -> None:
        self.changes_box, self.result_box = self.text_boxes(
            results,
            ("将修改的标题（行号和原内容）", line_of_listed),
            ("统一后（行号和新内容）", line_of_listed),
        )

    def fill_boxes(self, result: core.NumbersResult) -> None:
        set_text(self.changes_box, changes_text(result))
        set_text(self.result_box, changes_text(result, after=True))

    def summary(self, result: core.NumbersResult) -> str:
        return preview_summary(self.document.encoding, result)

    def save_text(self, result: core.NumbersResult) -> str:
        return f"统一 {len(result.changes)} 个章节号并保存" if result.changes else ""

    def saved_note(self, result: core.NumbersResult) -> str:
        return f"统一了 {len(result.changes)} 个章节号"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
