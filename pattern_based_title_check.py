"""Recognise chapter titles in plain-text books.

Chinese headings (第一章, 卷二, 楔子 and the like), with the forms
txt-to-epub knows; English headings ("Chapter 12: The Journey", "CHAPTER IV",
"Part 2 Chapter 5", "Prologue"); and, from book-reader's former default
pattern (its mixed_pattern rule), a book or volume name before a Chinese
heading. book-reader now finds its chapters with a Dart port of this module
and title_classifier (lib/service/convert_to_epub/txt/chapter_heading.dart and
chapter_titles.dart): change them together.

Also checks the chapter numbers of a whole book for ones out of sequence, by
txt-to-epub's rules: a number that doesn't fit between its neighbours is a
mention in the body, not a heading.
"""
from __future__ import annotations

import re
from typing import NamedTuple

# 不带序号的章节标题，如“楔子”“尾声”（含繁体写法）；“番外”后面还可以跟数字，如“番外三”。
SPECIAL_TITLES = (
    "序言", "序章", "序幕", "楔子", "引子", "引言", "前言", "自序", "代序",
    "开篇", "開篇", "后记", "後記", "跋", "尾声", "尾聲", "终章", "終章",
    "结语", "結語", "附录", "附錄", "番外篇", "番外", "序",
)
SPECIAL_TITLE_RE = re.compile(
    "(?:" + "|".join(SPECIAL_TITLES) + r"|番外[0-9０-９一二三四五六七八九十]+)"
)
# 特殊标题后面只能是行尾或空格，以免“引子里面有毒”这种正文被误认。
SPECIAL_TITLE_START_RE = re.compile(r"(?:" + SPECIAL_TITLE_RE.pattern + r")(?=$| |　)")
# “第”字后的序号：中文数字（含大写和繁体）、阿拉伯数字（含全角）。
CHAPTER_NUMERALS = "0-9０-９零〇○一二三四五六七八九十百千万萬两兩壹贰貳叁參肆伍陆陸柒捌玖拾佰仟"
# 只有带“第”的写法才认“话”“部分”：不带“第”时太常见。
CHAPTER_UNITS = "章节節回篇卷部集话話"
# 带“第”的章节号，如“第一章”“第 十二 話”“第五部分”，前面可以有“正文”。
CHAPTER_HEADING = rf"(?:正文\s+)?第\s*[{CHAPTER_NUMERALS}]+\s*(?:部分|[{CHAPTER_UNITS}])"
# 只有明确的章节序号才算章节号：单独的“1”或“一、”可能是页码或列表项。
CHAPTER_UNIT_RE = re.compile(rf"[{CHAPTER_UNITS}]")
# 繁体单位按简体查黑名单。
UNIT_ALIASES = {"節": "节", "話": "话"}
# 章节号后面不隔空格就跟着这些字，是正文里提到章节（“第三章里……”），不是标题。
GLUED_BLACKLIST = set(
    "由在把被让讓给給的了过過是就才也还還跟同和与與打算至"
    "说說里裡中内內已有讲講及节節程都却卻又会會将將时時"
)
BRACKETED_NUMBER_RE = re.compile(r"^[\[【(（].*[\]】)）]$")
# A volume named without a number. A space, a colon or the line's end follows it
# in a heading, so 上卷书 is body text; before 第一章 it is a lead-in (split_lead_in).
NAMED_VOLUME = "[上中下]卷"
# A heading in 【】: 【01】, 【第一章】, 【卷二】. Other words in them, as in 【公告】, are a tag.
LENTICULAR_HEADING = (
    rf"【\s*(?:{CHAPTER_HEADING}|[{CHAPTER_NUMERALS}]+[章节節回篇卷部集]?"
    rf"|[章节節回篇卷部集][{CHAPTER_NUMERALS}]+|{NAMED_VOLUME})\s*】"
)
# These number a chapter even with a name after them: 【01】初见,
# （1）初见, （一）概述. A year in （） doesn't: （2024）大事记.
NAMED_NUMBER_RE = re.compile(
    rf"(?:【\s*[{CHAPTER_NUMERALS}]+\s*】"
    r"|[\(（](?!(?:1[89]|20|１[８９]|２０)[0-9０-９]{2}[\)）])[" + CHAPTER_NUMERALS + r"]+[\)）])\s*[:：]?"
)
# 1. 前言 and 一、概述 are chapters too, but a number alone, a decimal, a date
# (2001.12) and a year (2024、) are not.
DOTTED_NUMBER_RE = re.compile(
    r"(?!(?:1[89]|20|１[８９]|２０)[0-9０-９]{2}[\.．、])"
    r"[一二三四五六七八九十百千万\d]+[\.．、](?!\s*[0-9０-９])"
)
# "01 初见" and "3 个人去了" are chapters unless punctuation says they are body
# text (spaced_number_is_body); a year (2024 大事记) and figures (9 787) are not.
SPACED_NUMBER_RE = re.compile(
    r"(?!(?:1[89]|20|１[８９]|２０)[0-9０-９]{2}\s)"
    r"[一二三四五六七八九十百千万\d]+\s+(?![0-9０-９\s])(?P<rest>.+)"
)
# Punctuation that makes such a line body text at its end or after the number.
SPACED_BODY_PUNCTUATION = set("。．.，,、；;：:…~～—–-\"'“”‘’「」『』")
# And anywhere in it.
SPACED_BODY_CHARS = set("。“”「」『』\"")
SPACED_TITLE_END = set("？！?!")  # A chapter's name may end in these.
# "01初见": a number joined to its name, which starts with a Chinese character,
# kana or an opening mark. Dates (08年5月, 05月) aren't. With no zero in front,
# a date or counting word after the number (10月的雨) makes it a heading only
# as the next one in sequence, which title_classifier checks.
GLUED_NUMBER_RE = re.compile(
    r"(?P<number>[0-9０-９]{1,3})(?![年月日](?:[0-9０-９]|$))"
    r"(?P<rest>[\u3400-\u9fff\u3040-\u30ff《〈（].*)"
)
MAX_GLUED_LENGTH = 35
GLUED_COUNTERS = set(
    "年月日号號点點时時分秒岁歲多几幾余餘来來个個名位次天周元块塊万萬亿億千百米度层層楼樓倍"
    "部集节節回篇只隻条條张張件本家种種句杯瓶辆輛间間份场場级級")
