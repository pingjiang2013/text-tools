# -*- coding: utf-8 -*-
"""
util_common.py
===============
跨脚本共用的交互式输入助手（ask_text/ask_dir/list_candidate_files/pick_file/pick_txt_file/pick_files/ask_yes_no），
判断两个路径是否同一文件的 same_file，检查输出路径的 check_output_path/check_output_file
（路径不能用时抛出 FormError），
处理单个文件的命令行工具共用的参数（add_input_arguments/add_output_argument/positive_int）
和运行方式（run_file_tool/run_reporting_errors/print_out_of_sequence），
以及让控制台输出 UTF-8 的 configure_console。
"""
import argparse
import os
import re
import sys


# ================= 交互式输入 =================
def _input_unquoted(prompt):
    """读一行输入，去掉首尾空格，以及粘贴的路径两端可能带的引号。"""
    return input(prompt).strip().strip('"').strip("'")


def _number(text):
    """text 是编号时返回整数，否则返回 None。"""
    # isdecimal, not isdigit: that also takes ² and ❶, which int() refuses.
    return int(text) if text.isdecimal() else None


def ask_text(prompt, default=None, validator=None):
    """Read text with an optional default and validator.

    ``validator`` receives the normalized value and returns ``None`` when it is
    valid, otherwise a user-facing error message.  A ``None`` default makes an
    empty response return ``None`` so callers can represent an optional value.
    """
    shown_default = "留空" if default is None else str(default)
    while True:
        raw = _input_unquoted(f"{prompt}（回车={shown_default}）：")
        value = default if not raw else raw
        if validator is not None:
            error = validator(value)
            if error:
                print(f"  {error}")
                continue
        return value


def ask_dir(prompt, default="."):
    """交互式选择目录，支持逐级浏览或直接粘贴目录路径。

    显示当前目录的子目录；输入编号进入，输入 ``..`` 返回父目录，
    回车选择当前浏览目录。直接输入相对或绝对路径仍可立即选择目录。
    """
    default_path = os.path.abspath(os.path.expanduser(default))
    current = default_path if os.path.isdir(default_path) else os.getcwd()

    while True:
        try:
            names = sorted(
                name for name in os.listdir(current)
                if os.path.isdir(os.path.join(current, name))
            )
        except OSError as exc:
            print(f"  无法读取目录 {current}: {exc}")
            names = []

        print(f"\n{prompt}")
        print(f"  当前目录: {current}")
        if names:
            for index, name in enumerate(names, 1):
                print(f"  [{index}] {name}")
        else:
            print("  （没有可进入的子目录）")

        raw = _input_unquoted("输入编号进入，.. 返回上级，回车选择当前目录，或直接粘贴路径: ")
        if not raw:
            return current

        if raw == "..":
            parent = os.path.dirname(current)
            if parent == current:
                print("  已在根目录。")
            else:
                current = parent
            continue

        index = _number(raw)
        if index is not None:
            if 1 <= index <= len(names):
                current = os.path.join(current, names[index - 1])
            else:
                print("  编号无效，请重新输入。")
            continue

        path = os.path.abspath(os.path.expanduser(raw))
        if not os.path.isdir(path):
            print(f"  找不到目录: {raw}，请重新输入。")
            continue
        return path


def list_candidate_files(directory, extensions=(".srt", ".txt")):
    """列出目录中指定后缀的文件，按文件名排序。

    ``extensions`` 默认保留原有的 .srt / .txt 筛选行为；调用方可传入
    例如 ``(".md",)`` 来选择 Markdown 文件。
    """
    files = [f for f in os.listdir(directory) if f.lower().endswith(extensions)]
    files.sort()
    return [os.path.join(directory, f) for f in files]


def pick_file(files, prompt, exclude=()):
    """打印编号列表，让用户输入编号选择一个文件，排除已被占用的编号。"""
    while True:
        print(prompt)
        for i, f in enumerate(files, 1):
            mark = "  (已选)" if f in exclude else ""
            print(f"  [{i}] {os.path.basename(f)}{mark}")
        idx = _number(input("请输入编号: ").strip())
        if idx is None:
            print("  请输入数字编号。")
            continue
        if idx < 1 or idx > len(files):
            print("  编号超出范围。")
            continue
        picked = files[idx - 1]
        if picked in exclude:
            print("  该文件已被选过，请选择其他文件。")
            continue
        return picked


def pick_txt_file():
    """先选目录，再按编号选其中一个 .txt 文件；目录里没有时返回 None。"""
    input_dir = ask_dir("请选择文本文件所在目录", default=".")
    files = [
        path
        for path in list_candidate_files(input_dir, extensions=(".txt",))
        if os.path.isfile(path)
    ]
    if not files:
        print(f"目录中没有可处理的 .txt 文件: {input_dir}", file=sys.stderr)
        return None
    return pick_file(files, "请选择要处理的文本文件")


