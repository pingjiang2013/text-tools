#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.9"
# dependencies = ["chardet>=5,<6"]
# ///
"""统一引号：把各种引号换成同一种成对的弯引号或直角引号。

第一步把误放在下一行开头的英文双引号移回上一行末尾。然后把引号统一为
“” ‘’（默认）或 「」 『』：外层是 " ＂ “” 「」，内层是 ' ＇ ‘’ 『』。
直引号按出现顺序交替作为前引号和后引号；英文单词里的撇号（如 don't）不变。
写反的弯引号按位置改正。无法确定的行保持原样，并列出行号供检查。

无参数运行时浏览目录并选择 TXT 文件，默认输出为 <文件名>_fixed<扩展名>。
也支持 input.txt [output.txt] 或 input.txt -o output.txt。
输入编码自动检测（--encoding 可指定），输出为 UTF-8，换行符保持不变。
输入文件保持不变，已有输出文件会被覆盖。
"""

import argparse
import sys
from pathlib import Path
from typing import Dict, List, NamedTuple, Optional, Tuple

from text_io import read_decoded, split_lines, suffixed_path, write_lines
from util_common import configure_console, pick_txt_file, same_file

STYLES = {
    # style: (outer open, outer close, inner open, inner close)
    "curly": ("“", "”", "‘", "’"),
    "corner": ("「", "」", "『", "』"),
}
DEFAULT_STYLE = "curly"
OUTER, INNER = 0, 1
OPEN, CLOSE = "open", "close"
# Quote characters: level, and direction for the ones that show it.
STRAIGHT = {'"': OUTER, "＂": OUTER, "'": INNER, "＇": INNER}
CURLY = {"“": (OUTER, OPEN), "”": (OUTER, CLOSE), "‘": (INNER, OPEN), "’": (INNER, CLOSE)}
# Nobody types a corner bracket the wrong way round, so its direction is trusted.
CORNER = {"「": (OUTER, OPEN), "」": (OUTER, CLOSE), "『": (INNER, OPEN), "』": (INNER, CLOSE)}
LEADING_WS = " \t\u3000"
SENTENCE_END = set("。！？…!?」』”’\"'）)")
# A quote left open can't run on for longer than this before it counts as unclosed.
MAX_OPEN_LINES = 40


class QuoteResult(NamedTuple):
    output_path: Path
    encoding: str
    lines: int
    moved: int  # 移回上一行的引号数
    changed: int  # 换成统一样式的引号数
    unresolved: List[int]  # 保持原样的行（从 0 开始的下标）
    replaced: int  # 无法解码、已标记为 U+FFFD 的字符数


class Normalized(NamedTuple):
    lines: List[str]
    moved: List[int]  # 每处移动中引号原来所在行的下标
    changed: int
    changed_lines: List[int]  # 有引号被换掉的行的下标
    unresolved: List[int]


def fix_stray_quotes(lines: List[str]) -> Tuple[List[str], List[int]]:
    """Move a straight " that starts a line back to the end of the line before,
    when that line has an odd number of them.

    Returns the fixed lines and, for each move, the index of the line the quote
    was on.
    """
    result = lines.copy()
    moved = []
    for index in range(1, len(result)):
        current = result[index]
        stripped = current.lstrip()
        previous = result[index - 1]
        if not stripped.startswith('"') or previous.count('"') % 2 == 0:
            continue

        # 引号放在换行符之前，保留 LF、CRLF 或 CR。
        end = len(previous.rstrip("\r\n"))
        result[index - 1] = previous[:end] + '"' + previous[end:]
        indent_end = len(current) - len(stripped)
        result[index] = current[:indent_end] + current[indent_end + 1 :]
        moved.append(index)
    return result, moved


def is_word_char(char: Optional[str]) -> bool:
    return char is not None and char.isascii() and char.isalnum()