# 【2024】 is a year, not a chapter.
BRACKETED_YEAR_RE = re.compile(r"【\s*(?:1[89]|20|１[８９]|２０)[0-9０-９]{2}\s*】\s*[:：]?")
# A number after a unit, as in 卷三 or 卷一百零八. 零, 〇 and 两 are book-reader's.
UNIT_FIRST_NUMERALS = "零〇两一二三四五六七八九十百千万\\d"


def is_chapter_number(prefix, rest=""):
    """Return whether a title prefix from pattern_based_title_check numbers a chapter.

    "第一章", "卷二", "楔子", "Chapter 12" and "Prologue" do; "1." and "一、"
    don't. A bracketed number such as "（一）" or "【01】" does, with a name after
    it or not (NAMED_NUMBER_RE). Any other bracketed prefix, such as "（2024）",
    does only with nothing after it on the line (*rest*).
    """
    if BRACKETED_YEAR_RE.fullmatch(prefix):
        return False
    if is_special_title(prefix) or CHAPTER_UNIT_RE.search(prefix):
        return True
    if english_heading(prefix) is not None or NAMED_NUMBER_RE.fullmatch(prefix):
        return True
    return not rest and bool(BRACKETED_NUMBER_RE.match(prefix))


def is_special_title(text):
    """Return whether *text* is exactly a chapter named without a number, like "楔子"."""
    return bool(SPECIAL_TITLE_RE.fullmatch(text))


def spaced_number_is_body(rest):
    """Return whether the text after a number and a space reads as body text."""
    return (
        rest[-1] in SPACED_BODY_PUNCTUATION
        or (rest[0] in SPACED_BODY_PUNCTUATION and rest[0] not in ":：")
        or any(char in SPACED_BODY_CHARS for char in rest)
    )


