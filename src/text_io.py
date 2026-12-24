# -*- coding: utf-8 -*-
"""Reading and writing the text files the tools work on, line by line.

Reading takes a UTF-16 or UTF-32 byte order mark at its word, and otherwise
tries UTF-8 first. A file that isn't UTF-8, not even apart from a few damaged
bytes, is read by chardet's guess (when chardet is installed) or as GB18030.
Bytes the encoding can't decode are marked with U+FFFD instead of dropped.
Files are written as UTF-8, each line with its own ending.
"""

import codecs
import io
import os
import sys

try:
    from encoding_detection_and_file_reading import detect_encoding as _detect_encoding
except ModuleNotFoundError:
    _detect_encoding = None

REPLACEMENT_CHAR = "�"
# UTF-32 first: its little-endian mark starts with UTF-16's.
WIDE_BOMS = (
    (codecs.BOM_UTF32_LE, "utf-32"),
    (codecs.BOM_UTF32_BE, "utf-32"),
    (codecs.BOM_UTF16_LE, "utf-16"),
    (codecs.BOM_UTF16_BE, "utf-16"),
)
# A byte order mark is no text, but only some codecs drop it: a file read as
# utf-8 or utf-16-le, or one with two of them, still starts with this.
BYTE_ORDER_MARK = "\ufeff"
# A few bad bytes break a smaller share of a text's non-ASCII characters than
# reading it in the wrong encoding does: other text breaks at a third of them or
# more as UTF-8, and text in a single-byte encoding far more often than this as
# GB18030.
MAX_UTF8_ERROR_SHARE = 0.25
MAX_GB18030_ERROR_SHARE = 0.1


def detect_input_encoding(input_path):
    """Return chardet's guess, or None when it can't be used."""
    if _detect_encoding is None:
        print("编码检测模块不可用，只尝试 UTF-8 和 GB18030")
        return None
    return _detect_encoding(input_path)


def wide_bom_encoding(raw):
    """utf-16 or utf-32 when raw starts with that byte order mark, else None."""
    for bom, encoding in WIDE_BOMS:
        if raw.startswith(bom):
            return encoding
    return None


def decode_text(raw, candidates):
    """Decode with the first candidate that fits every byte.

    If none does, use the one that loses the least, marking each undecodable
    byte sequence with U+FFFD. Returns (text, encoding, replaced_chars).
    """
    usable = []
    for encoding in candidates:
        try:
            return raw.decode(encoding), encoding, 0
        except UnicodeDecodeError:
            usable.append(encoding)
        except LookupError:
            pass  # chardet can name a codec Python doesn't have.
    best = None
    for encoding in usable:
        text = raw.decode(encoding, errors="replace")
        replaced = text.count(REPLACEMENT_CHAR)
        if best is None or replaced < best[2]:
            best = (text, encoding, replaced)
    if best is None:
        raise ValueError(f"不支持的编码: {', '.join(candidates)}")
    return best


def is_single_byte_encoding(encoding):
    """A lone high byte decodes only in encodings with one byte per character."""
    try:
        b"\xe4".decode(encoding)
    except (UnicodeDecodeError, LookupError):
        return False
    return True


def looks_damaged(raw, encoding, max_error_share):
    """Return whether raw is text in this encoding apart from a few bad bytes."""
    text = raw.decode(encoding, errors="replace")
    non_ascii = sum(not char.isascii() for char in text)
    errors = text.count(REPLACEMENT_CHAR)
    return non_ascii > 0 and errors / non_ascii <= max_error_share


def is_utf8(raw):
    """Return whether raw is UTF-8, a few bad bytes aside."""
    try:
        raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return looks_damaged(raw, "utf-8", MAX_UTF8_ERROR_SHARE)
    return True


def read_decoded(input_path, encoding=None):
    """Read a whole file as text. Returns (text, encoding, replaced_chars).

    UTF-8 is tried first because it almost never fits text in another encoding,
    while chardet only samples the start of the file, which may be plain ASCII.
    """
    with open(input_path, "rb") as f:
        raw = f.read()
    named = encoding or wide_bom_encoding(raw)
    if named:
        candidates = [named]
    else:
        candidates = ["utf-8-sig"]
        if not is_utf8(raw):
            detected = detect_input_encoding(input_path)
            # A single-byte encoding accepts any bytes, so it would garble
            # damaged GB18030 without a single decoding error to warn about.
            if detected and not (
                is_single_byte_encoding(detected)
                and looks_damaged(raw, "gb18030", MAX_GB18030_ERROR_SHARE)
            ):
                candidates.append(detected)
            candidates.append("gb18030")
    text, used, replaced = decode_text(raw, candidates)
    text = text.lstrip(BYTE_ORDER_MARK)
    print(f"读取: {input_path} (编码: {used})")
    if replaced:
        print(
            f"警告: {replaced} 处字节无法解码，已在输出中标记为 {REPLACEMENT_CHAR}",
            file=sys.stderr,
        )
    return text, used, replaced


def read_text(input_path, encoding=None):
    """Read a file as lines ending in LF. Returns (lines, encoding, replaced_chars)."""
    text, used, replaced = read_decoded(input_path, encoding)
    return translated_lines(text), used, replaced


def read_lines(input_path, encoding=None):
    """Read a file as lines. Returns (lines, encoding, replaced_chars).

    Each line keeps its own line ending, so a line written back unchanged is
    the same as before. encoding=None detects it.
    """
    text, used, replaced = read_decoded(input_path, encoding)
    return split_lines(text), used, replaced


def split_lines(text):
    """Lines that keep their own LF, CRLF or CR."""
    return io.StringIO(text, newline="").readlines()


def translated_lines(text):
    """Lines that all end in LF, whatever they ended in, as from text-mode open()."""
    return io.StringIO(text, newline=None).readlines()


def without_ending(line):
    """A line without its LF, CRLF or CR."""
    return line.rstrip("\r\n")


def line_ending(line):
    """The LF, CRLF or CR a line ends in, "" when it has none."""
    return line[len(without_ending(line)):]


def is_blank(line):
    """Whether a line holds nothing but white space."""
    return not line.strip()


def write_lines(path, lines):
    """Write lines as UTF-8, each with the line ending it carries."""
    # newline="" keeps each line's own LF, CRLF or CR.
    with open(path, "w", encoding="utf-8", newline="") as output:
        output.writelines(lines)


def suffixed_path(input_path, suffix):
    """The output path next to input_path: book.txt becomes book<suffix>.txt.

    A name without an extension gets .txt.
    """
    base, ext = os.path.splitext(input_path)
    return f"{base}{suffix}{ext or '.txt'}"
