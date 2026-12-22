#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 换行修复（简化） tool of the 文本工具 window, for fix_text_linebreaks.py --simple.

Run with ``uv run join_text_lines_gui.py`` to open the window at this tool. It
works like 换行修复 and finds the same titles, but joins a body line to the next
one just when it ends with no punctuation mark, or with a comma, semicolon or
colon. Its panes list only what changes: the lines as they are now, and beside
them the lines they become.
"""

from __future__ import annotations

import sys

import fix_text_linebreaks_gui
import gui_panel
from gui_panel import PREVIEW_LINES, clip_line

TOOL = "linebreaks-simple"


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


class Panel(fix_text_linebreaks_gui.Panel):
    key = TOOL
    title = "换行修复（简化）"
    description = "行尾没有标点或是，、；：就接上下一行，空行和缩进不变，章节标题保持独立"
    simple = True
    pane_titles = ("将修改的行（行号和原内容）", "修复后（行号和新内容）")

    def open_lines_from_panes(self) -> None:
        self.open_lines_from(self.original_box, gui_panel.line_of_listed)
        self.open_lines_from(self.fixed_box, gui_panel.line_of_listed)

    def pane_texts(self, result) -> tuple:
        return changes_texts(result.lines, result.changes)

    def summary(self, result) -> str:
        count = len(result.changes)
        changes = f"将修改 {count} 处" if count else "没有需要修改的行"
        return f"{changes}。{super().summary(result)}"


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