# Words starting with one of those that are names, not counts: 1天空之城.
GLUED_WORD_RE = re.compile(
    "(?:天(?:空|堂|涯|地|生|气|氣|意|命|子|王|亮|黑|边|邊|山|机|機|书|書|罚|罰|敌|敵|平|际|際)|天下(?!来|來)|天使(?!用)"
    "|天(?:才|真)(?=$|[们們与與和少之])|天明(?!显|顯)|天外(?!出)|天火(?!车|車)|天国(?!庆)|天國(?!慶)"
    "|年(?:少|华|華|轻|輕)|月(?:光|亮|色|夜|球|食)|月下(?!旬)|日(?:光|常)|日出(?!发|發)|日落(?!地)|日记(?!者)|日記(?!者)"
    "|分(?:手|离|離|别|別|身)|[时時](?:光|空|代)|来(?:客|信|者|生|临)|來(?:客|信|者|生|臨)|多情|家(?:书|書|族|园|園|乡|鄉)"
    "|本(?:能|色|心)|名(?:字|门|門|单|單)|位置|部(?:落|队|隊|下)|[节節](?:日|奏)|回(?:忆|憶|家|到|归|歸|来|來|头|頭|首|乡|鄉|声|聲)"
    "|只(?:有|是)|次元|周末|元(?:旦|宵|帅|帥)|[间間](?:谍|諜|隙)|[种種](?:子|田|花)|号角|號角|[岁歲]月|[余餘](?:生|晖|暉|烬|燼|温|溫|波)|米[兰蘭]|篇章|集(?:结|結|市))"
)


def is_glued_heading(number, name):
    """Return whether glued_number's result is a heading whatever comes before it."""
    return (
        (len(number) > 1 and number.startswith("0"))
        or name[0] not in GLUED_COUNTERS
        or bool(GLUED_WORD_RE.match(name))
    )


def glued_title(text, name):
    """(full title, name) of a glued_number line: "01　初见", "初见"."""
    name_title = "　".join(name.split())
    return GLUED_NUMBER_RE.fullmatch(text).group("number") + "　" + name_title, name_title


def glued_number(text):
    """(number, name) for a line like "01初见" or "10初见", else None."""
    match = GLUED_NUMBER_RE.fullmatch(text)
    if not match or len(text) > MAX_GLUED_LENGTH:
        return None
    rest = match.group("rest").strip()
    if spaced_number_is_body(rest):
        return None
    number = match.group("number").translate({0xFF10 + i: 0x30 + i for i in range(10)})
    return number, rest


# 1. 正则只负责提取“序号前缀”（如“第九部 ”），把剩下的全交给 Python 捕获
title_pattern = re.compile(
    r'^('
    r'(?:[\[【\(（].{1,10}[\]】\)）]\s*)*'
    r'(?:'
    + CHAPTER_HEADING + r'\s*|'
    r'[一二三四五六七八九十百千万\d]+[章节節回篇卷部集](?=\s|[:：]|$)\s*|'
    r'[章节節回篇卷部集][' + UNIT_FIRST_NUMERALS + r']+(?=\s|[:：]|$)\s*|'
    + NAMED_VOLUME + r'(?=\s|[:：]|$)(?!\s+' + CHAPTER_HEADING + r')\s*|'
    r'[\(（][第一二三四五六七八九十百千万\d篇卷章节節部集]+[\)）]\s*|'
    + LENTICULAR_HEADING + r'\s*|'
    r'[一二三四五六七八九十百千万\d]+[\.．、]\s*|'
    r'[一二三四五六七八九十百千万\d]+(?=\s|$)\s*'
    r')'
    r'[:：]?\s*'
    r')'
    r'(.*)$'
)

