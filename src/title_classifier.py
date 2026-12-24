# -*- coding: utf-8 -*-
"""Decide which lines of a plain-text book are titles, and of what kind.

This is the one place the text tools find titles. classify() walks a whole
text and labels each title line with a kind; each tool then acts on the kinds
it cares about:

    kind               example                       换行修复         标题前后空行
    CHAPTER            第一章 初见, 楔子, 第一章+初见,   own line         spaced
                       Chapter 12: The Journey,
                       斗破苍穹 第一章 陨落的天才, 上卷,
                       1. 前言, 一、概述, （一）概述, 【01】,
                       01 初见, 10初见, 3 个人去了,
                       01, 一 or [01] when numbers alone
                       are the book's chapters
    CHAPTER_WITH_BODY  第一章 初见 她推开门。           title, body      left alone
                                                     split off
    NUMBERED           2024 大事记, 1.5倍速             own line         spaced if asked
    NUMBERED_LONG      1. 所有国家机器都是既靠暴力       own line         left alone
    BARE_NUMBER        2024, 78                      own line         left alone
    STRUCTURAL         # 附录, 作者：张三, ***, 书名     own line         left alone
    OUT_OF_SEQUENCE    第九章 between 第一章, 第二章    body             body

换行修复 errs toward titles, since a missed title is merged into a paragraph;
标题前后空行 errs away from them, since a wrong one fills the book with
blank lines. 标题缩进 (title_indent) re-indents the same titles 标题前后空行
spaces.

The chapter headings are those of pattern_based_title_check, which has taken
in book-reader's former default pattern (its mixed_pattern rule) without its
false hits. A chapter number alone ("第一章") takes the name on the next line
("初见") when that line ends there: a blank, indented or title line follows, or
the text ends, or each line of the text is a paragraph of its own. An English
number ("CHAPTER I") takes a name in title case ("The Period"), joined with a
space. Numbers alone (01, 一 or [01]) are chapters only when the whole text says so:
see bare_number_chapters. A number alone right after prose broken off
mid-sentence ("打开" / "一" / "看") is a word of that sentence, not a heading.
book-reader splits TXT books with a Dart port of this module (chapter_titles.dart):
change the two together.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from typing import NamedTuple

from pattern_based_title_check import (
    BRACKETED_YEAR_RE,
    DOTTED_NUMBER_RE,
    HALF_WIDTH_DIGITS,
    NAMED_NUMBER_RE,
    PLAIN_NUMERALS,
    SPACED_NUMBER_RE,
    SPACED_TITLE_END,
    SPECIAL_TITLE_START_RE,
    ends_mid_phrase,
    english_heading,
    glued_number,
    glued_title,
    is_glued_heading,
    is_chapter_number,
    is_title_cased,
    numbered_unit,
    main_chapter_unit,
    out_of_sequence,
    parse_number,
    pattern_based_title_check,
    title_pattern,
)
from text_io import without_ending
from text_title_helpers import (
    LEADING_WS,
    SENTENCE_END,
    TITLE_SEPARATOR,
    is_structural_title_line,
    is_title_line,
    keeps_whole_heading,
    leading_indent,
)

CHAPTER = "chapter"
CHAPTER_WITH_BODY = "chapter-with-body"
NUMBERED = "numbered"
NUMBERED_LONG = "numbered-long"
BARE_NUMBER = "bare-number"
STRUCTURAL = "structural"
OUT_OF_SEQUENCE = "out-of-sequence"

LEAD_IN_PUNCTUATION = set("：:")
# Unicode leaves these widths ambiguous, but Chinese text gives them a full cell.
FULL_WIDTH_PUNCTUATION = set("…“”‘’—")
LINE_WIDTH_TOLERANCE = 2
# A paragraph's first line is this much narrower when its indent was stripped.
STRIPPED_INDENT_WIDTH = 4
# A wider indent than this is centring, which titles use and paragraphs don't.
MAX_PARAGRAPH_INDENT_WIDTH = 4
# How common one line width must be before it counts as the hard-wrap width.
MIN_WRAP_WIDTH_LINES = 3
MIN_WRAP_WIDTH_SHARE = 0.2
# A chapter name on the line after its number is no longer than this.
MAX_TITLE_NAME_LENGTH = 20
MAX_EN_TITLE_NAME_LENGTH = 60  # In English, whose words are longer.
# Blank lines allowed between a chapter number and its name.
MAX_TITLE_NAME_GAP = 1
# When each line of a text is a paragraph of its own, at least this share of
# its lines, chapter headings aside, end a sentence.
MIN_PARAGRAPH_LINE_SHARE = 0.5
# A line holding any of these is prose, not a label such as 作者：张三.
PROSE_MARKS = set("，。！？；,;")
# A line holding any of these is a sentence, not a chapter name.
TITLE_NAME_REJECT_CHARS = set("。，,！!？?；;、“”「」『』…")
# Numbers alone, such as a page number, a date or an ISBN, are no headings unless
# bare_number_chapters finds that they number the book's chapters.
BARE_NUMBER_RE = re.compile(rf"[{PLAIN_NUMERALS}\s.．、,，:：/\-]+")
BARE_CHAPTER_RE = re.compile("[0-9０-９]{1,3}")
BARE_HAN_CHAPTER_RE = re.compile("[零〇一二三四五六七八九十百]{1,5}")  # To 九百九十九.
# Square brackets round a number mark footnotes more often than chapters.
SQUARE_BRACKETS = ("[]", "［］", "〔〕")
MIN_BARE_CHAPTERS = 3
# The median chapter's display width is at least this, or the numbers are a list's.
MIN_BARE_CHAPTER_WIDTH = 200
# Numbers evenly spaced by no more than this (a full page) are page numbers.
MAX_PAGE_WIDTH = 3000
CLOSING = "”’」』\"'）)】〕］]》"
OPENING = "“‘「『\"'（(【〔［[《"


class Title(NamedTuple):
    kind: str
    first: int  # Index of the title's line.
    last: int  # Index of its last line: the name line after a chapter number.
    text: str  # The title as one line, such as "第一章　初见", without indent.
    body: str  # Text after the title on its line that is body text, or "".


class LineKind(NamedTuple):
    """What one line is on its own, apart from the lines around it."""

    kind: str
    title: str  # The title as one line, including a long name kept with it.
    body: str  # Text after the title that is body text, or "".
    number_only: bool  # Just a chapter number, like "第一章": its name may follow.


# --- Line measures, shared with fix_text_linebreaks' reflowing -----------------


def content(line):
    return line.strip(LEADING_WS)


def ends_sentence(line):
    s = content(line).rstrip()
    return bool(s) and s[-1] in SENTENCE_END


def is_wide(char):
    """Return whether a character is wide in East Asian text, such as 汉 or ！."""
    return unicodedata.east_asian_width(char) in ("W", "F")


def display_width(text):
    """Return display width, treating CJK wide characters as width 2."""
    return sum(2 if is_wide(char) or char in FULL_WIDTH_PUNCTUATION else 1 for char in text)


def has_leading_indent(line):
    return bool(line) and line[0] in LEADING_WS


def has_paragraph_indent(line):
    indent = leading_indent(line)
    return bool(indent) and display_width(indent) <= MAX_PARAGRAPH_INDENT_WIDTH


def full_line_threshold(full_width):
    """Return the width below which a line can't have been cut by hard wrapping."""
    return full_width - LINE_WIDTH_TOLERANCE - STRIPPED_INDENT_WIDTH