def quote_tokens(line: str) -> List[Tuple[int, int, str, Optional[str]]]:
    """(position, level, kind, direction) of each quote in a line.

    A straight ' next to a Latin letter or digit is an apostrophe, not a quote.
    """
    tokens = []
    for position, char in enumerate(line):
        if char in STRAIGHT:
            if char in "'＇":
                before = line[position - 1] if position else None
                after = line[position + 1] if position + 1 < len(line) else None
                if is_word_char(before) or is_word_char(after):
                    continue
            tokens.append((position, STRAIGHT[char], "straight", None))
        elif char in CURLY:
            tokens.append((position, *CURLY[char][:1], "curly", CURLY[char][1]))
        elif char in CORNER:
            tokens.append((position, *CORNER[char][:1], "corner", CORNER[char][1]))
    return tokens


def body_start(line: str) -> int:
    return len(line) - len(line.lstrip(LEADING_WS))


def ends_sentence(line: str) -> bool:
    """Whether a line ends a sentence, so an indented line after it starts a
    paragraph rather than continuing a hard-wrapped one."""
    body = line.rstrip()
    return bool(body) and body[-1] in SENTENCE_END


def is_blank(line: str) -> bool:
    return not line.strip()


def closes_quote(token: Optional[tuple], tokens: list) -> bool:
    """Whether a line's first quote at a level closes the quote left open before it.

    A curly or corner quote shows its direction. A straight one closes it when
    the line has an odd number of them at that level, so that its own quotes
    can't all pair up.
    """
    if token is None:
        return False
    if token[3] is not None:
        return token[3] == CLOSE
    straight = [t for t in tokens if t[1] == token[1] and t[2] == "straight"]
    return len(straight) % 2 == 1


def with_partners(lines: set, links: List[Tuple[int, int]]) -> set:
    """The lines, with every line joined to one of them by a quote pair, so
    that no pair is left half changed."""
    partners: Dict[int, set] = {}
    for a, b in links:
        partners.setdefault(a, set()).add(b)
        partners.setdefault(b, set()).add(a)
    result = set(lines)
    pending = list(lines)
    while pending:
        for partner in partners.get(pending.pop(), ()):
            if partner not in result:
                result.add(partner)
                pending.append(partner)
    return result


def normalize_quotes(lines: List[str], style: str = DEFAULT_STYLE) -> Normalized:
    """Fix stray quotes, then give every quote the style's paired form.

    Straight quotes alternate between opening and closing, and that order runs
    on across hard-wrapped lines. A quote still open at a blank line, or at an
    indented line after a sentence end, has ended its paragraph: that is fine
    when the next paragraph
    reopens it with a quote that shows its direction (speech running over
    several paragraphs), otherwise the line that opened it is left unchanged and
    listed. A curly quote facing the wrong way is turned by its position, but
    only in a line whose quotes then pair up; a line where they don't is left
    unchanged and listed too.
    """
    glyphs = STYLES[style]
    fixed, moved = fix_stray_quotes(lines)
    output = fixed.copy()
    unresolved = set()
    # Per level: the index of the line holding the open quote, or None.
    opener: List[Optional[int]] = [None, None]
    # Per level: whether a paragraph ended since the quote opened.
    crossed = [False, False]
    # (opening line, closing line) of each quote that runs over a line break.
    links: List[Tuple[int, int]] = []

    def close_unclosed(level: int) -> None:
        if opener[level] is not None:
            unresolved.add(opener[level])
        opener[level] = None
        crossed[level] = False

    previous = ""
    for index, line in enumerate(fixed):
        if is_blank(line):
            crossed = [True, True]
            continue
        start = body_start(line)
        tokens = quote_tokens(line)
        first: Dict[int, tuple] = {}
        for token in tokens:
            first.setdefault(token[1], token)
        for level in (OUTER, INNER):
            if opener[level] is None:
                continue
            boundary = crossed[level] or (start > 0 and ends_sentence(previous))
            if index - opener[level] > MAX_OPEN_LINES:
                close_unclosed(level)
                continue
            token = first.get(level)
            at_start = token is not None and token[0] == start
            if at_start and token[3] == OPEN:
                # The next paragraph reopens the speech: the open one may stay.
                opener[level] = None
                crossed[level] = False
            elif at_start and token[2] == "straight":
                # A line starting with " opens a quote: the earlier one never closed.
                close_unclosed(level)
            elif boundary and not closes_quote(token, tokens):
                close_unclosed(level)

        chars = list(line)
        state = [opener[OUTER] is not None, opener[INNER] is not None]
        suspect = False
        for position, level, kind, direction in tokens:
            expected = CLOSE if state[level] else OPEN
            if kind == "corner" and direction != expected:
                suspect = True
                chosen = direction
            elif kind == "curly" and direction != expected:
                suspect = True
                chosen = expected
            else:
                chosen = expected
            if chosen == CLOSE and opener[level] not in (None, index):
                links.append((opener[level], index))
            state[level] = chosen == OPEN
            opener[level] = index if chosen == OPEN else None
            crossed[level] = False
            chars[position] = glyphs[level * 2 + (0 if chosen == OPEN else 1)]

        if suspect and index in opener:
            # A turned quote is only trusted when the line's quotes pair up.
            unresolved.add(index)
            opener = [None if opener[level] == index else opener[level] for level in (OUTER, INNER)]
        else:
            output[index] = "".join(chars)
        previous = line

    for level in (OUTER, INNER):
        close_unclosed(level)
    unresolved = with_partners(unresolved, links)

    changed = 0
    changed_lines = []
    for index, (before, after) in enumerate(zip(fixed, output)):
        if index in unresolved:
            output[index] = before
            continue
        count = sum(1 for a, b in zip(before, after) if a != b)
        if count:
            changed += count
            changed_lines.append(index)
    return Normalized(output, moved, changed, changed_lines, sorted(unresolved))