# 基于正则规则判断是否是标题
def pattern_based_title_check(text):
    match = title_pattern.match(text)
    prefix = ""
    remainder = ""
    has_separator = False # 记录标题和正文之间原本是否有空格/冒号/】
    # 如果正则匹配成功（带有序号的常规标题）
    if match:
        raw_prefix = match.group(1)
        # 【重要新增】：判断原文本中，标题和正文之间是否本来就有空格或冒号分隔
        has_separator = bool(re.search(r'[\s:：】]$', raw_prefix))
        prefix = raw_prefix.strip()
        remainder = match.group(2).strip()
    else:
        # ==========================================
        # 【新增补救防线：无序号的特殊纯文本标题】
        # 解决“引子”、“楔子”不带数字无法被正则识别的问题
        # ==========================================
        special = SPECIAL_TITLE_START_RE.match(text)
        if special:
            matched_st = special.group(0)
            prefix = matched_st
            remainder = text[len(matched_st):].strip()
            has_separator = True # 特殊标题只要匹配上，我们默认它格式合法
        else:
            lead_in = _lead_in(text)
            if lead_in is not None:
                # 书名或卷名后面的章节标题，如“斗破苍穹 第一章 陨落的天才”
                accepted, full_title, title_name, remaining_text = (
                    pattern_based_title_check(lead_in[1])
                )
                if accepted:
                    return True, lead_in[0] + "　" + full_title, title_name, remaining_text
                return False, text, "", ""
            english = english_heading(text)
            if english is not None:
                # 英文标题原样保留，如“Chapter 12: The Journey”
                return True, text, english.name, ""
            glued = glued_number(text)
            if glued is not None and is_glued_heading(*glued):
                return (True,) + glued_title(text, glued[1]) + ("",)
            # 既没有命中正则序号，又不是特殊标题，彻底退回为普通正文
            return False, text, "", ""
    # ==========================================
    # 【防线 1：基于上下文语义的黑名单】
    # ==========================================
    if prefix and remainder:
        # 去掉前缀末尾可能吸收的冒号和空格，确保准确拿到“章、节、回”
        clean_prefix = prefix.rstrip(' :：')
        unit = clean_prefix[-1] if clean_prefix else ''
        unit = UNIT_ALIASES.get(unit, unit)
        first_char = remainder[0]
        
        # 1. 强绑定词组黑名单（遇到直接拦截，顺便加上“第一回合”的防误杀）
        blacklist = {
            '节': ['课', '点', '操', '日', '气', '目', '奏', '拍', '骨', '省', '约'],
            '回': ['头', '家', '答', '忆', '去', '来', '收', '报', '转', '首', '眸', '城', '国', '想', '事', '避', '合'],
            '部': ['分', '队', '长', '落', '门', '署', '件', '位', '下', '长'],
            '集': ['市', '体', '合', '中', '会', '结', '装', '团', '邮'],
            '卷': ['起', '走', '入', '逃', '铺', '发', '尺', '宗', '进'],
            '章': ['法', '程', '牌'],
            '篇': ['幅']
        }
        named_volume = re.fullmatch(NAMED_VOLUME, clean_prefix)  # 上卷 起源
        if not named_volume and unit in blacklist and first_char in blacklist[unit]:
            return False, text, "", "" # 命中黑名单，退回为普通正文
        # 2. 【核心新增】：粘连语法黑名单
        # 如果标题和正文“死死贴在一起”（没有空格/冒号），并且紧跟的是介词/连词/助词
        if not has_separator:
            if first_char in GLUED_BLACKLIST:
                return False, text, "", "" # 绝对是连贯的句子，退回为正文
    # ==========================================
    # 【防线 2：智能防误杀拦截器】
    # ==========================================
    # “01 初见”：句末没有标点，或是问号、叹号，才算标题
    spaced = SPACED_NUMBER_RE.fullmatch(text)
    if spaced:
        rest = spaced.group("rest").strip()
        if len(text) > 35 or spaced_number_is_body(rest):
            return False, text, "", ""
        if rest[-1] in SPACED_TITLE_END:
            title_name = "　".join(remainder.split())
            return True, prefix + "　" + title_name, title_name, ""
    is_strong_feature = bool(re.search(
        CHAPTER_HEADING + r'|'                                          # 第X章
        r'[\(（][一二三四五六七八九十百千万\d]+[\)）]',                # （一）、(1) 等
        prefix
    ))
    # 特殊无序号标题（如“引子”）也算作强特征，免除后续严苛过滤
    if not is_strong_feature and not is_special_title(prefix):
        is_fake_title = (
            len(text) > 35 or 
            text.endswith(('。', '！', '？', '”', '」', '...', '…', '，', ',', '、', '；', ';'))
        )
        if is_fake_title:
            return False, text, "", "" # 弱特征且触发拦截，退回为普通正文
    # ==========================================
    # 【通过防线，执行剥离逻辑】
    # ==========================================
    title_parts = []
    body_parts = []
    fragments = remainder.split()
    is_body_started = False
    
    for frag in fragments:
        if is_body_started:
            body_parts.append(frag)
            continue
        if re.match(r'^\d+$', frag) or is_special_title(frag):
            title_parts.append(frag)
            continue
            
        has_strong_punct = bool(re.search(r'[。，“”！\?？]', frag))
        is_long_sentence = len(frag) >= 10
        
        if has_strong_punct or is_long_sentence:
            is_body_started = True
            body_parts.append(frag)
        else:
            title_parts.append(frag)
            
    title_name = "　".join(title_parts)
    full_title = prefix + "　" + title_name if title_name else prefix
    remaining_text = "　".join(body_parts)
    return True, full_title.strip(), title_name.strip(), remaining_text


