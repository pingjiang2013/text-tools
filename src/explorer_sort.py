# -*- coding: utf-8 -*-
"""按 Windows 资源管理器的名称顺序排序文件名：sorted(names, key=explorer_sort_key)。"""
import ctypes
import functools
import re
import sys
import unicodedata


# 以下顺序取自 Windows 的 StrCmpLogicalW（英语区域），全角符号折叠后与半角同位。
_SYMBOL_RANK = {c: i for i, c in enumerate(
    " !\"#$%&()*,、.。/:;?@[\\]^_`{|}~¡¦¨¯´¸¿‖‗‘’‚‛“”„‟′‵‸‹›‽‾‿"
    "〈〉《》「」『』【】〔〕〖〗〘〙〚〛〝〞〟〃+⁄<=>±«»×÷"
    "■□▲△▼▽◆◇○●§©¬®°¶·‥…〒〓†‡•‣‰※"
)}
# 这些字符比较时先被忽略（co-op 排在 coop 之后、cop 之前），只在其余都相同时才起作用。
_IGNORED_CHARS = frozenset("'-\u00ad\u2010\u2012\u2013\u2014\u2015\u2027\u2043\u301c\u3030")


def _fold_char(char):
    """折叠全半角、重音、大小写和片假名；符号表里的字符保持原样。"""
    if char in _SYMBOL_RANK or "\uac00" <= char <= "\ud7a3":  # 韩文音节不拆成字母
        return char
    decomposed = unicodedata.normalize("NFKD", char)
    folded = "".join(
        c for c in decomposed if not unicodedata.combining(c)
    ).casefold()
    return "".join(
        chr(ord(c) - 0x60) if "\u30a1" <= c <= "\u30f6" else c for c in folded
    )


def _char_rank(char):
    """符号 < 数字（数字段单独处理）< 字母及其它文字 < 汉字。"""
    if char in _SYMBOL_RANK:
        return (0, _SYMBOL_RANK[char])
    if unicodedata.category(char)[0] in "PSZ":
        return (0, len(_SYMBOL_RANK) + ord(char))
    if unicodedata.name(char, "").startswith("CJK "):
        return (3, ord(char))
    return (2, ord(char))


def _emulated_explorer_key(name):
    """在非 Windows 系统上模拟 StrCmpLogicalW 的排序键（英语区域下汉字按码位排）。"""
    folded = "".join(_fold_char(c) for c in name)
    kept = "".join(
        c for c in folded
        if c not in _IGNORED_CHARS and unicodedata.category(c) not in ("Cc", "Cf")
    )
    primary = [
        # 数值相同时前导零多的在前：01 < 1
        (1, int(token), -len(token)) if token[0].isdigit() else _char_rank(token)
        for token in re.findall(r"\d+|.", kept, re.DOTALL)
    ]
    return primary, len(folded) - len(kept), name.casefold(), name


def _windows_explorer_key():
    """资源管理器按名称排序时用的比较函数；非 Windows 系统返回 None。"""
    if sys.platform != "win32":
        return None
    compare = ctypes.WinDLL("shlwapi").StrCmpLogicalW
    compare.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
    compare.restype = ctypes.c_int
    return functools.cmp_to_key(compare)


explorer_sort_key = _windows_explorer_key() or _emulated_explorer_key
