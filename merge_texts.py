# -*- coding: utf-8 -*-
"""
merge_texts.py  ——  把某个目录中的文本文件按文件名顺序合并成单个文件
====================================================================
- 合并前先打印将要合并的文件清单与顺序（提示），不盲目执行；
- 允许调整顺序：默认与 Windows 资源管理器的名称排序一致（1.txt < 2.txt < 10.txt），可手动重排/剔除；
- 同时支持命令行参数与交互模式。

默认行为：仅 .txt（--ext 可覆盖）；资源管理器顺序；文件内容之间插入一个空行；
输出统一使用各源文件中最常见的换行符（CRLF / LF / CR，持平时取先出现的）；
输出到 <目录>/merged.txt（--out 可覆盖）。合并前会把各源文件原地转成 UTF-8（无 BOM），
非 UTF-8 文件转换前先备份为 <文件名>.bak（--no-backup 可关闭备份）。

用法：
  python merge_texts.py                                  # 交互向导
  python merge_texts.py --dir some_dir                   # 列清单 + 确认 + 合并
  python merge_texts.py --dir some_dir -y                # 跳过确认直接合并
  python merge_texts.py --dir some_dir --order "10 2 1" -y
  python merge_texts.py --dir some_dir --ext .srt --out all.txt
"""
import argparse
import os
import re
import sys
from typing import NamedTuple

from explorer_sort import explorer_sort_key
from text_io import read_decoded
from util_common import ask_dir, ask_text, ask_yes_no, configure_console