# --- A book or volume name before a heading, from book-reader -----------------
# book-reader's former default pattern took any text and a space before 第一章:
# "斗破苍穹 第一章 陨落的天才", "正文卷 第一章", "VIP卷 第十章 大结局". Here the
# name must be one short word with no punctuation, so "他翻开书，看到 第一章
# 写着" stays body text.
MAX_LEAD_IN_LENGTH = 10
LEAD_IN_REJECT_CHARS = "，。！？；：、…“”‘’「」『』,.!?;:\"'"
LEAD_IN_RE = re.compile(
    rf"(?P<lead>[^\s{re.escape(LEAD_IN_REJECT_CHARS)}]{{1,{MAX_LEAD_IN_LENGTH}}})\s+"
    rf"(?=(?:{CHAPTER_HEADING})|卷[{UNIT_FIRST_NUMERALS}]+(?:\s|[:：]|$))"
)


def split_lead_in(text):
    """("斗破苍穹", "第一章 陨落的天才") for a heading after a name, else None.

    Only for a line the Chinese patterns don't already read some other way:
    "第一卷 第三章" and "楔子 第一章" keep their usual titles.
    """
    if title_pattern.match(text) or SPECIAL_TITLE_START_RE.match(text):
        return None
    return _lead_in(text)


def _lead_in(text):
    """split_lead_in for a line already known to start no Chinese heading."""
    match = LEAD_IN_RE.match(text)
    return (match.group("lead"), text[match.end():]) if match else None


# --- English headings -----------------------------------------------------------
# From book-reader's former default pattern: a keyword and a number at the
# start of a short line, as in "Chapter 12: The Journey", "CHAPTER IV", "chap
# 3. another life", "Vol.2 A new world" and "Part 2 Chapter 5". Unlike that
# pattern, the rest of the line must read as a title, not a sentence
# ("Chapter 2 was the hardest to write."), a roman number must be one ("Book
# civil" isn't), and a keyword alone ("Book") is no heading. Prologue,
# Epilogue and the other chapters named without a number are txt-to-epub's.
EN_MAX_LINE_LENGTH = 80
EN_UNITS = {
    "chapter": "chapter", "chap": "chapter", "chap.": "chapter",
    "volume": "volume", "vol": "volume", "vol.": "volume",
    "book": "book", "bk": "book", "bk.": "book",
    "part": "part",
}
EN_SPECIAL_TITLES = (
    "prologue", "epilogue", "preface", "foreword", "introduction", "afterword", "appendix",
    "interlude",
)
_EN_ONES = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
_EN_TEENS = ("ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
             "seventeen", "eighteen", "nineteen")
