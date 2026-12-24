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
chapter title lines left as they were. Nothing is written until Save is
pressed, an existing output file needs confirming, and the input file is never
modified.
"""

from __future__ import annotations

import sys
from typing import NamedTuple

import gui_panel
import replace_chinese_chars as core
from gui_panel import PreviewPanel, clip_lines, file_summary, line_of_original, set_text
from text_io import split_lines

TOOL = "replace-han"


class Replacement(NamedTuple):
    lines: list  # Every line of the input, each with its own line ending.
    replaced: list  # The same lines with their characters replaced.
    count: int  # Characters replaced.
    titles: int  # Chapter title lines kept.


def preview_summary(encoding: str, total: int, count: int, titles: int = 0) -> str:
    summary = file_summary(encoding, total)
    if not titles:
        return f"{summary}，没有汉字" if not count else f"{summary}，将替换 {count} 个汉字"
    kept = f"保留 {titles} 个章节标题行"
    if not count:
        return f"{summary}，没有要替换的汉字，{kept}"
    return f"{summary}，将替换 {count} 个汉字，{kept}"


def replace(text: str) -> Replacement:
    replaced, count, titles = core.replace_outside_titles(text)
    return Replacement(split_lines(text), split_lines(replaced), count, titles)


class Panel(PreviewPanel):
    key = TOOL
    title = "汉字替换为大"
    description = f"把每个汉字替换为“{core.REPLACEMENT}”，章节标题行、其他字符和换行不变"
    working = "正在查找汉字…"
    default_output = staticmethod(core.default_output_path)

    def make(self, document) -> Replacement:
        return replace(document.text)

    def output_lines(self, result: Replacement) -> list:
        return result.replaced

    def build_results(self, results) -> None:
        self.original_box, self.replaced_box = self.text_boxes(
            results, ("原文", line_of_original), ("替换后", None)
        )

    def fill_boxes(self, result: Replacement) -> None:
        set_text(self.original_box, clip_lines(result.lines))
        set_text(self.replaced_box, clip_lines(result.replaced))

    def summary(self, result: Replacement) -> str:
        return preview_summary(
            self.document.encoding, len(result.lines), result.count, result.titles
        )

    def save_text(self, result: Replacement) -> str:
        return f"替换 {result.count} 个汉字并保存" if result.count else ""

    def saved_note(self, result: Replacement) -> str:
        return f"替换 {result.count} 个汉字"


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
