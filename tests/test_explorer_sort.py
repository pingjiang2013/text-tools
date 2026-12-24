# -*- coding: utf-8 -*-
import sys
import unittest

import explorer_sort


# Order given by Windows' StrCmpLogicalW, which Explorer uses for its name sort.
EXPLORER_ORDER = [
    "- x.txt",
    "(1).txt",
    "（2）.txt",
    "《1》.txt",
    "【】（0-6完结）书名.txt",
    "【】（1-2）书名.txt",
    "【】2.10-2.14书名.txt",
    "【】2.20-3.3书名.txt",
    "【】4.7-5.2书名.txt",
    "【】4.7-5.2书名111.txt",
    "【】6卷完结书名.txt",
    "【】后续第2-6卷书名.txt",
    "【1】.txt",
    "01.txt",
    "1 (1).txt",
    "1.txt",
    "1a.txt",
    "２.txt",
    "10.txt",
    "１１.txt",
    "a b.txt",
    "a.txt",
    "a_b.txt",
    "a1.txt",
    "a2.txt",
    "a10.txt",
    "ab.txt",
    "a-b.txt",
    "b.txt",
    "C.txt",
    "coop.txt",
    "co-op.txt",
    "cop.txt",
    "é.txt",
    "z.txt",
    "あ.txt",
    "가.txt",
    "一.txt",
    "后记.txt",
    "第2章.txt",
    "第10章.txt",
    "第二章.txt",
    "第十章.txt",
]


class ExplorerSortTests(unittest.TestCase):
    def test_a_digit_that_is_no_number_sorts_like_a_letter(self):
        names = ["❶.txt", "2.txt", "1.txt"]

        names.sort(key=explorer_sort._emulated_explorer_key)

        self.assertEqual(names, ["1.txt", "2.txt", "❶.txt"])

    def test_emulated_key_matches_windows_order(self):
        names = sorted(EXPLORER_ORDER, reverse=True)

        names.sort(key=explorer_sort._emulated_explorer_key)

        self.assertEqual(names, EXPLORER_ORDER)

    @unittest.skipUnless(sys.platform == "win32", "needs the Windows sort API")
    def test_windows_api_gives_the_recorded_order(self):
        names = sorted(EXPLORER_ORDER, reverse=True)

        names.sort(key=explorer_sort.explorer_sort_key)

        self.assertEqual(names, EXPLORER_ORDER)


if __name__ == "__main__":
    unittest.main()