_EN_TENS = ("twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")
EN_WORD_VALUES = {word: value for value, word in enumerate(_EN_ONES, 1)}
EN_WORD_VALUES.update({word: value for value, word in enumerate(_EN_TEENS, 10)})
EN_WORD_VALUES.update({word: value for value, word in zip(range(20, 100, 10), _EN_TENS)})
_EN_WORD_NUMBER = (
    rf"(?:{'|'.join(_EN_TENS)})(?:[-\s](?:{'|'.join(_EN_ONES)}))?"
    rf"|{'|'.join(_EN_TEENS)}|{'|'.join(_EN_ONES)}"
)
# Written the usual way and below 400: "IV" and "XLII", not "IIII" or "civil".
_EN_ROMAN = r"(?=[ivxlc])c{0,3}(?:xc|xl|l?x{0,3})(?:ix|iv|v?i{0,3})"
_EN_NUMBER = rf"[0-9０-９]+|{_EN_WORD_NUMBER}|{_EN_ROMAN}"
_EN_UNIT = r"chapter|chap\.?|volume|vol\.?|book|bk\.?|part"
# A space between keyword and number, unless the keyword ends in a full stop
# ("Vol.2") or the number is in digits ("Chapter12").
_EN_GAP = r"(?:\s+|(?<=\.)|(?=[0-9０-９]))\s*"
EN_HEADING_RE = re.compile(
    # An enclosing part first, as in "Part 2 Chapter 5".
    rf"(?:(?P<volume>part|volume|vol\.?|book|bk\.?){_EN_GAP}(?:{_EN_NUMBER})(?![A-Za-z0-9０-９])"
    r"\s*[:.：—–-]?\s+)?"
    rf"(?P<unit>{_EN_UNIT}){_EN_GAP}(?P<number>{_EN_NUMBER})(?![A-Za-z0-9０-９])(?P<rest>.*)",
    re.IGNORECASE,
)
EN_SPECIAL_RE = re.compile(
    rf"(?P<unit>{'|'.join(EN_SPECIAL_TITLES)})(?![A-Za-z0-9０-９])(?P<rest>.*)", re.IGNORECASE
)
# The letters an English heading can start with, to skip other lines quickly.
_EN_INITIALS = set("CVBPcvbp" + "".join(title[0].upper() for title in EN_SPECIAL_TITLES))
EN_SEPARATOR_RE = re.compile(r"\s*[:.：—–-]+\s*")
_EN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z'’-]*")
_EN_CLOSING = "\"'”’)]）】」』》"
# A title not in title case, such as "A new world", has at most this many
# words. A longer one is most often a hard-wrapped line of prose, such as
# "BOOK I. (FOLIO), CHAPTER I. (SPERM WHALE).--This whale, among the".
MAX_SENTENCE_CASE_TITLE_WORDS = 5
# A title doesn't end on one of these words; a hard-wrapped line often does.
EN_RUN_ON_END_RE = re.compile(r"(?<![A-Za-z'’])(?:an|the|and|or|nor|but|of)$", re.IGNORECASE)


def ends_mid_phrase(text):
    """Whether English text stops where a title can't: "...--This is the"."""
    return bool(EN_RUN_ON_END_RE.search(text))


class EnglishHeading(NamedTuple):
    unit: str  # chapter, part, book or volume; or a name such as prologue.
    number: int | None
    volume: str  # The enclosing part's unit, as in "Part 2 Chapter 5", else "".
    name: str  # The title after the number, "" when there is none.


def is_title_cased(text):
    """Whether the first word and each word of four letters or more start with a capital.

    "Loomings.", "Knights and Squires." and "THE BOY WHO LIVED" are; "It was
    a cold day." and "was" aren't.
    """
    words = _EN_WORD_RE.findall(text)
    return bool(words) and all(
        word[0].isupper() for index, word in enumerate(words) if index == 0 or len(word) >= 4
    )