def most_common_width(lines):
    """Return (width, line count) for the most common width, or None if all blank.

    A tie goes to the wider width.
    """
    widths = [display_width(line) for line in lines if line.strip()]
    if not widths:
        return None
    return max(Counter(widths).items(), key=lambda item: (item[1], item[0]))


def detect_wrap_width(lines):
    """Return the width text was hard-wrapped at, or None if there's no clear one."""
    common = most_common_width(lines)
    if common is None:
        return None
    width, count = common
    nonblank = sum(bool(line.strip()) for line in lines)
    if count < max(MIN_WRAP_WIDTH_LINES, MIN_WRAP_WIDTH_SHARE * nonblank):
        return None
    return width


def next_line(lines, idx):
    """Return the line after idx, or None at the end."""
    return lines[idx + 1] if idx + 1 < len(lines) else None


# --- One line on its own ------------------------------------------------------


def _bracketed(text):
    return len(text) >= 2 and text[0] in OPENING and text[-1] in CLOSING


def _glued_kind(text, name, following):
    """The LineKind of "01初见". A long name the next line continues is wrapped text."""
    long = "，" in name or any(len(part) >= 10 for part in name.split())
    if long and name[-1] not in SPACED_TITLE_END and not keeps_whole_heading(name, following):
        return LineKind(NUMBERED_LONG, text, "", False)
    return LineKind(CHAPTER, glued_title(text, name)[0], "", False)


