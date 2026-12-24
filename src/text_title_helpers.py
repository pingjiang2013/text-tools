# -*- coding: utf-8 -*-
"""Reusable title checks for plain-text documents."""
import re

from pattern_based_title_check import pattern_based_title_check, title_pattern


LEADING_WS = " \t　"
# The indent the tools give a paragraph: two full-width spaces.
PARAGRAPH_INDENT = "　　"
SENTENCE_END = set("。！？!?…~～」』】）》”’\"'")
CONTINUATION_END = set("，,、；;：:")
DECORATION_CHARS = set("*＊-—─_=~·・.")
# pattern_based_title_check joins the parts of a split-off title with this.
TITLE_SEPARATOR = "　"
# A heading line standing alone keeps all its text when this short, after the number.
MAX_STANDALONE_TITLE_LENGTH = 30
# A heading line ending in these, or holding a full stop or quotes, carries body text.
STANDALONE_TITLE_REJECT_END = set("。.…，,、；;：:~～")
STANDALONE_TITLE_REJECT_CHARS = set("。“”「」『』")

MARKDOWN_TITLE_RE = re.compile(r"^#{1,6}\s+\S+")
LABEL_TITLE_RE = re.compile(
    r"^(?:作者|译者|原作|标题|书名|内容简介|简介|故事背景(?:和剧情简介)?|"
    r"剧情简介|说明|备注|来源)\s*[：:].*$"
)


def leading_indent(line):
    """The run of half-width spaces, full-width spaces and tabs a line starts with."""
    return line[: len(line) - len(line.lstrip(LEADING_WS))]


def _normalise_text(text):
    return text.strip()


def _ends_sentence(text):
    return bool(text) and text[-1] in SENTENCE_END


def is_markdown_title(text):
    """Return whether *text* is an ATX-style Markdown heading."""
    return bool(MARKDOWN_TITLE_RE.match(_normalise_text(text)))


def is_label_title(text):
    """Return whether *text* is a recognised metadata label line."""
    return bool(LABEL_TITLE_RE.match(_normalise_text(text)))


def is_decorative_line(text):
    """Return whether *text* contains only a decorative separator."""
    text = _normalise_text(text)
    if len(text) < 3:
        return False
    compact = "".join(ch for ch in text if not ch.isspace())
    return bool(compact) and all(ch in DECORATION_CHARS for ch in compact)


def is_short_standalone_line(text):
    """Return whether *text* is short enough to be a standalone title."""
    text = _normalise_text(text)
    if not text or len(text) > 24:
        return False
    if text[-1] in CONTINUATION_END:
        return False
    return not _ends_sentence(text)


def is_structural_title_line(text, prev_blank=False, next_blank=False):
    """Return whether *text* matches a non-chapter structural title rule."""
    text = _normalise_text(text)
    if not text:
        return False
    if is_markdown_title(text) or is_label_title(text) or is_decorative_line(text):
        return True
    return (prev_blank or next_blank) and is_short_standalone_line(text)


def is_title_line(line, prev_blank=False, next_blank=False, continues_body=False):
    """Return whether *line* is a chapter title or another structural title.

    A chapter title is what pattern_based_title_check accepts. A line its
    pattern matches but its guards reject, such as "第一回合……", is body text,
    so the short-line fallback can't make a title of it. Markdown headings,
    labels and separators are titles anywhere; a short line next to a blank
    line is one only when *continues_body* says it isn't part of a paragraph.
    """
    text = line.strip(LEADING_WS).strip()
    if not text:
        return False
    if pattern_based_title_check(text)[0]:
        return True
    if title_pattern.match(text):
        return False
    if is_structural_title_line(text):
        return True
    if continues_body:
        return False
    return is_structural_title_line(text, prev_blank=prev_blank, next_blank=next_blank)


def keeps_whole_heading(remaining_text, next_line=None):
    """Return whether text split off a heading line is really part of its title.

    pattern_based_title_check moves a long or punctuated name into the body,
    as if it were the chapter's first sentence. On a line of its own it is
    the title, unless it reads like a sentence: questions and exclamations
    still count. *next_line* is the line after the heading, None at the end
    of the text; an unindented line of text there would continue it.
    """
    text = remaining_text.strip()
    if not text:
        return False
    if next_line is not None and next_line.strip() and next_line[:1] not in LEADING_WS:
        return False
    rest = text.replace(TITLE_SEPARATOR, "")
    if len(rest) > MAX_STANDALONE_TITLE_LENGTH:
        return False
    if any(char in STANDALONE_TITLE_REJECT_CHARS for char in rest):
        return False
    return text[-1] not in STANDALONE_TITLE_REJECT_END
