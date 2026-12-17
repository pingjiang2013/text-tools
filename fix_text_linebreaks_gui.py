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
Reading a file shows the original and repaired text side by side, and the
summary names any chapter number left in the body because it breaks the
sequence. Nothing is
written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import io
import sys

import fix_text_linebreaks as core
import gui_panel
from gui_panel import ToolPanel, clip_line, clip_lines, encoding_label, quietly

TOOL = "linebreaks"


# How many chapter numbers left in the body the summary names.
SHOWN_SEQUENCE_NOTES = 3


def preview_summary(
    encoding: str, input_lines: int, output_lines: int, left_in_body: list = ()
) -> str:
    """left_in_body holds (line number, text) for chapter numbers out of sequence."""
    summary = f"编码 {encoding_label(encoding)}，{input_lines} 行 → {output_lines} 行"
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


def repair(text: str, simple: bool = False) -> tuple:
    """Return (lines, repaired lines, chapter numbers left in the body) as
    fix_text_linebreaks.process_file makes and reports them."""
    # read_text's StringIO translates line endings the same way.
    lines = io.StringIO(text, newline=None).readlines()
    with quietly():
        return lines, core.fix_linebreaks(lines, simple), core.chapters_left_in_body(lines)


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
        self.original_box = gui_panel.pane(results, self.fonts, "原文", 0)
        self.open_lines_from(self.original_box, gui_panel.line_of_original)
        self.fixed_box = gui_panel.pane(results, self.fonts, "修复后", 1)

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

    def _show_preview(self, result) -> None:
        lines, fixed, left_in_body = result
        self.fixed = fixed
        gui_panel.set_text(self.original_box, clip_lines(lines))
        gui_panel.set_text(self.fixed_box, clip_lines(fixed))
        self.show_summary(
            preview_summary(self.document.encoding, len(lines), len(fixed), left_in_body)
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