def pick_files(
    files,
    prompt,
    *,
    default_all=False,
    default_indexes=None,
):
    """交互选择多个文件，支持编号、范围、全选、默认项和取消。

    输入示例：1、1,3、1-4、1,3-5、all 或 q。
    返回值保持传入文件列表的顺序，并自动去重；输入无效时重新提示。
    ``default_all=True`` 时，直接回车等同于 ``all``。
    ``default_indexes`` 可提供从 1 开始的默认编号，直接回车返回这些项。
    两种默认方式不能同时使用。
    """
    files = list(files)
    if default_all and default_indexes is not None:
        raise ValueError("default_all 和 default_indexes 不能同时使用。")

    if default_indexes is None:
        normalized_defaults = ()
    else:
        try:
            requested_defaults = tuple(default_indexes)
        except TypeError as exc:
            raise ValueError(
                "default_indexes 必须是从 1 开始的整数序列。"
            ) from exc
        if any(
            isinstance(index, bool) or not isinstance(index, int)
            for index in requested_defaults
        ):
            raise ValueError("default_indexes 必须是从 1 开始的整数序列。")
        normalized_defaults = tuple(sorted(set(requested_defaults)))
        if any(index < 1 or index > len(files) for index in normalized_defaults):
            raise ValueError("default_indexes 包含超出候选范围的编号。")

    if not files:
        print("没有可选择的文件。")
        return []

    while True:
        print(prompt)
        for index, file_path in enumerate(files, 1):
            mark = "（默认）" if index in normalized_defaults else ""
            print(f"  [{index}] {os.path.basename(os.fspath(file_path))}{mark}")
        if normalized_defaults:
            shown_defaults = ",".join(str(index) for index in normalized_defaults)
            default_hint = f"，回车={shown_defaults}"
        else:
            default_hint = "，回车=全部" if default_all else ""
        choice = input(
            f"请输入编号（可用逗号/范围，all=全部，q=退出{default_hint}）: "
        ).strip().lower()

        if choice in ("q", "quit", "exit"):
            return []
        if choice in ("all", "a", "*") or (default_all and not choice):
            return files.copy()
        if normalized_defaults and not choice:
            return [files[index - 1] for index in normalized_defaults]
        if not choice:
            print("  请输入至少一个编号。")
            continue

        selected = set()
        valid = True
        for token in re.split(r"[,\s]+", choice):
            if not token:
                continue
            match = re.fullmatch(r"(\d+)-(\d+)", token)
            if match:
                start, end = map(int, match.groups())
                if start > end:
                    start, end = end, start
                indexes = range(start, end + 1)
            elif _number(token) is not None:
                indexes = (_number(token),)
            else:
                valid = False
                break

            if any(index < 1 or index > len(files) for index in indexes):
                valid = False
                break
            selected.update(index - 1 for index in indexes)

        if valid and selected:
            return [files[index] for index in sorted(selected)]
        print("  编号无效，请使用有效的编号、范围、all 或 q。")


def ask_yes_no(prompt, default="n"):
    """交互 y/n 问题，回车=default。"""
    shown = "Y/n" if default == "y" else "y/N"
    while True:
        v = input(f"{prompt}（{shown}）: ").strip().lower()
        if not v:
            v = default
        if v in ("y", "yes"):
            return True
        if v in ("n", "no"):
            return False
        print("  请输入 y 或 n。")


def same_file(first, second):
    """Also catches a different spelling of one path, as on case-insensitive disks."""
    if os.path.normcase(os.path.abspath(first)) == os.path.normcase(os.path.abspath(second)):
        return True
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False


class FormError(ValueError):
    """用户给出的路径或选项不能用；参数就是要显示的说明。"""


def check_output_path(input_path, output_path):
    """输出会覆盖输入文件时抛出 FormError。"""
    if same_file(input_path, output_path):
        raise FormError("输出路径不能与输入文件相同，以免覆盖原文件")


def check_output_file(path):
    """写不出这个文件时（它是文件夹，或所在的文件夹不存在）抛出 FormError。"""
    if os.path.isdir(path):
        raise FormError("输出路径是文件夹，请填写文件名")
    if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
        raise FormError("输出文件夹不存在")


# ================= 命令行工具 =================


def add_input_arguments(parser):
    """处理单个文件的工具都有的参数：输入文件（可省略）和它的编码。"""
    parser.add_argument(
        "input_txt", nargs="?", help="要处理的 TXT 文件；省略时浏览目录并选择文件"
    )
    parser.add_argument("--encoding", help="输入文件编码，例如 big5（默认自动检测）")


def add_output_argument(parser, suffix):
    """-o/--output；suffix 说明默认的输出文件名，如“_fixed 后缀”。"""
    parser.add_argument(
        "-o", "--output", help=f"输出 TXT 路径（默认使用 {suffix}）；已有文件会被覆盖"
    )


def run_reporting_errors(work):
    """运行 work()，出错或被取消时打印原因而不是 traceback。

    返回退出码：work 返回的退出码（None 算 0），出错或取消时为 1。
    """
    try:
        return work() or 0
    except (EOFError, KeyboardInterrupt):
        print("\n已取消。", file=sys.stderr)
    except (OSError, ValueError) as error:
        print(f"处理失败: {error}", file=sys.stderr)
    return 1


def run_file_tool(input_path, work):
    """对 input_path 运行 work(路径)；没有给出时先让用户选择一个文件。返回退出码。"""

    def run():
        path = input_path or pick_txt_file()
        if path is None:
            return 1
        if not os.path.isfile(path):
            print(f"找不到文件: {path}", file=sys.stderr)
            return 1
        return work(path)

    return run_reporting_errors(run)


def print_out_of_sequence(numbered_lines):
    """提示因章节号不按顺序而当作正文的行；每项是（从 1 开始的行号, 该行）。"""
    for number, line in numbered_lines:
        print(f"注意：第 {number} 行“{line.strip()}”章节号不按顺序，当作正文", file=sys.stderr)


def positive_int(value):
    """argparse 的 type：大于 0 的整数。"""
    try:
        number = int(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("必须是整数") from exc
    if number <= 0:
        raise argparse.ArgumentTypeError("必须大于 0")
    return number


# ================= 控制台 =================


def configure_console():
    """让 stdout 和 stderr 输出 UTF-8，控制台本身的编码显示不了中文时也不报错。

    没有控制台时（例如用 uvw 启动）两者是 None，这里直接跳过。
    """
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (OSError, ValueError):
                pass
