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
colon.
"""

from __future__ import annotations

import sys

import fix_text_linebreaks_gui

TOOL = "linebreaks-simple"


class Panel(fix_text_linebreaks_gui.Panel):
    key = TOOL
    title = "换行修复（简化）"
    description = "行尾没有标点或是，、；：就接上下一行，空行和缩进不变，章节标题保持独立"
    simple = True


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
