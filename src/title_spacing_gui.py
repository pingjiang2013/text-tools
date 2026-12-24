#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 标题前后空行 tool of the 文本工具 window, for title_spacing.py.

Run with ``uv run title_spacing_gui.py`` to open the window at this tool.
Reading a file lists the chapter titles found and shows the text with an empty
line above and below each. Lines already empty are not doubled. The text is
written as UTF-8, other lines unchanged. Nothing is written until Save is
pressed, an existing output file needs confirming, and the input file is never
modified.
"""

from __future__ import annotations

import sys

import gui_panel
import title_spacing as core
from gui_panel import (
    TitlesPanel,
    clip_lines,
    file_summary,
    line_of_listed,
    set_text,
    titles_text,
)

TOOL = "title-spacing"


def preview_summary(
    encoding: str, total: int, titles: int, added: int, out_of_sequence: int = 0
) -> str:
    summary = file_summary(encoding, total, out_of_sequence)
    if not titles:
        return f"{summary}，没有找到章节标题"
    if not added:
        return f"{summary}，找到 {titles} 个章节标题，前后都已有空行"
    return f"{summary}，找到 {titles} 个章节标题，将添加 {added} 个空行"


class Panel(TitlesPanel):
    key = TOOL
    title = "标题前后空行"
    description = "在每个章节标题的上方和下方各加一个空行，已有的空行不会重复"
    default_output = staticmethod(core.default_output_path)

    def make(self, document, numbered: bool) -> core.SpacingResult:
        return core.add_title_spacing(document.lines, numbered)

    def build_results(self, results) -> None:
        self.titles_box, self.spaced_box = self.text_boxes(
            results,
            ("找到的章节标题（行号和内容）", line_of_listed),
            ("添加空行后", None),
            weights=(2, 3),
        )

    def fill_boxes(self, result: core.SpacingResult) -> None:
        set_text(self.titles_box, titles_text(result.titles, result.out_of_sequence))
        set_text(self.spaced_box, clip_lines(result.lines))

    def summary(self, result: core.SpacingResult) -> str:
        return preview_summary(
            self.document.encoding,
            len(self.document.lines),
            len(result.titles),
            result.added,
            len(result.out_of_sequence),
        )

    def save_text(self, result: core.SpacingResult) -> str:
        return f"添加 {result.added} 个空行并保存" if result.added else ""

    def saved_note(self, result: core.SpacingResult) -> str:
        return f"{len(result.titles)} 个章节标题，添加 {result.added} 个空行"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
