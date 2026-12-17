# Third-party notices

## Anx Reader

Some chapter-heading rules in `pattern_based_title_check.py` and
`title_classifier.py`, and some sample headings in their tests, derive from the
TXT chapter rules of [Anx Reader](https://github.com/Anxcye/anx-reader), by way
of Pagetide (called book-reader in the comments), which is based on it.
Anx Reader is used under this license:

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

## Libraries

This repository does not contain these libraries; `uv` downloads them when a
tool first runs.

| Library | License |
|---|---|
| [chardet](https://github.com/chardet/chardet) 5 | LGPL-2.1-or-later |
| [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) 6 | MIT |
| [darkdetect](https://github.com/albertosottile/darkdetect) | BSD-3-Clause |
| [packaging](https://github.com/pypa/packaging) | Apache-2.0 or BSD-2-Clause |

A program built with `build_exe.ps1` does contain them, along with Python,
Tcl/Tk and the Roboto fonts that come with CustomTkinter. Anyone who
distributes such a build must include their license notices, meet the LGPL's
terms for chardet, and provide the source of Text Tools itself, as the GPL
requires.
