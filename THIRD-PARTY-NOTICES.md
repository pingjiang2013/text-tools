# 第三方声明

## Anx Reader

`src/pattern_based_title_check.py` 和 `src/title_classifier.py` 中的部分章节标题规则，以及它们的测试中的部分标题示例，源自 [Anx Reader](https://github.com/Anxcye/anx-reader) 的 TXT 分章规则，经由基于它开发的 Pagetide（代码注释中称为 book-reader）引入。Anx Reader 采用以下许可证：

> MIT License
>
> Copyright (c) 2025 Anxcye
>
> Permission is hereby granted, free of charge, to any person obtaining a copy
> of this software and associated documentation files (the "Software"), to deal
> in the Software without restriction, including without limitation the rights
> to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
> copies of the Software, and to permit persons to whom the Software is
> furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all
> copies or substantial portions of the Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
> IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
> FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
> AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
> LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
> OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
> SOFTWARE.

## 使用的库

本仓库不包含这些库；工具首次运行时由 `uv` 下载。

| 库 | 许可证 |
|---|---|
| [chardet](https://github.com/chardet/chardet) 5 | LGPL-2.1-or-later |
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) 6 | MIT |
| [darkdetect](https://github.com/albertosottile/darkdetect) | BSD-3-Clause |
| [packaging](https://github.com/pypa/packaging) | Apache-2.0 或 BSD-2-Clause |

用 `packaging/build_exe.ps1` 或 `packaging/build_app.sh` 生成的程序则包含这些库，以及 Python、Tcl/Tk 和 CustomTkinter 自带的 Roboto 字体。分发这种程序时，必须附上它们的许可证声明，遵守 LGPL 对 chardet 的要求，并按 GPL 的要求提供文本工具本身的源代码。

Releases 页面的 `TextTools.exe` 和 `TextTools.dmg` 就是这样的程序；同一页面的 `THIRD-PARTY-LICENSES.txt`（Windows 版）和 `THIRD-PARTY-LICENSES-macOS.txt`（Mac 版）收录了其中各组件的许可证全文，并附有 chardet 的源代码。