def _runtime_directory():
    """返回源码脚本或冻结后 EXE 所在的目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def list_text_files(directory, ext, out_path=None):
    """列目录、按扩展名（大小写不敏感）过滤、按资源管理器顺序排序；排除输出文件自身。"""
    ext = ext.lower()
    out_abs = os.path.abspath(out_path) if out_path else None
    files = []
    for n in os.listdir(directory):
        full = os.path.join(directory, n)
        if not os.path.isfile(full):
            continue
        if not n.lower().endswith(ext):
            continue
        if out_abs and os.path.abspath(full) == out_abs:
            continue  # 避免把输出文件自己也合并进去
        files.append(n)
    files.sort(key=explorer_sort_key)
    return files


class MergeResult(NamedTuple):
    converted: int  # 被改写为 UTF-8 的源文件数
    replaced: int  # 无法解码、已标记为 U+FFFD 的字符数


def _to_utf8(path, backup=True):
    """把文件原地转成 UTF-8（无 BOM）后返回其文本。
    已是无 BOM 的合法 UTF-8 则不改动文件；其它编码（含 GBK、UTF-8-SIG 等）会就地改写，
    改写前把原始字节备份成 <path>.bak（不匹配 .txt 过滤，不会被再次合并）。
    无法解码的字节标记为 U+FFFD，不会被悄悄丢弃。
    返回 (文本内容, 是否发生了转换, 无法解码的字符数)。"""
    with open(path, "rb") as f:
        raw = f.read()
    text, encoding, replaced = read_decoded(path)
    if encoding == "utf-8-sig" and not raw.startswith(b"\xef\xbb\xbf"):
        return text, False, 0
    if backup:
        with open(path + ".bak", "wb") as f:
            f.write(raw)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    return text, True, replaced


_EOL_NAMES = {"\r\n": "CRLF", "\n": "LF", "\r": "CR"}


def dominant_line_ending(texts):
    """返回 texts 中最常见的换行符（"\r\n"、"\n" 或 "\r"）。
    次数持平时取最先出现的那种；没有任何换行时返回 "\n"。"""
    counts = {}
    for text in texts:
        crlf = text.count("\r\n")
        found = {
            "\r\n": crlf,
            "\n": text.count("\n") - crlf,
            "\r": text.count("\r") - crlf,
        }
        # 按本文件中首次出现的位置登记，保证持平时“先出现者优先”
        for eol in sorted(found, key=lambda e: text.find(e) if found[e] else len(text)):
            if found[eol]:
                counts[eol] = counts.get(eol, 0) + found[eol]
    if not counts:
        return "\n"
    return max(counts, key=counts.get)  # max 遇到持平时保留先登记的


def normalize_line_endings(text, eol):
    """把 text 中的 CRLF、CR、LF 统一成 eol。"""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text if eol == "\n" else text.replace("\n", eol)


def file_stats(full):
    """返回 (行数, 字节数)；读不了时返回 (-1, -1)。"""
    try:
        size = os.path.getsize(full)
        with open(full, "rb") as f:
            lines = f.read().count(b"\n") + 1
    except OSError:
        return -1, -1
    return lines, size


def preview(directory, files):
    """打印带序号的清单（序号 / 文件名 / 行数 / 大小），作为合并前提示。"""
    print(f"\n📂 目录: {os.path.abspath(directory)}")
    print(f"   将按以下顺序合并 {len(files)} 个文件：\n")
    print(f"   {'#':>3}  {'文件名':<40} {'行数':>8} {'大小':>10}")
    print(f"   {'-'*3}  {'-'*40} {'-'*8} {'-'*10}")
    for i, n in enumerate(files, 1):
        lines, size = file_stats(os.path.join(directory, n))
        print(f"   {i:>3}. {n:<40} {lines:>8} {size:>9}B")
    print()


def _parse_order(spec, files):
    """把 '3 1 2' 或 '3,1,2' 或文件名列表解析成重排后的文件名序列。
    每个 token 优先按文件名 / 文件名主干（去扩展名）匹配，匹配不到才当作序号，
    这样数字文件名（如 10.txt）按直觉走、非数字文件名仍可用序号重排。
    缺省的文件追加到末尾。返回 (新列表, 提示信息或 None)。"""
    stems = {os.path.splitext(n)[0]: n for n in files}
    tokens = [t for t in re.split(r"[\s,]+", spec.strip()) if t]
    new = []
    used = set()
    for t in tokens:
        if t in files:                      # 完整文件名
            name = t
        elif t in stems:                    # 文件名主干（去扩展名），含数字文件名
            name = stems[t]
        elif t.isdigit():                   # 退化为 1 基序号
            k = int(t)
            if not (1 <= k <= len(files)):
                return None, f"❌ 序号超范围: {t}（应为 1–{len(files)}）"
            name = files[k - 1]
        else:
            return None, f"❌ 无法识别: {t!r}（既不是序号也不是清单中的文件名）"
        if name in used:
            continue  # 重复忽略
        used.add(name)
        new.append(name)
    missing = [n for n in files if n not in used]
    note = None
    if missing:
        note = f"ℹ 未指定的 {len(missing)} 个文件已追加到末尾：{', '.join(missing)}"
        new.extend(missing)
    return new, note


def reorder_loop(directory, files):
    """交互重排循环。返回最终文件列表，或 None 表示取消。"""
    print("""调整顺序指令：
  回车 / y      —— 确认当前顺序并合并
  序号串(3 1 2) —— 按该顺序重排（未列出的追加到末尾）
  d N           —— 剔除第 N 个文件
  q             —— 取消退出""")
    while True:
        preview(directory, files)
        if not files:
            print("⚠ 列表已空，无文件可合并。")
            return None
        v = ask_text("操作（回车=确认）", default="")
        if v == "" or v.lower() == "y":
            return files
        if v.lower() == "q":
            return None
        m = re.fullmatch(r"d\s+(\d+)", v, re.IGNORECASE)
        if m:
            k = int(m.group(1))
            if 1 <= k <= len(files):
                removed = files.pop(k - 1)
                print(f"🗑 已剔除: {removed}")
            else:
                print(f"❌ 序号超范围（1–{len(files)}）")
            continue
        new, note = _parse_order(v, files)
        if new is None:
            print(note)  # 错误信息
            continue
        files = new
        if note:
            print(note)


def merge(directory, files, out_path, backup=True):
    """先把各源文件原地转成 UTF-8，再按给定顺序合并，内容间插入一个空行。
    输出统一使用各源文件中最常见的换行符（源文件本身的换行不改动）。
    返回 MergeResult。"""
    chunks = []
    n_conv = 0
    n_replaced = 0
    for n in files:
        full = os.path.join(directory, n)
        text, converted, replaced = _to_utf8(full, backup=backup)
        if converted:
            n_conv += 1
        n_replaced += replaced
        chunks.append(text)
    eol = dominant_line_ending(chunks)
    chunks = [normalize_line_endings(text, eol) for text in chunks]
    chunks = [text if text.endswith(eol) else text + eol for text in chunks]
    # 文件内容之间插入一个空行（即再加一个换行），首尾不额外加
    content = eol.join(chunks)
    with open(out_path, "w", encoding="utf-8", newline="") as f:
        f.write(content)
    print(f"\n✅ 已合并 {len(files)} 个文件 → {os.path.abspath(out_path)}")
    print(f"   换行符统一为 {_EOL_NAMES[eol]}")
    if n_conv:
        tail = "（原文件已备份为 *.bak）" if backup else "（未备份）"
        print(f"   其中 {n_conv} 个文件已就地转换为 UTF-8 {tail}")
    if n_replaced:
        print(f"   ⚠ 有 {n_replaced} 处无法解码，已标记为 \ufffd，请确认编码是否正确")
    return MergeResult(n_conv, n_replaced)


def _interactive():
    print("""
