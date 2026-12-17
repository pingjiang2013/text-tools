# -*- coding: utf-8 -*-
"""Write every chapter number of a book the same way: 第十二章.

Only the number part of a heading changes: "第12章 初见", "（十二）初见",
"12. 初见" and "Chapter 12 初见" keep their names, and everything else on the
line. The headings come from title_classifier, as in 标题前后空行.

A heading numbered with 章 or Chapter always changes. One with another unit or
none (第三回, 第三节, （三）, 三、, 3., 03) may be a section or a list item inside
a chapter, so it changes only where its number fits between the chapters around
it: see _fitting. In a book with no 章 at all, 回, 话 or 节 is its chapters' unit.
Volumes (第一卷, 卷二), chapters without a number (楔子) and numbers out of
sequence stay as they are.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import NamedTuple

from pattern_based_title_check import (
    CHAPTER_NUMERALS,
    CHAPTER_RANK,
    EN_HEADING_RE,
    NUMBERED_UNIT,
    UNIT_ALIASES,
    VOLUME_UNITS,
    english_heading,
    numbered_unit,
    parse_number,
)
from text_io import suffixed_path
from text_title_helpers import LEADING_WS, TITLE_SEPARATOR
from title_classifier import CHAPTER, CHAPTER_WITH_BODY, OUT_OF_SEQUENCE, classify

OUTPUT_SUFFIX = "_chapters"
CHAPTER_UNITS = {"章", "chapter"}
BRACKETS = {"（": "）", "(": ")", "【": "】", "[": "]", "［": "］", "〔": "〕"}
# The number of a heading without a unit: （三）, 【03】, 三、, 3. or 03.
PLAIN_NUMBER_RE = re.compile(
    rf"(?P<open>[{re.escape(''.join(BRACKETS))}])\s*(?P<inner>[{CHAPTER_NUMERALS}]+)\s*"
    rf"(?P<close>[{re.escape(''.join(BRACKETS.values()))}])"
    rf"|(?P<number>[{CHAPTER_NUMERALS}]+)(?P<mark>[.．、]?)"
)
DIGITS = "零一二三四五六七八九"
PLACES = ("", "十", "百", "千")


class Heading(NamedTuple):
    index: int  # Of its line.
    start: int  # Where its number part starts and ends in the line.
    end: int
    number: int
    unit: str  # 章, chapter, 回, 话 or 节; "" for a number alone.
    # How the number is written. Headings on one level share a style more often
    # than headings on two levels do.
    style: str


class NumbersResult(NamedTuple):
    lines: list  # The new lines, each with its own line ending.
    chapters: int  # Chapter headings, changed or already as they should be.
    changes: list  # (line number from 1, old line, new line) for each change.
    # (line number from 1, line) for each numbered heading that doesn't fit the
    # chapters' sequence, and for each chapter number out of sequence.
    left: list


def chinese_number(number: int) -> str:
    """12 as 十二, 105 as 一百零五, 10010 as 一万零一十."""
    if number >= 10000:
        high, low = divmod(number, 10000)
        zero = "零" if 0 < low < 1000 else ""
        rest = chinese_number(low) if low >= 20 or 0 < low < 10 else "一" + chinese_number(low)
        return chinese_number(high) + "万" + (zero + rest if low else "")
    if number < 10:
        return DIGITS[number]
    text = ""
    for place in range(3, -1, -1):
        digit = number // 10**place % 10
        if digit:
            text += DIGITS[digit] + PLACES[place]
        elif text and not text.endswith("零"):
            text += "零"
    text = text.rstrip("零")
    return text[1:] if text.startswith("一十") else text


def _unit_span(text: str, unit: str, number: int) -> tuple | None:
    """(start, end) in text of the number part numbered_unit found."""
    if unit == "chapter":
        match = EN_HEADING_RE.fullmatch(text)
        return match.start("unit"), match.end("number")
    for match in NUMBERED_UNIT.finditer(text):
        found = match.group("au") or match.group("bu") or match.group("cu")
        token = match.group("a") or match.group("b") or match.group("c")
        if (
            found
            and UNIT_ALIASES.get(found, found) == unit
            and parse_number(re.sub(r"\s", "", token)) == number
        ):
            start, end = match.span()
            before, after = text[:start].rstrip(), text[end:].lstrip()
            if before and after and BRACKETS.get(before[-1]) == after[0]:  # 【第三章】
                start, end = len(before) - 1, len(text) - len(after) + 1
            return start, end
    return None


def _heading(index: int, line: str) -> Heading | None:
    """The numbered chapter or section a title line is, or None."""
    text = line.strip(LEADING_WS).strip()
    offset = line.index(text)
    numbered = numbered_unit(index, text)
    if numbered is not None:
        if numbered.unit not in CHAPTER_RANK or numbered.number is None:
            return None
        span = _unit_span(text, numbered.unit, numbered.number)
        if span is None:
            return None
        return Heading(
            index, offset + span[0], offset + span[1], numbered.number, numbered.unit, numbered.unit
        )
    if english_heading(text) is not None:
        return None
    match = PLAIN_NUMBER_RE.match(text)
    if not match:
        return None
    if match.group("open") and BRACKETS[match.group("open")] != match.group("close"):
        return None
    token = match.group("inner") or match.group("number")
    number = parse_number(token)
    if number is None:
        return None
    script = "digits" if token.isdigit() else "han"
    style = f"{script}{match.group('open') or match.group('mark')}"
    return Heading(index, offset, offset + match.end(), number, "", style)


def _is_volume(index: int, line: str) -> bool:
    numbered = numbered_unit(index, line.strip(LEADING_WS))
    return numbered is not None and numbered.unit in VOLUME_UNITS


def _fitting(headings: list, before: int | None, after: int | None, carried: int) -> list:
    """The headings, in order between two sure chapters, that are chapters too.

    before and after are those chapters' numbers, None at the start or end of
    the book or volume; carried is the last number of the volume before. A
    style is a list inside the chapters, not their numbering, when it starts
    again, repeats numbers of another style, or runs outside before and after.
    So after 第一章, （二） is a chapter, but 一、 二、 三、 aren't. Each heading
    left must also follow the one before it, or be followed by the next number.
    """
    styles: dict = {}
    for heading in headings:
        styles.setdefault(heading.style, []).append(heading.number)
    taken: set = set()
    accepted = set()
    for style, numbers in styles.items():
        if (
            all(a < b for a, b in zip(numbers, numbers[1:]))
            and (before is None or numbers[0] > before)
            and (after is None or numbers[-1] < after)
            and not taken & set(numbers)
        ):
            accepted.add(style)
            taken.update(numbers)

    candidates = [heading for heading in headings if heading.style in accepted]
    following = [heading.number for heading in candidates[1:]] + [after]
    last = before or 0
    result = []
    for heading, upcoming in zip(candidates, following):
        number = heading.number
        follows = number == last + 1 or (not result and number == carried + 1)
        if number >= last and (follows or upcoming == number + 1):
            result.append(heading)
            last = number
    return result


def find_chapters(lines: list) -> tuple:
    """(chapter Headings, indexes of the numbered headings that aren't chapters)."""
    titles = [t for t in classify([line.rstrip("\r\n") for line in lines]) if t is not None]
    parts: list = [[]]  # The headings of each volume.
    left = []
    for title in titles:
        if title.kind not in (CHAPTER, CHAPTER_WITH_BODY):
            if title.kind == OUT_OF_SEQUENCE:
                left.append(title.first)
            continue
        line = lines[title.first].rstrip("\r\n")
        if _is_volume(title.first, line):
            parts.append([])
            continue
        heading = _heading(title.first, line)
        if heading is not None:
            parts[-1].append(heading)

    units = {heading.unit for part in parts for heading in part}
    sure = CHAPTER_UNITS
    if not units & CHAPTER_UNITS:
        sure = {next((unit for unit in CHAPTER_RANK if unit in units), None)}

    chapters = []
    for part in parts:
        carried = chapters[-1].number if chapters else 0
        sure_at = [i for i, heading in enumerate(part) if heading.unit in sure]
        for start, end in zip([-1] + sure_at, sure_at + [len(part)]):
            before = part[start].number if start >= 0 else None
            after = part[end].number if end < len(part) else None
            if before is not None and after is not None and after <= before:
                after = None  # The numbering starts again there.
            between = part[start + 1:end]
            fitting = _fitting(between, before, after, carried)
            chapters += fitting
            left += [heading.index for heading in between if heading not in fitting]
            if end < len(part):
                chapters.append(part[end])
    return chapters, sorted(left)


def _usual_separator(lines: list, chapters: list) -> str:
    """The space the book most often puts between a chapter's number and name."""
    found = Counter()
    for heading in chapters:
        rest = lines[heading.index].rstrip("\r\n")[heading.end:]
        space = rest[: len(rest) - len(rest.lstrip())]
        if space and space != rest:
            found[space] += 1
    return found.most_common(1)[0][0] if found else TITLE_SEPARATOR


def unify_chapter_numbers(lines: list) -> NumbersResult:
    """lines keep their own line endings, and so do the new lines."""
    chapters, left = find_chapters(lines)
    separator = _usual_separator(lines, chapters)
    new_lines = list(lines)
    changes = []
    for heading in chapters:
        line = lines[heading.index]
        old, rest = line[heading.start:heading.end], line[heading.end:]
        number = f"第{chinese_number(heading.number)}章"
        # The brackets or mark in "（三）初见" and "3.初见", or the change from a
        # digit in "03初见", set the name off; without them a space has to.
        if rest[:1].strip() and rest[0] not in ":：" and old[-1] not in "章回话話节節":
            number += separator
        new = line[: heading.start] + number + rest
        if new != line:
            new_lines[heading.index] = new
            changes.append((heading.index + 1, line, new))
    return NumbersResult(
        new_lines, len(chapters), changes, [(index + 1, lines[index]) for index in left]
    )


def default_output_path(input_path: str) -> str:
    return suffixed_path(input_path, OUTPUT_SUFFIX)