def default_output_path(input_path: Path) -> Path:
    return Path(suffixed_path(input_path, "_fixed"))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "input", type=Path, nargs="?",
        help="输入文本文件；省略时浏览目录并选择文件",
    )
    parser.add_argument(
        "positional_output", type=Path, nargs="?",
        help="输出文本文件（兼容原有位置参数用法）",
    )
    parser.add_argument(
        "-o", "--output", type=Path,
        help="UTF-8 输出文本文件，默认使用 _fixed 后缀；已有文件会被覆盖",
    )
    parser.add_argument(
        "--style", choices=sorted(STYLES), default=DEFAULT_STYLE,
        help="curly：“” ‘’（默认）；corner：「」 『』",
    )
    parser.add_argument("--encoding", help="输入文件编码，例如 big5（默认自动检测）")
    args = parser.parse_args(argv)
    if args.positional_output is not None and args.output is not None:
        parser.error("输出位置参数与 -o/--output 不能同时使用。")
    args.output = args.output or args.positional_output
    return args


def process_file(input_path, output_path=None, encoding=None, style=DEFAULT_STYLE) -> QuoteResult:
    input_path = Path(input_path)
    output_path = Path(output_path) if output_path else default_output_path(input_path)
    if same_file(input_path, output_path):
        raise ValueError("输入与输出必须是不同文件，原文件需要保留。")

    text, used, replaced = read_decoded(input_path, encoding)
    lines = split_lines(text)
    result = normalize_quotes(lines, style)
    write_lines(output_path, result.lines)
    print(
        f"写入: {output_path} ({len(result.lines)} 行，移回 {len(result.moved)} 处引号，"
        f"统一 {result.changed} 个引号)"
    )
    if result.unresolved:
        numbers = "、".join(str(index + 1) for index in result.unresolved[:20])
        more = " 等" if len(result.unresolved) > 20 else ""
        print(f"无法确定、保持原样的行（{len(result.unresolved)} 行）: {numbers}{more}")
    return QuoteResult(
        output_path, used, len(result.lines), len(result.moved), result.changed,
        result.unresolved, replaced,
    )


def main(argv=None) -> int:
    configure_console()
    args = parse_args(argv)
    try:
        input_path = args.input or pick_txt_file()
        if input_path is None:
            return 1
        if not Path(input_path).is_file():
            print(f"找不到文件: {input_path}", file=sys.stderr)
            return 1
        process_file(input_path, args.output, args.encoding, args.style)
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。", file=sys.stderr)
        return 1
    except (OSError, UnicodeError, ValueError) as error:
        print(f"处理失败：{error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