def classify_text(text, following=None):
    """Return the LineKind of a stripped line, or None if it's no numbered title.

    following is the next line, None at the end of the text: a long name
    stays with its number only when nothing on the next line continues it.
    Structural lines and chapter order need the text around them; classify()
    adds those.
    """
    accepted, full_title, name, remaining = pattern_based_title_check(text)
    if not accepted:
        return None
    if not title_pattern.match(text) and not SPECIAL_TITLE_START_RE.match(text):
        glued = glued_number(text)
        if glued is not None:
            return _glued_kind(text, glued[1], following)
    match = title_pattern.match(text)
    if not match or is_chapter_number(match.group(1).strip(), name or remaining):
        kind = CHAPTER
    elif BARE_NUMBER_RE.fullmatch(text) or BRACKETED_YEAR_RE.fullmatch(text):
        kind = BARE_NUMBER
    # A numbered line with more than a short name after it is most often a
    # wrapped line of body text, unless the name is in brackets: 1.〔前言〕.
    elif not remaining or _bracketed(remaining):
        kind = NUMBERED
    else:
        kind = NUMBERED_LONG
    number_only = is_chapter_number_only(full_title, name, remaining)
    body = remaining
    if keeps_whole_heading(remaining, following):
        full_title = full_title + TITLE_SEPARATOR + remaining
        body = ""
    if kind == NUMBERED and not body and DOTTED_NUMBER_RE.match(text):
        kind = CHAPTER
    if kind in (NUMBERED, NUMBERED_LONG) and not body and SPACED_NUMBER_RE.fullmatch(text):
        kind = CHAPTER
    if kind == CHAPTER and body:
        if match and NAMED_NUMBER_RE.fullmatch(match.group(1).strip()):
            # Text run on from 【01】 or （1） is more often a list item than a
            # chapter, unless it is a name in quotes: （1）“概述”.
            kind = NUMBERED if _bracketed(body) else NUMBERED_LONG
        else:
            kind = CHAPTER_WITH_BODY
    return LineKind(kind, full_title, body, number_only)


# --- The lines around it --------------------------------------------------------


def continues_wrapped_body(lines, idx, wrap_width, prev_was_title, not_titles=frozenset()):
    """Return whether a line touching one blank line is part of a wrapped paragraph.

    Such a line looks like a short title, but it is really the first or last
    physical line of a paragraph that was cut by hard wrapping. not_titles
    holds the indexes of lines that look like titles but aren't.
    """
    line = lines[idx]
    prev_blank = idx == 0 or lines[idx - 1].strip() == ""
    next_blank = idx == len(lines) - 1 or lines[idx + 1].strip() == ""
    if prev_blank == next_blank:
        return False  # Isolated, or inside a block: no title question to settle.

    if next_blank:
        # The last line, if the line before it was left unfinished.
        return not prev_was_title and not ends_sentence(lines[idx - 1])

    following = lines[idx + 1]
    if idx + 1 not in not_titles and is_title_line(following):
        return False
    if has_paragraph_indent(line) and not has_leading_indent(following):
        return True
    return (
        wrap_width is not None
        and display_width(line) >= full_line_threshold(wrap_width)
    )