def _english_title(rest):
    """The title in what follows an English chapter number, or None for prose."""
    separated = EN_SEPARATOR_RE.match(rest)
    title = (rest[separated.end():] if separated else rest).strip()
    if not title:
        return ""
    end = title.rstrip(_EN_CLOSING)[-1:]
    if end in tuple(",;:，、；：") or "。" in title or ends_mid_phrase(title):
        return None
    words = _EN_WORD_RE.findall(title)
    if not words or is_title_cased(title):
        return title  # "Chapter 1. Loomings.", "BOOK ONE: 1805", "Chapter 1初见".
    if end == ".":
        return None  # "Chapter 2. It was cold."
    if not separated and title[0].islower():
        return None  # "Chapter 2 was the hardest to write."
    if len(words) > MAX_SENTENCE_CASE_TITLE_WORDS:
        return None  # "chapter 3. It was then that the war"
    return title  # "Vol.2 A new world", "chap 3. another life"


def english_heading(text):
    """The EnglishHeading a stripped line is, or None."""
    if not text or text[0] not in _EN_INITIALS or len(text) > EN_MAX_LINE_LENGTH:
        return None
    match = EN_HEADING_RE.fullmatch(text)
    if match:
        name = _english_title(match.group("rest"))
        if name is None:
            return None
        volume = EN_UNITS[match.group("volume").lower()] if match.group("volume") else ""
        unit = EN_UNITS[match.group("unit").lower()]
        return EnglishHeading(unit, parse_english_number(match.group("number")), volume, name)
    # "Prologue" or "Prologue: The Fall"; "preface." at the start of a line is prose.
    match = EN_SPECIAL_RE.fullmatch(text)
    if match and text[0].isupper():
        rest = match.group("rest")
        name = _english_title(rest) if EN_SEPARATOR_RE.match(rest) or not rest else None
        if name is not None:
            return EnglishHeading(match.group("unit").lower(), None, "", name)
    return None


