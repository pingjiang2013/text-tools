#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 删除半角空格 tool of the 文本工具 window.

Run with ``uv run remove_spaces_gui.py`` to open the window at this tool.
Reading a file lists each line that would change, as it is now, and beside it
the same lines as they would be, each list followed by the title lines, which
stay as they are. The half-width spaces (U+0020) go from the body, except those
between English words or numbers, as in "Hello, world" or "iPhone 15". A body line indented with half-width spaces,
however many, starts with two full-width spaces instead. Titles come from
title_classifier, as in 换行修复; when body text follows a title on its line,
only that text loses its spaces. Full-width spaces, tabs and line endings stay.
The result is written as UTF-8. Nothing is written until Save is pressed, an
existing output file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import re
import sys
import unicodedata
from typing import NamedTuple

import gui_panel
from gui_panel import ToolPanel, clip_line, clip_rows, encoding_label, titles_text
from text_io import split_lines, suffixed_path, write_lines
from text_title_helpers import LEADING_WS
from title_classifier import OUT_OF_SEQUENCE, classify

TOOL = "remove-spaces"
OUTPUT_SUFFIX = "_nospace"
SPACE = " "
INDENT = "　　"


class SpacesResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    # (line number from 1, line as it was, line as it will be) for each line
    # that changes.
    changes: list
    titles: list  # (line number from 1, line as it was) for each title line.
    count: int  # Half-width spaces removed, apart from those in indents.
    indents: int  # Body lines whose half-width indent became INDENT.
    # (line number from 1, line) for each chapter number treated as body text
    # because it breaks the sequence.
    out_of_sequence: list


def body_start(line: str, body: str) -> int:
    """Where the body text after a title starts in its line.

    body is the classifier's copy, whose spacing can differ from the line's,
    so its other characters are counted back from the line's end.
    """
    left = len("".join(body.split()))
    start = len(line)
    while left and start:
        start -= 1
        left -= not line[start].isspace()
    return start


def ends_word(chars) -> bool:
    """Whether the nearest letter or digit in chars is an English one.

    chars run away from a space. Punctuation and more spaces between the two
    are passed over, but not full-width punctuation, which needs no space.
    """
    for char in chars:
        if unicodedata.east_asian_width(char) in ("W", "F", "H"):
            return False
        if char.isalnum():
            return True
        if char != SPACE and unicodedata.category(char)[0] not in "PSM":
            return False
    return False


def strip_spaces(text: str) -> str:
    """text without its half-width spaces, except between English words."""

    def replacement(match):
        before = (text[i] for i in range(match.start() - 1, -1, -1))
        after = (text[i] for i in range(match.end(), len(text)))
        return match.group() if ends_word(before) and ends_word(after) else ""

    return re.sub(f"{SPACE}+", replacement, text)


def has_spaces_in_indent(line: str) -> bool:
    """Whether a line with text on it is indented with any half-width space."""
    text = line.lstrip(LEADING_WS)
    return bool(text.strip()) and SPACE in line[: len(line) - len(text)]


def remove_spaces(text: str) -> SpacesResult:
    lines = split_lines(text)
    found = classify([line.rstrip("\r\n") for line in lines])
    kept = {}  # Index of each title line: how much of its start stays as it is.
    titles = []
    out_of_sequence = []
    for title in found:
        if title is None:
            continue
        if title.kind == OUT_OF_SEQUENCE:
            out_of_sequence.append((title.first + 1, lines[title.first]))
            continue
        for index in range(title.first, title.last + 1):
            kept[index] = len(lines[index])
            if lines[index].strip():
                titles.append((index + 1, lines[index]))
        if title.body:
            kept[title.first] = body_start(lines[title.first], title.body)

    new_lines = []
    changes = []
    count = indents = 0
    for index, line in enumerate(lines):
        start = kept.get(index, 0)
        if index not in kept and has_spaces_in_indent(line):
            # The whole indent goes, so that a mixed one doesn't end up wider.
            line = INDENT + line.lstrip(LEADING_WS)
            indents += 1
        new = line[:start] + strip_spaces(line[start:])
        count += len(line) - len(new)
        new_lines.append(new)
        if new != lines[index]:
            changes.append((index + 1, lines[index], new))
    return SpacesResult(new_lines, changes, titles, count, indents, out_of_sequence)


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)


def preview_summary(
    encoding: str,
    total: int,
    titles: int,
    count: int,
    indents: int = 0,
    out_of_sequence: int = 0,
) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if out_of_sequence:
        summary += f"，{out_of_sequence} 个章节号不按顺序，当作正文"
    if titles:
        summary += f"，保留 {titles} 个标题行"
    if not count and not indents:
        return f"{summary}，正文没有要删除的半角空格"
    if indents:
        summary += f"，将把 {indents} 行的行首空格改为两个全角空格"
    if count:
        summary += f"，将删除正文中的 {count} 个半角空格"
    return summary


def changes_text(result: SpacesResult, after: bool = False) -> str:
    """Each line to change as "line number, text", before the change or, with
    after, after it; then the title lines and the chapter numbers out of
    sequence, both left as they are.

    The two panes show the same rows in the same order, so each row of 处理后
    is the row of the left pane once processed. A line keeps its indent, since
    the indent may be what changes.
    """
    text = clip_rows(
        [
            f"{number}\t{clip_line(new if after else old)}"
            for number, old, new in result.changes
        ]
    )
    titles = titles_text(result.titles, result.out_of_sequence)
    if titles:
        text += "\n\n标题（保持不变）：\n" + titles
    return text.lstrip("\n")


def saved_changes(result: SpacesResult) -> str:
    parts = []
    if result.indents:
        parts.append(f"调整了 {result.indents} 行的行首空格")
    if result.count:
        parts.append(f"删除了 {result.count} 个半角空格")
    return "，".join(parts)


class Panel(ToolPanel):
    key = TOOL
    title = "删除半角空格"
    description = "删除正文中的半角空格，保留英文单词之间的；行首的改为两个全角空格，标题不变"

    def build(self) -> None:
        self.result: SpacesResult | None = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.changes_box = gui_panel.pane(results, self.fonts, "将修改的行（行号和原内容）", 0)
        self.open_lines_from(self.changes_box, gui_panel.line_of_listed)
        self.result_box = gui_panel.pane(results, self.fonts, "处理后（行号和新内容）", 1)
        self.open_lines_from(self.result_box, gui_panel.line_of_listed)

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
            lambda: remove_spaces(document.text), "正在查找标题和空格…", self._show_preview
        )

    def _show_preview(self, result: SpacesResult) -> None:
        self.result = result
        gui_panel.set_text(self.changes_box, changes_text(result))
        gui_panel.set_text(self.result_box, changes_text(result, after=True))
        self.show_summary(
            preview_summary(
                self.document.encoding,
                len(result.lines),
                len(result.titles),
                result.count,
                result.indents,
                len(result.out_of_sequence),
            )
        )
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not (result.count or result.indents):
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.lines)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: SpacesResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(f"已保存：{path}（{saved_changes(result)}）", path, replaced)

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.changes_box, "")
        gui_panel.set_text(self.result_box, "")
        self.update_action()

    def update_action(self) -> None:
        result = self.result
        changes = bool(result and (result.count or result.indents))
        gui_panel.set_primary(
            self.main_button,
            changes and not self.app.busy,
            "删除空格并保存" if changes else "保存",
        )


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
