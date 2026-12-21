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
chapters' sequence. Only the number part of a heading changes. The text is written as UTF-8, other lines unchanged. Nothing
is written until Save is pressed, an existing output file needs confirming, and
the input file is never modified.
"""

from __future__ import annotations

import sys

import chapter_numbers as core
import gui_panel
from gui_panel import ToolPanel, clip_line, clip_rows, encoding_label
from text_io import split_lines, write_lines

TOOL = "chapter-numbers"


def preview_summary(encoding: str, result: core.NumbersResult) -> str:
    summary = f"编码 {encoding_label(encoding)}，共 {len(result.lines)} 行"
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
    text = clip_rows(
        [
            f"{number}\t{clip_line(new if after else old).strip()}"
            for number, old, new in result.changes
        ]
    )
    if result.left:
        text += "\n\n接不上章节顺序、保持不变的编号行：\n" + clip_rows(
            [f"{number}\t{clip_line(line).strip()}" for number, line in result.left]
        )
    return text.lstrip("\n")


class Panel(ToolPanel):
    key = TOOL
    title = "统一章节号"
    description = "把各种写法的章节号统一为“第十二章”，标题的其他内容、卷号和正文不变"

    def build(self) -> None:
        self.result: core.NumbersResult | None = None

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

        results = self.results_card(1)
        results.grid_columnconfigure((0, 1), weight=1, uniform="panes")
        results.grid_rowconfigure(2, weight=1)
        self.changes_box = gui_panel.pane(results, self.fonts, "将修改的标题（行号和原内容）", 0)
        self.open_lines_from(self.changes_box, gui_panel.line_of_listed)
        self.result_box = gui_panel.pane(results, self.fonts, "统一后（行号和新内容）", 1)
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
        self.fill_output(document.path, core.default_output_path(document.path))
        self.compute(
            lambda: core.unify_chapter_numbers(split_lines(document.text)),
            "正在查找章节标题…",
            self._show_preview,
        )

    def _show_preview(self, result: core.NumbersResult) -> None:
        self.result = result
        gui_panel.set_text(self.changes_box, changes_text(result))
        gui_panel.set_text(self.result_box, changes_text(result, after=True))
        self.show_summary(preview_summary(self.document.encoding, result))
        self.update_action()

    def save(self) -> None:
        result = self.result
        if self.app.busy or not result or not result.changes:
            return
        path = self.output_target()
        if path is None:
            return

        def work():
            write_lines(path, result.lines)
            return path

        self.app.run(work, "正在保存…", lambda path: self._saved(path, result))

    def _saved(self, path: str, result: core.NumbersResult) -> None:
        replaced = self.document.replaced if self.document else 0
        self.show_saved(
            f"已保存：{path}（统一了 {len(result.changes)} 个章节号）", path, replaced
        )

    def clear(self) -> None:
        self.result = None
        gui_panel.set_text(self.changes_box, "")
        gui_panel.set_text(self.result_box, "")
        self.update_action()

    def update_action(self) -> None:
        if self.result and self.result.changes and not self.app.busy:
            gui_panel.set_primary(
                self.main_button, True, f"统一 {len(self.result.changes)} 个章节号并保存"
            )
        else:
            gui_panel.set_primary(self.main_button, False, "保存")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