def wraps_into_next_line(lines, idx, wrap_width):
    """Return whether a line was cut by hard wrapping and goes on in the next one.

    It was when it fills the wrap width, leaves its sentence unfinished, and
    an unindented line follows straight after it.
    """
    following = next_line(lines, idx)
    return (
        wrap_width is not None
        and display_width(lines[idx]) >= full_line_threshold(wrap_width)
        and not ends_sentence(lines[idx])
        and following is not None
        and following.strip() != ""
        and not has_leading_indent(following)
    )


def is_chapter_number_only(full_title, title_name, remaining_text):
    """Return whether a pattern title is just a number, like "第一章" or "楔子".

    Only an unmistakable chapter number takes the next line as its name: a
    bare "1" or "一、" may be a page number or a list item.
    """
    if title_name or remaining_text:
        return False
    return is_chapter_number(full_title)


def title_name_separator(number_line):
    """What joins a chapter number to its name: "第一章　初见", "CHAPTER I The Period"."""
    return " " if english_heading(content(number_line).strip()) is not None else TITLE_SEPARATOR


def looks_like_title_name(line, wrap_width, english=False):
    """Return whether a line can be the name belonging to a chapter number.

    english is whether the number is English ("CHAPTER I"): then a name in
    Latin letters may be longer but must be in title case, which a sentence
    such as "It was a cold day." isn't.
    """
    text = content(line).strip()
    english = english and not any(is_wide(char) for char in text)
    if not text or len(text) > (MAX_EN_TITLE_NAME_LENGTH if english else MAX_TITLE_NAME_LENGTH):
        return False
    if english and (not is_title_cased(text) or ends_mid_phrase(text)):
        return False
    if any(char in TITLE_NAME_REJECT_CHARS for char in text):
        return False
    if text[-1] in LEAD_IN_PUNCTUATION or ends_sentence(text):
        return False
    if pattern_based_title_check(text)[0] or title_pattern.match(text):
        return False
    if is_structural_title_line(text):
        return False  # Markdown heading, label or separator: a line of its own.
    # A full-width line is the start of a hard-wrapped paragraph.
    return wrap_width is None or display_width(line) < full_line_threshold(wrap_width)


def find_title_name(
    lines, idx, wrap_width, not_titles=frozenset(), english=False, each_line_a_paragraph=None
):
    """Return the index of the chapter name following a number at idx, or None.

    english is as for looks_like_title_name, each_line_a_paragraph as for
    ends_title_name.
    """
    gap = 0
    for next_idx in range(idx + 1, len(lines)):
        if lines[next_idx].strip() == "":
            gap += 1
            if gap > MAX_TITLE_NAME_GAP:
                return None
            continue
        if looks_like_title_name(lines[next_idx], wrap_width, english) and ends_title_name(
            lines, next_idx, not_titles, each_line_a_paragraph
        ):
            return next_idx
        return None
    return None


def ends_title_name(lines, idx, not_titles=frozenset(), each_line_a_paragraph=None):
    """Return whether the line after a possible name lets it end there.

    An unindented line straight after it would be the rest of its paragraph,
    unless each line of the text is a paragraph of its own. each_line_a_paragraph,
    when given, answers that; it is asked only when needed, since it reads the
    whole text.
    """
    if idx == len(lines) - 1:
        return True
    following = lines[idx + 1]
    return (
        following.strip() == ""
        or has_leading_indent(following)
        or (idx + 1 not in not_titles and is_title_line(following))
        # Among paragraphs, a line ending like one is a paragraph too, not a
        # name: "Call me Ishmael."
        or (
            each_line_a_paragraph is not None
            and not ends_paragraph(lines[idx])
            and each_line_a_paragraph()
        )
    )


def ends_paragraph(line):
    """Return whether a line ends a sentence, an English full stop included."""
    return ends_sentence(line) or content(line).rstrip().endswith(".")


