#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 换行修复 tool of the 文本工具 window, for fix_text_linebreaks.py.

Run with ``uv run fix_text_linebreaks_gui.py`` to open the window at this tool.
Reading a file lists only what changes: the lines as they are now, and beside
them the lines they become. The summary names any chapter number left in the
body because it breaks the sequence. Nothing is written until Save is pressed,
an existing output file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import io
import sys
from typing import NamedTuple

import fix_text_linebreaks as core
import gui_panel
from gui_panel import PREVIEW_LINES, ToolPanel, clip_line, encoding_label, quietly

TOOL = "linebreaks"


# How many chapter numbers left in the body the summary names.
SHOWN_SEQUENCE_NOTES = 3


def preview_summary(
    encoding: str, input_lines: int, output_lines: int, changes: int, left_in_body: list = ()
) -> str:
    """left_in_body holds (line number, text) for chapter numbers out of sequence."""
    summary = f"将修改 {changes} 处" if changes else "没有需要修改的行"
    summary += f"。编码 {encoding_label(encoding)}，{input_lines} 行 → {output_lines} 行"
    if left_in_body:
        named = "、".join(
            f"第 {number} 行“{clip_line(text)}”"
            for number, text in left_in_body[:SHOWN_SEQUENCE_NOTES]
        )
        more = len(left_in_body) - SHOWN_SEQUENCE_NOTES
        summary += f"。{len(left_in_body)} 个章节号不按顺序，留在正文：{named}"
        if more > 0:
            summary += f" 等，另有 {more} 个"
    return summary


class Repair(NamedTuple):
    lines: list
    fixed: list
    left_in_body: list  # (line number from 1, text) for each chapter number.
    changes: list  # The core.LineGroups that differ from their input lines.


def repair(text: str, simple: bool = False) -> Repair:
    """Repair text as fix_text_linebreaks.process_file does."""
    # read_text's StringIO translates line endings the same way.
    lines = io.StringIO(text, newline=None).readlines()
    with quietly():
        groups = core.fix_line_groups(lines, simple)
        fixed = [line for group in groups for line in group.output]
        return Repair(
            lines, fixed, core.chapters_left_in_body(lines), core.changed_groups(lines, groups)
        )


def changes_texts(lines: list, changes: list) -> tuple:
    """The text of the two panes: the changes before and after.

    Each row is "line number, text", and a blank row parts one change from the
    next. A repaired line has the number of the first line it came from. Both
    panes stop at the same change, once PREVIEW_LINES lines are listed.
    """
    before = []
    after = []
    listed = 0
    for change in changes:
        if listed >= PREVIEW_LINES:
            break
        old = lines[change.first : change.last + 1]
        listed += len(old)
        rows = [
            f"{number}\t{clip_line(line)}"
            for number, line in enumerate(old[:PREVIEW_LINES], change.first + 1)
        ]
        if len(old) > PREVIEW_LINES:
            rows.append(f"…… 这一处共 {len(old)} 行")
        before.append("\n".join(rows))
        after.append(
            "\n".join(f"{change.first + 1}\t{clip_line(line)}" for line in change.output)
        )
    if len(before) < len(changes):
        note = f"…… 仅显示前 {len(before)} 处，共 {len(changes)} 处"
        before.append(note)
        after.append(note)
    return "\n\n".join(before), "\n\n".join(after)


class Panel(ToolPanel):
    key = TOOL
    title = "换行修复"
    description = "把被硬换行拆开的段落接起来，章节标题保持独立"
    simple = False  # Which of fix_text_linebreaks' two ways to join body lines.

    def build(self) -> None:
        self.fixed = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.original_box = gui_panel.pane(results, self.fonts, "将修改的行（行号和原内容）", 0)
        self.open_lines_from(self.original_box, gui_panel.line_of_listed)
        self.fixed_box = gui_panel.pane(results, self.fonts, "修复后（行号和新内容）", 1)
        self.open_lines_from(self.fixed_box, gui_panel.line_of_listed)

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, self.fonts, "保存", self.save)
        self.main_button.pack(side="left")

    def busy_widgets(self) -> list:
        return [self.output_entry, self.output_button]

    def show_document(self, document) -> None:
        super().show_document(document)
        self.clear()
        self.hide_continue()
        self.fill_output(document.path, core.default_output_path(document.path, self.simple))
        self.compute(
            lambda: repair(document.text, self.simple), "正在修复换行…", self._show_preview
        )

    def _show_preview(self, result: Repair) -> None:
        self.fixed = result.fixed
        original, fixed = changes_texts(result.lines, result.changes)
        gui_panel.set_text(self.original_box, original)
        gui_panel.set_text(self.fixed_box, fixed)
        self.show_summary(
            preview_summary(
                self.document.encoding,
                len(result.lines),
                len(result.fixed),
                len(result.changes),
                result.left_in_body,
            )
        )
        self.update_action()

    def save(self) -> None:
        if self.app.busy or self.fixed is None:
            return
        path = self.output_target()
        if path is None:
            return
        document = self.document

        def work():
            with quietly():
                return core.process_file(
                    document.path, path, encoding=document.encoding, simple=self.simple
                )

        self.app.run(work, "正在保存…", self._saved)

    def _saved(self, result) -> None:
        self.show_saved(
            f"已保存：{result.output_path}（{result.output_lines} 行）",
            result.output_path,
            result.replaced_chars,
        )

    def clear(self) -> None:
        self.fixed = None
        gui_panel.set_text(self.original_box, "")
        gui_panel.set_text(self.fixed_box, "")
        self.update_action()

    def update_action(self) -> None:
        gui_panel.set_primary(
            self.main_button, self.fixed is not None and not self.app.busy, "保存"
        )


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
