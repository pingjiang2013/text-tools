# 文本工具

在一个窗口里整理纯文本文件的工具集，主要用于 TXT 格式的中文小说和其他书籍。支持 Windows 和 Mac，离线运行，界面为中文。

## 工具

| 工具 | 作用 |
|---|---|
| 统一引号 | 把各种引号统一为成对的“” ‘’（或「」『』），并把误放在下一行开头的英文双引号移回上一行末尾；无法确定的行保持原样并列出 |
| 换行修复 | 把被硬换行拆开的段落接起来，章节标题保持独立 |
| 换行修复（简化） | 作用相同，规则更简单：行尾没有标点或是逗号、顿号、分号、冒号时，接上下一行 |
| 按内容删行 | 删除包含指定文字的整行 |
| 删除空行 | 删除所有空行 |
| 删除半角空格 | 删除正文中的半角空格，保留英文单词之间的空格 |
| 统一章节号 | 把各种写法的章节号统一为“第十二章” |
| 标题前后空行 | 在每个章节标题的上方和下方各加一个空行 |
| 标题缩进 | 让所有章节标题的缩进一致 |
| 正文缩进 | 让每个正文行都以两个全角空格开头 |
| 汉字替换为大 | 把章节标题以外的每个汉字替换为“大” |
| 全角转半角 | 把全角数字和英文字母转换为半角 |
| 转换编码 | 把文本另存为其他编码，如 UTF-8、UTF-16 或 ANSI |
| 按章节拆分 | 把一个文件按章节拆成多个文件，每个文件一章或几章；把这些文件依次拼接就得到原文件 |
| 文本合并 | 把文件夹中的文本文件按 Windows 资源管理器的名称顺序合并成一个文件 |

引号混用时，换行修复容易把段落分错：英文直引号 " 看不出是前引号还是后引号。所以建议先用“统一引号”，再用“换行修复”。

各工具都把结果保存为新文件，不修改原文件。只有“文本合并”例外：它还会把不是 UTF-8 的源文件改写为 UTF-8，改写前默认备份为 `.bak`，这项备份可以关闭。

## 下载

在 [Releases 页面](https://github.com/pingjiang2013/text-tools/releases/latest)下载，无需安装 Python。

### Windows

下载 `TextTools.exe`，双击即可运行（适用于 64 位 Windows）。程序没有数字签名，首次运行时 Windows 可能会弹出 SmartScreen 提示。

### Mac

下载 `TextTools.dmg`，打开后把“文本工具”拖到“应用程序”文件夹（适用于搭载 Apple 芯片的 Mac，macOS 11 或更高版本）。

程序没有经过 Apple 公证，首次打开时会被 macOS 拦截。请先双击打开一次并关闭提示，再到“系统设置”→“隐私与安全性”，在页面下方点按“仍要打开”，然后输入密码确认。以后就可以正常打开。

## 从源代码运行

先安装 [uv](https://docs.astral.sh/uv/)，首次运行时它会自动下载 Python 和所需的库（这一步需要联网）。然后双击 `text_tools_gui.cmd`（Mac 上是 `text_tools_gui.command`），或者运行：

    uv run src/text_tools_gui.py

部分工具也可以在命令行中使用，例如：

    uv run src/fix_text_linebreaks.py input.txt -o output.txt

`src/concat_videos.py` 是单独的命令行脚本，用于拼接一个文件夹中的视频，需要安装 [FFmpeg](https://ffmpeg.org/)。

要自己生成 `.exe`，请在 Windows 上用 PowerShell 7 运行 `pwsh -File packaging/build_exe.ps1`；要生成 Mac 版的 `.dmg`，请在 Mac 上运行 `packaging/build_app.sh`。分发之前请先阅读[第三方声明](THIRD-PARTY-NOTICES.md)。

## 测试

    uv run --no-project --with-requirements tests/requirements-test.txt python tests/run_tests.py --all

也可以双击 `run_tests.cmd`（Windows）或 `run_tests.command`（Mac）。

## 许可证

Copyright (C) 2026 pingjiang2013

本程序是自由软件：你可以依据自由软件基金会发布的 GNU 通用公共许可证第 3 版（SPDX：`GPL-3.0-only`）的条款，重新分发和修改它。本程序不提供任何担保。许可证全文（英文）见 [LICENSE](LICENSE)。

部分章节标题规则源自采用 MIT 许可证的 Anx Reader，详见[第三方声明](THIRD-PARTY-NOTICES.md)。