def follows_cut_off_prose(lines, idx):
    """Return whether a line sits inside prose broken off mid-sentence.

    A number alone between such a line and the next, as in "打开" / "一" /
    "看", is a word of that sentence: a heading never follows a sentence cut
    off. A label such as 作者：张三 holds no prose marks, so a section number
    after one stays; and so does a page number left between two pages, which
    a blank line follows.
    """
    if idx == 0 or idx + 1 >= len(lines) or not lines[idx + 1].strip():
        return False
    previous = content(lines[idx - 1]).strip()
    return (
        bool(previous)
        and not ends_paragraph(previous)
        and any(char in PROSE_MARKS for char in previous)
    )


def lines_are_paragraphs(lines, wrap_width):
    """Return whether each line of the text is a paragraph of its own.

    It is when the text isn't hard-wrapped and at least half its lines,
    chapter headings aside, end a sentence (ends_paragraph). A line broken off
    mid-sentence doesn't, so text broken at arbitrary points isn't taken for
    paragraphs.
    """
    if wrap_width is not None:
        return False
    body = [
        line
        for line in lines
        if content(line).strip() and not pattern_based_title_check(content(line).strip())[0]
    ]
    finished = sum(1 for line in body if ends_paragraph(line))
    return bool(body) and finished >= MIN_PARAGRAPH_LINE_SHARE * len(body)


def numbered_titles(lines):
    """Return the Numbered of each title with a unit and number, such as 第一章."""
    numbered = []
    for idx, line in enumerate(lines):
        text = content(line).strip()
        if text and pattern_based_title_check(text)[0]:
            title = numbered_unit(idx, text)
            if title is not None:
                numbered.append(title)
    return numbered


def chapters_out_of_sequence(lines):
    """Return the indexes of chapter titles whose number breaks the sequence."""
    return frozenset(out_of_sequence(numbered_titles(lines)))


def glued_number_chapters(lines):
    """Return {index: LineKind} for lines like "10月的雨" that follow on from 09.

    01初见 and 10初见 are headings by themselves. With a date or counting word
    after an unpadded number, the line is one only as the next number, at least
    as many digits long.
    """
    chapters = {}
    last = None  # The last heading's digits.
    for idx, line in enumerate(lines):
        text = content(line).strip()
        glued = glued_number(text)
        if glued is None:
            continue
        number, name = glued
        heading = is_glued_heading(number, name)
        if not heading and (
            last is None or len(number) < len(last) or int(number) != int(last) + 1
        ):
            continue
        kind = _glued_kind(text, name, next_line(lines, idx))
        if kind.kind != CHAPTER:
            continue
        last = number
        if not heading:
            chapters[idx] = kind
    return chapters


def _mostly(count, total):
    return 4 * count >= 3 * total