def parse_english_number(token):
    """The value of an English chapter number: 12, XLII, twenty-one."""
    token = token.lower()
    if token.isdigit():
        return int(token)
    words = re.split(r"[-\s]+", token)
    if all(word in EN_WORD_VALUES for word in words):
        return sum(EN_WORD_VALUES[word] for word in words)
    values = [{"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}[c] for c in token]
    return sum(-v if v < n else v for v, n in zip(values, values[1:] + [0]))


# A chapter-level unit outranks the ones after it, so 节 inside 章 stays inside.
CHAPTER_RANK = ("章", "chapter", "回", "话", "节")
VOLUME_UNITS = {"卷", "部", "部分", "篇", "集", "part", "book", "volume"}
# A numbered unit in a title, such as 第三章, 第 十二 話, 卷二 or 二十章, or 上卷,
# which has no number: it only restarts the chapters' numbering.
NUMBERED_UNIT = re.compile(
    rf"第\s*(?P<a>[{CHAPTER_NUMERALS}]+)\s*(?P<au>部分|[章节節回篇卷部集话話])"
    rf"|(?P<b>[{CHAPTER_NUMERALS}]+)(?P<bu>[章节節回篇卷部集])"
    rf"|(?P<cu>[章节節回篇卷部集])(?P<c>[{CHAPTER_NUMERALS}]+)"
    rf"|(?P<d>[上中下])(?P<du>卷)(?=\s|[:：】]|$)"
)
CN_DIGITS = {c: i for i, c in enumerate("零一二三四五六七八九")}
CN_DIGITS.update({"〇": 0, "○": 0, "两": 2, "兩": 2})
CN_DIGITS.update({c: i + 1 for i, c in enumerate("壹贰叁肆伍陆柒捌玖")})
CN_DIGITS.update({"貳": 2, "參": 3, "陸": 6})
CN_UNITS = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}


class Numbered(NamedTuple):
    index: int
    unit: str
    number: int | None
    in_volume: bool  # A volume title shares this chapter's line.


def parse_number(token: str) -> int | None:
    """The value of a chapter number such as 12, １２, 十二, 一二 or 壹拾贰."""
    token = token.translate({0xFF10 + i: 0x30 + i for i in range(10)})
    if token.isascii() and token.isdigit():
        return int(token)
    if not any(c in CN_UNITS or c in "万萬" for c in token):
        digits = [CN_DIGITS.get(c) for c in token]
        if None in digits:
            return None
        return int("".join(str(d) for d in digits))
    total = section = current = 0
    for char in token:
        if char in CN_DIGITS:
            current = CN_DIGITS[char]
        elif char in CN_UNITS:
            section += (current or 1) * CN_UNITS[char]
            current = 0
        elif char in "万萬":
            total += (section + current or 1) * 10000
            section = current = 0
        else:
            return None
    return total + section + current


def numbered_unit(index: int, line: str) -> Numbered | None:
    """The unit and number a chapter title starts with, if it has one.

    "第一卷 风起 第三章 开始", "上卷 第三章" and "Part 2 Chapter 5" are chapters
    inside a volume.
    """
    text = line.strip()
    english = english_heading(text)
    if english is not None:
        if english.number is None:
            return None  # Prologue and the like.
        return Numbered(index, english.unit, english.number, bool(english.volume))
    lead_in = split_lead_in(text)
    if lead_in is not None:
        text = lead_in[1]  # The heading after a book name.
    in_volume = lead_in is not None and bool(re.fullmatch(NAMED_VOLUME, lead_in[0]))
    prefix = title_pattern.match(text)
    if not prefix:
        return None
    found = []
    for match in NUMBERED_UNIT.finditer(text):
        for number, unit in (("a", "au"), ("b", "bu"), ("c", "cu"), ("d", "du")):
            if match.group(unit):
                token = re.sub(r"\s", "", match.group(number))
                unit_name = UNIT_ALIASES.get(match.group(unit), match.group(unit))
                found.append((unit_name, parse_number(token), match.start()))
    if not found:
        return None
    unit, number, start = found[0]
    if start >= prefix.end(1):
        return None  # A number in the name, not the title's own.
    if unit in VOLUME_UNITS:
        for inner_unit, inner_number, _ in found[1:]:
            if inner_unit in ("章", "回"):
                return Numbered(index, inner_unit, inner_number, True)
    return Numbered(index, unit, number, in_volume)


def main_chapter_unit(numbered: list) -> str | None:
    """The first of CHAPTER_RANK found twice, else once, or None."""
    counts: dict = {}
    for title in numbered:
        counts[title.unit] = counts.get(title.unit, 0) + 1
    for minimum in (2, 1):
        for unit in CHAPTER_RANK:
            if counts.get(unit, 0) >= minimum:
                return unit
    return None


def out_of_sequence(numbered: list) -> set:
    """Indexes of chapter titles whose number breaks the sequence.

    The same rules as txt-to-epub: the main chapter unit is the first of
    CHAPTER_RANK found twice (or once). A volume restarts the numbering. A
    number must lie between the one before and the one after; the first
    must not exceed the next, and the last may only restart at 1. With no
    chapter unit at all, the volumes are the chapters.
    """
    unit = main_chapter_unit(numbered)
    if unit is None:
        is_chapter = lambda title: title.unit in VOLUME_UNITS  # noqa: E731
        resets = lambda title: False  # noqa: E731
    else:
        is_chapter = lambda title: title.unit == unit  # noqa: E731
        resets = lambda title: title.unit in VOLUME_UNITS  # noqa: E731
    rejected = set()
    previous = None
    for position, title in enumerate(numbered):
        if not is_chapter(title):
            if resets(title):
                previous = None
            continue
        if title.in_volume:
            previous = None
        current = title.number
        if current is None:
            continue
        following = None
        for later in numbered[position + 1:]:
            if not is_chapter(later):
                if resets(later):
                    break
                continue
            if later.in_volume:
                break
            if later.number is not None:
                following = later.number
                break
        if previous is None:
            bad = following is not None and current > following
        elif current == previous:
            bad = False  # 第三章（上）and 第三章（下）
        elif following is not None and previous < following:
            bad = not previous < current <= following
        elif following is None:
            bad = current < previous and current != 1
        else:
            bad = False  # The numbering restarts here, as after a contents list.
        if bad:
            rejected.add(title.index)
        else:
            previous = current
    return rejected
