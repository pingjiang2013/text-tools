#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 转换编码 tool of the 文本工具 window.

Run with ``uv run convert_encoding_gui.py`` to open the window at this tool.
The file is read with the window's encoding, then saved in the chosen one:
UTF-8, UTF-16, UTF-32 or UCS-2, each Unicode one with or without a byte order
mark and UTF-16, UTF-32 and UCS-2 in little-endian (LE) or big-endian (BE)
order; ANSI (the system locale's code page, such as GBK on a Chinese system),
GB18030, Big5 or Shift-JIS. UCS-2 is UTF-16 without surrogate pairs, so it
holds only the characters up to U+FFFF. Notepad's "UTF-16 LE" is UTF-16 LE
with a byte order mark. The text and its line endings are kept as they are. A
character the chosen encoding can't hold is replaced by the closest one it
can: ﬁ by fi, é by e, ￡ by £, € by EUR, and anything with no alternative, such
as an emoji, by 〓 (? where there's no 〓). The preview lists every line with
replacements and marks them, and the status says how many there are, before
anything is saved. Nothing is written until Save is pressed, an existing output
file needs confirming, and the input file is never modified.
"""

from __future__ import annotations

import codecs
import sys
import tkinter as tk
import unicodedata
from typing import NamedTuple

import customtkinter as ctk

import gui_panel
from gui_common import HOVER, WARNING, form_label
from gui_panel import (
    PREVIEW_LINE_CHARS,
    PREVIEW_LINES,
    PreviewPanel,
    clip_line,
    clip_lines,
    file_summary,
    left_out,
    line_of_original,
    option_menu,
    set_text,
    size_text,
)
from text_io import split_lines, suffixed_path

TOOL = "convert-encoding"
SUBS_SHOWN = 8  # Substitutions named per line, and in the status.
MARK_TAG = "substituted"
LOCALE_SYSTEM_DEFAULT = 0x0800
LOCALE_IDEFAULTANSICODEPAGE = 0x1004

# Names of the usual Windows ANSI code pages.
ANSI_NAMES = {
    "cp936": "GBK",
    "cp950": "Big5",
    "cp932": "Shift-JIS",
    "cp949": "韩文",
    "cp1252": "西欧",
}


class Target(NamedTuple):
    codec: str
    bom: bytes
    suffix: str  # Added to the output file name.
    read_as: str = gui_panel.AUTO_ENCODING  # How to read the saved file back.


def _ucs2_codec(name: str, utf16: str) -> codecs.CodecInfo:
    """UCS-2: UTF-16 that refuses the characters past U+FFFF."""
    base = codecs.lookup(utf16)

    def encode(text: str, errors: str = "strict"):
        for index, char in enumerate(text):
            if ord(char) > 0xFFFF:
                raise UnicodeEncodeError(
                    name, text, index, index + 1, "UCS-2 只能保存 U+FFFF 以内的字符"
                )
        return base.encode(text, errors)

    return codecs.CodecInfo(encode, base.decode, name=name)


def _search_ucs2(name: str):
    # Search functions get the name in lower case, with - and spaces as _.
    utf16 = {"ucs_2_le": "utf-16-le", "ucs_2_be": "utf-16-be"}.get(name.replace("-", "_"))
    return _ucs2_codec(name.replace("_", "-"), utf16) if utf16 else None


codecs.register(_search_ucs2)


def ansi_codec() -> str:
    """The codec of the Windows system locale's ANSI code page, such as cp936.

    It is read from the locale rather than GetACP, which says UTF-8 when
    "Beta: Use Unicode UTF-8" is on, while ANSI files are still GBK to the
    programs that want them. Elsewhere it is GBK, as on a Chinese PC.
    """
    if sys.platform == "win32":
        import ctypes

        buffer = ctypes.create_unicode_buffer(8)
        if ctypes.windll.kernel32.GetLocaleInfoW(
            LOCALE_SYSTEM_DEFAULT, LOCALE_IDEFAULTANSICODEPAGE, buffer, len(buffer)
        ):
            page = buffer.value
            # 0 means a Unicode-only locale, with no ANSI page of its own.
            if page.isdigit() and page not in ("0", "65001"):
                try:
                    codecs.lookup(f"cp{page}")
                except LookupError:
                    pass
                else:
                    return f"cp{page}"
    return "cp936"


# (label, codec, file name suffix, how a file without a byte order mark is read),
# each written in LE and BE order, with and without the mark.
WIDE_FORMS = (
    ("UTF-16", "utf-16", "utf16", "UTF-16"),
    ("UTF-32", "utf-32", "utf32", "UTF-32"),
    ("UCS-2", "ucs-2", "ucs2", "UTF-16"),
)
BOMS = {
    ("utf-16", "le"): codecs.BOM_UTF16_LE,
    ("utf-16", "be"): codecs.BOM_UTF16_BE,
    ("utf-32", "le"): codecs.BOM_UTF32_LE,
    ("utf-32", "be"): codecs.BOM_UTF32_BE,
}
BOM_LABEL = "（带 BOM）"


def wide_targets() -> dict:
    targets = {}
    for label, codec, suffix, family in WIDE_FORMS:
        bom_family = "utf-32" if family == "UTF-32" else "utf-16"
        for order in ("le", "be"):
            name, upper = f"{label} {order.upper()}", order.upper()
            target_codec = f"{codec}-{order}"
            bom = BOMS[bom_family, order]
            targets[name + BOM_LABEL] = Target(
                target_codec, bom, f"{suffix}{order}bom", family
            )
            targets[name] = Target(target_codec, b"", f"{suffix}{order}", f"{family} {upper}")
    return targets


def build_targets(ansi: str) -> dict:
    return {
        "UTF-8": Target("utf-8", b"", "utf8", "UTF-8"),
        "UTF-8" + BOM_LABEL: Target("utf-8", codecs.BOM_UTF8, "utf8bom", "UTF-8"),
        **wide_targets(),
        # GB18030 reads GBK too.
        f"ANSI（{ANSI_NAMES.get(ansi, ansi)}）": Target(
            ansi, b"", "ansi", "GB18030" if ansi == "cp936" else gui_panel.AUTO_ENCODING
        ),
        "GB18030": Target("gb18030", b"", "gb18030", "GB18030"),
        "Big5": Target("big5", b"", "big5", "Big5"),
        "Shift-JIS": Target("cp932", b"", "sjis", "Shift-JIS"),
    }


TARGETS = build_targets(ansi_codec())
DEFAULT_TARGET = "UTF-8"


# Last resorts, in order, for a character with no closer alternative. 〓 is
# the usual mark for a missing character in Chinese and Japanese text.
PLACEHOLDERS = ("〓", "?")
# Alternatives Unicode normalization doesn't give.
SPELLED = {"€": "EUR", "₩": "W", "₹": "Rs", "₽": "RUB", "₺": "TL", "₫": "d"}
# Full-width forms of the symbols outside ASCII (U+FFE0 to U+FFE6).
FULL_WIDTH_SYMBOLS = dict(zip("¢£¬¯¦¥₩", "￠￡￢￣￤￥￦"))


class ChangedLine(NamedTuple):
    number: int  # From 1.
    line: str  # As read.
    converted: str  # With the substitutions made.
    subs: list  # (character, alternative) pairs, each character once, in order.
    spans: list  # (start, end) of each alternative in converted.


class ConvertResult(NamedTuple):
    lines: list  # Every line of the input, each with its own line ending.
    data: bytes  # The encoded file.
    changed: list  # ChangedLine for each line with substituted characters.

    @property
    def replaced_count(self) -> int:
        """How many characters were substituted, counting repeats."""
        return sum(len(line.spans) for line in self.changed)

    def substitutions(self) -> dict:
        """{character: alternative} for every substituted character, in order."""
        return {char: alt for line in self.changed for char, alt in line.subs}


def encodable(text: str, codec: str) -> bool:
    try:
        text.encode(codec)
    except UnicodeEncodeError:
        return False
    return True


def width_counterpart(char: str) -> str:
    """The full-width form of a half-width character, or the other way round."""
    code = ord(char)
    if 0x21 <= code <= 0x7E:
        return chr(code + 0xFEE0)
    if 0xFF01 <= code <= 0xFF5E:
        return chr(code - 0xFEE0)
    if char in FULL_WIDTH_SYMBOLS:
        return FULL_WIDTH_SYMBOLS[char]
    return {"　": " ", " ": "　"}.get(char, "")


def without_marks(char: str) -> str:
    """The character with its accents taken off, such as e for é."""
    decomposed = unicodedata.normalize("NFKD", char)
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def alternative(char: str, codec: str) -> str:
    """The closest text to char that codec can hold."""
    candidates = [
        unicodedata.normalize("NFKC", char),  # ﬁ to fi, ™ to TM, ① to 1.
        width_counterpart(char),
        without_marks(char),
        SPELLED.get(char, ""),
    ]
    for candidate in candidates:
        if candidate and candidate != char and encodable(candidate, codec):
            return candidate
    # Accents on their own, zero-width joiners and emoji variation selectors.
    if unicodedata.category(char) in ("Mn", "Me", "Cf"):
        return ""
    for placeholder in PLACEHOLDERS:
        if encodable(placeholder, codec):
            return placeholder
    return ""


def substitute_line(number: int, line: str, codec: str, cache: dict) -> ChangedLine:
    parts, subs, spans = [], [], []
    position = 0
    for char in line:
        if char not in cache:
            cache[char] = None if encodable(char, codec) else alternative(char, codec)
        alt = cache[char]
        if alt is None:
            parts.append(char)
            position += len(char)
            continue
        if (char, alt) not in subs:
            subs.append((char, alt))
        parts.append(alt)
        spans.append((position, position + len(alt)))
        position += len(alt)
    return ChangedLine(number, line, "".join(parts), subs, spans)


def convert(text: str, target: Target) -> ConvertResult:
    """Encode text, putting the closest alternative for any character the
    encoding can't hold."""
    lines = split_lines(text)
    try:
        return ConvertResult(lines, target.bom + text.encode(target.codec), [])
    except UnicodeEncodeError:
        pass
    converted, changed, cache = [], [], {}
    for number, line in enumerate(lines, 1):
        if encodable(line, target.codec):
            converted.append(line)
            continue
        changed_line = substitute_line(number, line, target.codec, cache)
        changed.append(changed_line)
        converted.append(changed_line.converted)
    data = target.bom + "".join(converted).encode(target.codec)
    return ConvertResult(lines, data, changed)


def default_output_path(input_path: str, label: str) -> str:
    return suffixed_path(input_path, f"_{TARGETS[label].suffix}")


def show_char(char: str) -> str:
    if not char:
        return "（删除）"
    if char == " ":
        return "空格"
    if char == "　":
        return "全角空格"
    # Other spaces, invisible characters and the replacement character are
    # easier to find by code point.
    if char == "�" or char.isspace() or not char.isprintable():
        return f"U+{ord(char):04X}"
    return char


def substitution_text(subs, limit: int) -> str:
    """Pairs such as "😀→〓、€→EUR", the first limit of them."""
    pairs = [f"{show_char(char)}→{show_char(alt)}" for char, alt in subs]
    text = "、".join(pairs[:limit])
    if len(pairs) > limit:
        text += f" 等 {len(pairs)} 种"
    return text


def changed_lines_preview(changed: list):
    """The text of the changes pane, and the (row, start, end) to mark, rows from 1."""
    rows, marks = [], []
    for line in changed[:PREVIEW_LINES]:
        rows.append(f"第 {line.number} 行：{substitution_text(line.subs, SUBS_SHOWN)}")
        rows.append(f"    {clip_line(line.converted)}")
        for start, end in line.spans:
            if start < end <= PREVIEW_LINE_CHARS:  # The rest of the line isn't shown.
                marks.append((len(rows), start + 4, end + 4))
    return "\n".join(rows) + left_out(len(changed), "行", "列出"), marks


def preview_summary(encoding: str, label: str, result: ConvertResult) -> str:
    summary = (
        f"{file_summary(encoding, len(result.lines))}，"
        f"转为 {label} 后 {size_text(len(result.data))}"
    )
    if not result.changed:
        return summary
    return (
        f"{summary}。有 {result.replaced_count} 个字符（{len(result.changed)} 行）"
        f"无法用 {label} 保存，将替换为相近字符："
        f"{substitution_text(result.substitutions().items(), SUBS_SHOWN)}"
    )


def write_bytes(path: str, data: bytes) -> None:
    with open(path, "wb") as output:
        output.write(data)


class Panel(PreviewPanel):
    key = TOOL
    title = "转换编码"
    description = "把文本另存为 UTF-8、UTF-16、UTF-32、UCS-2（可选 LE/BE、带或不带 BOM）、ANSI 等编码，内容和换行符不变"
    working = "正在转换…"

    def build_form(self, form) -> None:
        self.target = tk.StringVar(value=DEFAULT_TARGET)
        form_label(form, self.fonts, "转换为", 0)
        self.target_menu = option_menu(
            form, self.fonts, list(TARGETS), self.target, 200, lambda _label: self._target_changed()
        )
        self.target_menu.grid(row=0, column=1, sticky="w", pady=(14, 6))
        self.output_row(form, 1)
        form.grid_rowconfigure(2, minsize=8)

    def busy_widgets(self) -> list:
        return [*super().busy_widgets(), self.target_menu]

    def _target_changed(self) -> None:
        if self.document is not None:
            self.fill_output()  # The suggested name goes with the target.
            self.refresh()

    def options(self) -> tuple:
        return (self.target.get(),)

    @property
    def shown_target(self) -> str:
        """The label of the target the preview was made for."""
        return self.shown_options[0]

    def make(self, document, label: str) -> ConvertResult:
        return convert(document.text, TARGETS[label])

    def default_output(self, input_path: str) -> str:
        return default_output_path(input_path, self.target.get())

    def write(self, path: str, document, result: ConvertResult) -> None:
        write_bytes(path, result.data)

    def build_results(self, results) -> None:
        self.original_box, self.changes_box = self.text_boxes(
            results,
            ("原文", line_of_original),
            ("替换的字符（转换后的行，替换处已标出）", None),
        )

    def fill_boxes(self, result: ConvertResult) -> None:
        set_text(self.original_box, clip_lines(result.lines))
        if result.changed:
            text, marks = changed_lines_preview(result.changed)
            set_text(self.changes_box, text)
            self._mark(marks)
        else:
            set_text(
                self.changes_box, f"没有需要替换的字符，全部都能用 {self.shown_target} 保存"
            )

    def _mark(self, marks: list) -> None:
        dark = ctk.get_appearance_mode() == "Dark"
        box = self.changes_box
        box.tag_config(
            MARK_TAG,
            foreground=WARNING[1] if dark else WARNING[0],
            background=HOVER[1] if dark else HOVER[0],
            underline=True,
        )
        for row, start, end in marks:
            box.tag_add(MARK_TAG, f"{row}.{start}", f"{row}.{end}")

    def summary(self, result: ConvertResult) -> str:
        return preview_summary(self.document.encoding, self.shown_target, result)

    def save_text(self, result: ConvertResult) -> str:
        if result.changed:
            return f"替换 {result.replaced_count} 个字符并保存"
        return f"转为 {self.shown_target} 并保存"

    def saved_note(self, result: ConvertResult) -> str:
        note = f"{self.shown_target}，{size_text(len(result.data))}"
        if result.changed:
            note += f"，替换了 {result.replaced_count} 个字符"
        return note

    def saved_encoding(self) -> str:
        return TARGETS[self.shown_target].read_as

    def show_preview(self, result: ConvertResult, options: tuple) -> None:
        super().show_preview(result, options)
        self._warn_of_changes(result)

    def show_saved(self, path: str, document, result: ConvertResult) -> None:
        super().show_saved(path, document, result)
        self._warn_of_changes(result)

    def _warn_of_changes(self, result: ConvertResult) -> None:
        """Make the status a warning when characters are replaced."""
        if result.changed:
            self.set_status(self.status(), WARNING)


def main() -> int:
    return gui_panel.launch(TOOL)


if __name__ == "__main__":
    sys.exit(main())