def _evenly_spaced(sizes):
    """Whether three quarters of sizes are within a quarter of their median."""
    median = sorted(sizes)[len(sizes) // 2]
    return _mostly(sum(1 for size in sizes if 4 * abs(size - median) <= median), len(sizes))


def bare_number_chapters(lines, wrap_width):
    """Return the indexes of lines like "01", "一" or "[01]" that number the book's chapters.

    Numbers without brackets are tried first, then each kind of square bracket;
    in each, digits before Chinese numerals. A book's chapters are in one style,
    so sections 一, 二 inside chapters 1, 2 don't count against them.
    """
    numbers = {(brackets, han): [] for brackets in ("", *SQUARE_BRACKETS) for han in (False, True)}
    for idx, line in enumerate(lines):
        text = content(line).strip()
        brackets = text[:1] + text[-1:]
        if brackets in SQUARE_BRACKETS:
            text = text[1:-1]
        else:
            brackets = ""
        if BARE_CHAPTER_RE.fullmatch(text):
            numbers[brackets, False].append((idx, text.translate(HALF_WIDTH_DIGITS)))
        elif BARE_HAN_CHAPTER_RE.fullmatch(text):
            numbers[brackets, True].append((idx, text))
    for found in numbers.values():
        chapters = _numbers_as_chapters(lines, wrap_width, found)
        if chapters:
            return chapters
    return frozenset()


def _padded_alike(tokens):
    """Return whether digits are all zero-padded to one width, or none are."""
    pad = len(tokens[0])  # 1 for "1", so "10" is unpadded.
    return not tokens[0].isascii() or all(
        token == str(int(token)).zfill(pad) for token in tokens
    )


def _counts_up(numbers):
    """Return whether numbers count up from 0 or 1 without gaps."""
    return numbers[0] <= 1 and numbers == list(range(numbers[0], numbers[0] + len(numbers)))


def _explicit_chapters(lines):
    """Return {index: number} for the headings like 第一章 or Chapter 1, in sequence."""
    numbered = numbered_titles(lines)
    unit = main_chapter_unit(numbered)
    if unit is None:
        return {}
    rejected = out_of_sequence(numbered)
    return {
        title.index: title.number
        for title in numbered
        if title.unit == unit and title.number is not None and title.index not in rejected
    }


def _fits_among(numbers, explicit):
    """Return whether numbers alone, {index: number}, carry on the explicit chapters.

    一 二 三 第六章 第七章 八 九 is one book's numbering, though 四 and 五 are missing.
    Each run of numbers between two explicit chapters counts up and lies between
    theirs. It starts after the one before, ends before the one after, or
    starts the book at 0 or 1; and each number is next to the one before or after
    it. So the sections 一, 二, 三 inside 第一章 don't fit.
    """
    runs = [(None, [])]  # (the explicit chapter's number before, the run)
    for idx in sorted({**numbers, **explicit}):
        if idx in explicit:
            runs.append((explicit[idx], []))
        else:
            runs[-1][1].append(numbers[idx])
    for (before, run), (after, _) in zip(runs, runs[1:] + [(None, [])]):
        if not run:
            continue
        sequence = [n for n in (before, *run, after) if n is not None]
        if any(a >= b for a, b in zip(sequence, sequence[1:])):
            return False
        starts = run[0] <= 1 if before is None else run[0] == before + 1
        if not starts and run[-1] + 1 != after:
            return False
        if any(n - 1 not in sequence and n + 1 not in sequence for n in run):
            return False
    return True


def _numbers_as_chapters(lines, wrap_width, found):
    """Return the indexes in found, [(index, number)], if they number the chapters.

    All the numbers up to 999 in one style alone on a line are, or none. There are at
    least three, with digits padded alike. They count up from 0 or 1 without gaps, or,
    in a text with 第一章 or Chapter 1, fit among those (see _fits_among). Sentences of
    body text follow each, and the text before most of the later headings is finished,
    as it isn't at a page's end. Numbers evenly spaced about a page apart are page
    numbers.
    """
    if len(found) < MIN_BARE_CHAPTERS or not _padded_alike([token for _, token in found]):
        return frozenset()
    numbers = {idx: parse_number(token) for idx, token in found}
    explicit = _explicit_chapters(lines)
    if not (_fits_among(numbers, explicit) if explicit else _counts_up(list(numbers.values()))):
        return frozenset()

    indexes = [idx for idx, _ in found]
    headings = sorted({*indexes, *explicit, len(lines)})
    ends = dict(zip(headings, headings[1:]))  # Where each chapter's text ends.
    widths, counts, followed, finished = [], [], 0, 0
    for first in indexes:
        end = ends[first]
        body = [line for line in lines[first + 1:end] if content(line).strip()]
        if not any(ends_paragraph(line) for line in body):
            return frozenset()
        widths.append(sum(display_width(content(line).strip()) for line in body))
        counts.append(len(body))
        if end < len(lines):
            followed += 1
            finished += ends_paragraph(body[-1])
    if sorted(widths)[len(widths) // 2] < MIN_BARE_CHAPTER_WIDTH:
        return frozenset()
    if not _mostly(finished, followed):
        return frozenset()
    # The last page may be cut short, so it says nothing about the spacing.
    widths, counts = widths[:-1], counts[:-1]
    if sorted(widths)[len(widths) // 2] <= MAX_PAGE_WIDTH and (
        _evenly_spaced(widths) or (wrap_width is not None and _evenly_spaced(counts))
    ):
        return frozenset()
    return frozenset(indexes)


# --- The whole text -------------------------------------------------------------


def classify(lines):
    """Return a list as long as lines: a Title where a title starts, else None.

    lines have no line endings. A chapter number alone takes the name on the
    next line, so its Title runs to that line, and the name line itself and
    any blank line before it get None.
    """
    wrap_width = detect_wrap_width(lines)
    not_titles = chapters_out_of_sequence(lines)
    bare_chapters = bare_number_chapters(lines, wrap_width)
    glued_chapters = glued_number_chapters(lines)
    paragraphs = None  # Worked out the first time a chapter name needs it.

    def each_line_a_paragraph():
        nonlocal paragraphs
        if paragraphs is None:
            paragraphs = lines_are_paragraphs(lines, wrap_width)
        return paragraphs

    titles = [None] * len(lines)
    prev_was_title = False
    skip_until = -1
    for idx, line in enumerate(lines):
        if idx <= skip_until:
            continue  # The name of the chapter number above.
        text = content(line).strip()
        if not text:
            prev_was_title = False
            continue
        if idx in not_titles:
            titles[idx] = Title(OUT_OF_SEQUENCE, idx, idx, text, "")
            prev_was_title = False
            continue

        bare_chapter = idx in bare_chapters
        line_kind = classify_text(text, next_line(lines, idx))
        if line_kind is None:
            line_kind = glued_chapters.get(idx)
        if line_kind is None and bare_chapter:
            line_kind = LineKind(CHAPTER, text, "", True)  # [01]
        if (
            line_kind is not None
            and line_kind.kind == NUMBERED_LONG
            and wraps_into_next_line(lines, idx, wrap_width)
        ):
            prev_was_title = False
            continue  # "6 月的H 市已经开始…" cut by hard wrapping.
        if (
            line_kind is not None
            and line_kind.kind == BARE_NUMBER
            and not bare_chapter
            and follows_cut_off_prose(lines, idx)
        ):
            prev_was_title = False
            continue  # The 一 of "打开" / "一" / "看".
        if line_kind is not None:
            last = idx
            title = line_kind.title
            if line_kind.number_only or bare_chapter:
                # Either language may follow "01"; a Latin name needs title case.
                english = bare_chapter or english_heading(title) is not None
                name_idx = find_title_name(
                    lines, idx, wrap_width, not_titles, english, each_line_a_paragraph
                )
                if (
                    name_idx is not None
                    and name_idx not in bare_chapters
                    and name_idx not in glued_chapters
                ):
                    name = content(lines[name_idx]).strip()
                    title = title + title_name_separator(title) + name
                    last = skip_until = name_idx
            kind = CHAPTER if bare_chapter else line_kind.kind
            titles[idx] = Title(kind, idx, last, title, line_kind.body)
            prev_was_title = not line_kind.body
            continue

        prev_blank = idx == 0 or lines[idx - 1].strip() == ""
        next_blank = idx == len(lines) - 1 or lines[idx + 1].strip() == ""
        continues_body = continues_wrapped_body(
            lines, idx, wrap_width, prev_was_title, not_titles
        )
        if is_title_line(
            line, prev_blank=prev_blank, next_blank=next_blank, continues_body=continues_body
        ):
            titles[idx] = Title(STRUCTURAL, idx, idx, text, "")
            prev_was_title = True
            continue
        prev_was_title = False
    return titles


def find_titles(lines, kinds=None):
    """(the Titles of these kinds in order, the indexes of chapter titles out of sequence).

    lines may have line endings. kinds=None takes every kind; a chapter number
    out of sequence is body text whatever the kinds are.
    """
    titles = []
    rejected = []
    for title in classify([without_ending(line) for line in lines]):
        if title is None:
            continue
        if title.kind == OUT_OF_SEQUENCE:
            rejected.append(title.first)
        elif kinds is None or title.kind in kinds:
            titles.append(title)
    return titles, rejected