╔══════════════════════════════════════════════════════════════╗
║          merge_texts.py   按文件名顺序合并文本文件           ║
╚══════════════════════════════════════════════════════════════╝
交互式向导（直接回车使用默认值）
""")
    d = ask_dir("请选择要合并的文本目录", default=".")
    ext = ask_text("扩展名过滤", default=".txt")
    if not ext.startswith("."):
        ext = "." + ext
    files = list_text_files(d, ext)
    if not files:
        print(f"❌ 目录中没有 {ext} 文件: {os.path.abspath(d)}")
        return None
    files = reorder_loop(d, files)
    if not files:
        print("已取消。")
        return None
    default_out = os.path.join(d, "merged.txt")
    o = ask_text("输出路径", default=default_out)
    bak = ask_yes_no("非 UTF-8 文件转换前备份为 *.bak？", default="y")
    return d, files, o, bak


def parse_args(argv=None):
    """Parse command-line arguments for non-interactive merging."""
    ap = argparse.ArgumentParser(description="按文件名顺序合并目录中的文本文件")
    ap.add_argument("--dir", required=True, help="目标目录")
    ap.add_argument("--out", default="", help="输出文件（默认 <dir>/merged.txt）")
    ap.add_argument("--ext", default=".txt", help="扩展名过滤（默认 .txt）")
    ap.add_argument("--order", default="", help="指定顺序：空格/逗号分隔的序号或文件名")
    ap.add_argument("-y", "--yes", action="store_true", help="跳过合并前确认，直接合并")
    ap.add_argument("--no-backup", action="store_true", dest="no_backup",
                    help="转换非 UTF-8 文件时不备份原文件（默认备份为 *.bak）")
    return ap.parse_args(argv)


def confirm_or_reorder(directory, files):
    """Confirm a preview, or let the user enter the existing reorder loop."""
    def validate(value):
        if value.lower() not in ("y", "yes", "n", "no", "e"):
            return "请输入 y（确认）、n（取消）或 e（调整顺序）。"
        return None

    choice = ask_text(
        "确认按此顺序合并？输入 y=确认，n=取消，e=调整顺序",
        default="y",
        validator=validate,
    ).lower()
    if choice in ("n", "no"):
        return None
    if choice == "e":
        return reorder_loop(directory, files)
    return files


def main(argv=None):
    configure_console()
    os.chdir(_runtime_directory())

    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        res = _interactive()
        if not res:
            return 0
        directory, files, out_path, backup = res
        merge(directory, files, out_path, backup=backup)
        return 0

    args = parse_args(argv)

    directory = args.dir
    if not os.path.isdir(directory):
        print(f"❌ 目录不存在: {directory}", file=sys.stderr)
        return 1

    ext = args.ext if args.ext.startswith(".") else "." + args.ext
    out_path = args.out or os.path.join(directory, "merged.txt")

    files = list_text_files(directory, ext, out_path)
    if not files:
        print(f"❌ 目录中没有 {ext} 文件: {os.path.abspath(directory)}", file=sys.stderr)
        return 1

    if args.order:
        files, note = _parse_order(args.order, files)
        if files is None:
            print(note, file=sys.stderr)
            return 1
        if note:
            print(note)

    # 合并前提示
    preview(directory, files)

    if not args.yes:
        files = confirm_or_reorder(directory, files)
        if not files:
            print("已取消。")
            return 0

    merge(directory, files, out_path, backup=not args.no_backup)
    return 0


if __name__ == "__main__":
    sys.exit(main())
