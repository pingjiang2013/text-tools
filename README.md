# Text Tools (文本工具)

One window of tools for cleaning up plain text files, mainly Chinese novels and
other books in TXT format. It runs on Mac and Windows and works offline. The
interface is in Chinese.

## Tools

| Tool | What it does |
|---|---|
| 换行修复 | Joins paragraphs broken by hard line breaks, keeping chapter titles on their own lines |
| 换行修复（简化） | The same with a simpler rule: joins a line to the next unless it ends a sentence |
| 引号修复 | Moves a straight double quote wrongly placed at the start of a line back to the line before |
| 按内容删行 | Deletes the lines that contain a given text |
| 删除空行 | Deletes empty lines |
| 删除半角空格 | Deletes half-width spaces from the body text, except between English words |
| 统一章节号 | Writes every chapter number the same way, as 第十二章 |
| 标题前后空行 | Puts an empty line above and below each chapter title |
| 标题缩进 | Gives every chapter title the same indent |
| 正文缩进 | Starts every line of body text with two full-width spaces |
| 汉字替换为大 | Replaces every Chinese character outside chapter titles with 大 |
| 全角转半角 | Converts full-width digits and letters to half-width |
| 转换编码 | Saves the text in another encoding, such as UTF-8, UTF-16 or ANSI |
| 文本合并 | Merges the text files in a folder, in Windows Explorer's name order |

The tools save their results to a new file and leave the input as it was. The
exception is 文本合并, which also rewrites source files that aren't UTF-8 as
UTF-8. It backs each one up as `.bak` first, unless you turn that off.

## Running

Install [uv](https://docs.astral.sh/uv/), which fetches Python and the
libraries by itself the first time. Then double-click `text_tools_gui.command`
on a Mac or `text_tools_gui.cmd` on Windows, or run:

    uv run text_tools_gui.py

Several tools also work from the command line, for example:

    uv run fix_text_linebreaks.py input.txt -o output.txt

`concat_videos.py` is a separate command-line script that joins the videos in a
folder; it needs [FFmpeg](https://ffmpeg.org/).

To build a Windows `.exe`, run `pwsh -File build_exe.ps1` on Windows with
PowerShell 7. Read [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) before
distributing it.

## Tests

    uv run --no-project --with-requirements requirements-test.txt python run_tests.py --all

## License

Copyright (C) 2026 pingjiang2013

Text Tools is free software: you can redistribute it and/or modify it under the
terms of the GNU General Public License, version 3, as published by the Free
Software Foundation (SPDX: `GPL-3.0-only`). It comes with no warranty. See
[LICENSE](LICENSE) for the full text.

Some chapter-heading rules derive from Anx Reader, which is under the MIT
License; see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
