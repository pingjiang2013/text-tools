# -*- coding: utf-8 -*-
import codecs
import os
import unittest
from unittest.mock import patch

import gui_test_support as support

try:
    import convert_encoding_gui as gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    gui = None

ANSI = "ANSI（GBK）"


@unittest.skipIf(gui is None, support.SKIP_REASON)
class TextTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.dict(gui.TARGETS, gui.build_targets("cp936"), clear=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def convert(self, text, label):
        return gui.convert(text, gui.TARGETS[label])

    def test_targets_write_the_text_with_their_byte_order_marks(self):
        text = "第一章\r\n正文\n末行"
        expected = {
            "UTF-8": text.encode("utf-8"),
            "UTF-8（带 BOM）": b"\xef\xbb\xbf" + text.encode("utf-8"),
            ANSI: text.encode("gbk"),
            "GB18030": text.encode("gb18030"),
            "UTF-16 LE（带 BOM）": b"\xff\xfe" + text.encode("utf-16-le"),
            "UTF-16 BE（带 BOM）": b"\xfe\xff" + text.encode("utf-16-be"),
            "UTF-16 LE": text.encode("utf-16-le"),
            "UTF-16 BE": text.encode("utf-16-be"),
            "UTF-32 LE（带 BOM）": b"\xff\xfe\x00\x00" + text.encode("utf-32-le"),
            "UTF-32 BE（带 BOM）": b"\x00\x00\xfe\xff" + text.encode("utf-32-be"),
            "UTF-32 LE": text.encode("utf-32-le"),
            "UTF-32 BE": text.encode("utf-32-be"),
            "UCS-2 LE（带 BOM）": b"\xff\xfe" + text.encode("utf-16-le"),
            "UCS-2 BE（带 BOM）": b"\xfe\xff" + text.encode("utf-16-be"),
            "UCS-2 LE": text.encode("utf-16-le"),
            "UCS-2 BE": text.encode("utf-16-be"),
        }
        for label, data in expected.items():
            with self.subTest(label):
                result = self.convert(text, label)
                self.assertEqual((result.data, result.changed), (data, []))

    def test_big5_and_shift_jis(self):
        self.assertEqual(self.convert("這是\n", "Big5").data, "這是\n".encode("big5"))
        self.assertEqual(self.convert("これは\n", "Shift-JIS").data, "これは\n".encode("cp932"))

    def test_converted_files_read_back_as_the_same_text(self):
        import text_io

        text = "第一章 开始\r\n　　他说：“好。”\n" * 50
        for label, target in gui.TARGETS.items():
            with self.subTest(label), support.tempfile.TemporaryDirectory() as directory:
                path = os.path.join(directory, "a.txt")
                sample = "這是\n" if label == "Big5" else "これは\n" if label == "Shift-JIS" else text
                gui.write_bytes(path, self.convert(sample, label).data)
                read, _, replaced = text_io.read_decoded(
                    path, gui.gui_panel.ENCODINGS[target.read_as]
                )
                self.assertEqual((read, replaced), (sample, 0))

    def test_every_target_says_how_to_read_it_back(self):
        for label, target in gui.TARGETS.items():
            with self.subTest(label):
                self.assertIn(target.read_as, gui.gui_panel.ENCODINGS)
        self.assertEqual(gui.TARGETS[ANSI].read_as, "GB18030")
        self.assertEqual(gui.build_targets("cp1252")["ANSI（西欧）"].read_as, "自动检测")

    def test_every_label_has_its_own_file_name(self):
        suffixes = [target.suffix for target in gui.TARGETS.values()]
        self.assertEqual(len(suffixes), len(set(suffixes)))

    def test_ucs2_holds_only_characters_up_to_ffff(self):
        result = self.convert("中\uffff😀𠀀\n", "UCS-2 LE")

        self.assertEqual(result.data, "中\uffff〓〓\n".encode("utf-16-le"))
        self.assertEqual(result.changed[0].subs, [("😀", "〓"), ("𠀀", "〓")])
        self.assertEqual("中".encode("ucs-2-be"), "中".encode("utf-16-be"))
        self.assertEqual(b"\x4e\x2d".decode("UCS-2 BE"), "中")
        with self.assertRaises(UnicodeEncodeError):
            "😀".encode("ucs_2_le")

    def test_characters_the_encoding_cannot_hold_get_the_closest_alternative(self):
        result = self.convert("中文\n表情😀和😀\n好\né ₩\n", ANSI)

        self.assertEqual(result.data, "中文\n表情〓和〓\n好\né W\n".encode("gbk"))
        self.assertEqual(
            result.changed,
            [
                gui.ChangedLine(2, "表情😀和😀\n", "表情〓和〓\n", [("😀", "〓")], [(2, 3), (4, 5)]),
                gui.ChangedLine(4, "é ₩\n", "é W\n", [("₩", "W")], [(2, 3)]),
            ],
        )
        self.assertEqual(result.replaced_count, 3)
        self.assertEqual(result.substitutions(), {"😀": "〓", "₩": "W"})

    def test_alternatives(self):
        cases = {
            ("ﬁ", "cp936"): "fi",
            ("™", "cp936"): "TM",
            ("ñ", "cp936"): "n",
            ("é", "cp932"): "e",
            ("¥", "cp932"): "￥",
            ("€", "cp936"): "EUR",
            ("₩", "cp936"): "W",
            ("😀", "cp936"): "〓",
            ("😀", "big5"): "?",
            ("𠮷", "cp936"): "〓",
            ("\u200d", "cp936"): "",
            ("\ufe0f", "cp936"): "",
            ("\u0301", "cp936"): "",
        }
        for (char, codec), expected in cases.items():
            with self.subTest(char=char, codec=codec):
                self.assertEqual(gui.alternative(char, codec), expected)

    def test_emoji_sequences_become_one_placeholder_per_picture(self):
        result = self.convert("👍\ufe0f 👨\u200d👩\n", ANSI)

        self.assertEqual(result.changed[0].converted, "〓 〓〓\n")
        self.assertEqual(result.replaced_count, 5)

    def test_utf8_bom_text_is_never_changed(self):
        text = "😀₩\ufffd中"
        for label in ("UTF-8", "GB18030", "UTF-16 LE", "UTF-16 BE", "UTF-32 LE", "UTF-32 BE"):
            with self.subTest(label):
                self.assertEqual(self.convert(text, label).changed, [])

    def test_changes_preview_marks_each_substitution(self):
        result = self.convert("甲\n表😀情\u200d€\n", ANSI)

        text, marks = gui.changed_lines_preview(result.changed)

        self.assertEqual(text, "第 2 行：😀→〓、U+200D→（删除）、€→EUR\n    表〓情EUR")
        self.assertEqual(marks, [(2, 5, 6), (2, 7, 10)])

    def test_what_a_clipped_line_leaves_out_is_not_marked(self):
        limit = gui.PREVIEW_LINE_CHARS
        result = self.convert("中" * (limit - 1) + "😀😀😀\n", ANSI)

        text, marks = gui.changed_lines_preview(result.changed)

        self.assertTrue(text.endswith("中〓……"))
        self.assertEqual(marks, [(2, limit + 3, limit + 4)])

    def test_spaces_are_named_in_the_preview(self):
        result = self.convert("a\u2006b\u00a0c\n", ANSI)

        self.assertEqual(result.changed[0].converted, "a b c\n")
        self.assertEqual(
            gui.substitution_text(result.changed[0].subs, 8), "U+2006→空格、U+00A0→空格"
        )

    def test_substitution_text_shortens_long_lists(self):
        subs = [(chr(0x1F600 + i), "〓") for i in range(10)]

        self.assertTrue(gui.substitution_text(subs, 8).endswith("〓 等 10 种"))

    def test_ansi_is_the_windows_code_page(self):
        self.assertEqual(gui.build_targets("cp950")["ANSI（Big5）"].codec, "cp950")
        self.assertIn("ANSI（cp1250）", gui.build_targets("cp1250"))
        if os.name == "nt":
            # Never UTF-8, even with "Beta: Use Unicode UTF-8" on.
            self.assertNotIn(gui.ansi_codec(), ("utf-8", "cp65001"))
        else:
            self.assertEqual(gui.ansi_codec(), "cp936")

    def test_default_output_path(self):
        self.assertEqual(
            gui.default_output_path(os.path.join("dir", "书.txt"), "UTF-16 LE"),
            os.path.join("dir", "书_utf16le.txt"),
        )
        self.assertEqual(gui.default_output_path("书", ANSI), "书_ansi.txt")

    def test_summary(self):
        ok = gui.ConvertResult(["a\n"], b"x" * 2048, [])
        self.assertEqual(
            gui.preview_summary("gb18030", "UTF-8", ok), "编码 gb18030，共 1 行，转为 UTF-8 后 2.0 KB"
        )
        changed = self.convert("😀\n😀€\n", ANSI)
        self.assertEqual(
            gui.preview_summary("utf-8-sig", ANSI, changed),
            f"编码 UTF-8，共 2 行，转为 {ANSI} 后 9 字节。有 3 个字符（2 行）"
            f"无法用 {ANSI} 保存，将替换为相近字符：😀→〓、€→EUR",
        )

    def test_size_text(self):
        self.assertEqual(
            [gui.size_text(n) for n in (5, 1536, 3 * 1024 * 1024)],
            ["5 字节", "1.5 KB", "3.0 MB"],
        )


class WindowFlowTests(support.WindowTestCase):
    TOOL = "convert-encoding"

    def setUp(self):
        super().setUp()
        self.text = "这是一段用来检测编码的中文内容。\r\n" * 40 + "末行\r\n"
        self.original = self.text.encode("gb18030")
        self.input = self.write("书.txt", self.original)
        self.output = os.path.join(self.directory, "书_utf8.txt")
        self.ansi = next(label for label in gui.TARGETS if label.startswith("ANSI"))

    def choose(self, label):
        self.panel.target.set(label)
        self.panel._target_changed()
        self.settle()

    def test_reading_previews_and_writes_nothing(self):
        self.load(self.input)

        self.assertEqual(self.box(self.panel.original_box), self.text.replace("\r\n", "\n").rstrip("\n"))
        self.assertEqual(self.box(self.panel.changes_box), "没有需要替换的字符，全部都能用 UTF-8 保存")
        self.assertRegex(self.status(), r"^编码 \S+，共 41 行，转为 UTF-8 后 2\.0 KB$")
        self.assertEqual(self.action(), ("normal", "转为 UTF-8 并保存"))
        self.assertEqual(self.panel.output_path.get(), self.output)
        self.assertFalse(os.path.exists(self.output))

    def test_save_writes_the_chosen_encoding_and_leaves_the_input(self):
        self.load(self.input)
        self.choose("UTF-16 LE（带 BOM）")

        self.panel.save()
        self.settle()

        output = os.path.join(self.directory, "书_utf16lebom.txt")
        self.assertEqual(self.read_bytes(output), codecs.BOM_UTF16_LE + self.text.encode("utf-16-le"))
        self.assertEqual(self.read_bytes(self.input), self.original)
        self.assertIn(f"已保存：{output}（UTF-16 LE（带 BOM），", self.status())
        self.assertTrue(self.continue_shown())

    def test_continuing_reads_the_result_in_its_new_encoding(self):
        self.load(self.input)
        self.choose("UTF-32 BE")
        self.panel.save()
        self.settle()
        output = os.path.join(self.directory, "书_utf32be.txt")
        self.assertEqual(self.read_bytes(output), self.text.encode("utf-32-be"))

        self.panel.continue_with_result()
        self.settle()

        self.assertEqual(self.app.encoding.get(), "UTF-32 BE")
        self.assertEqual(self.app.document.path, output)
        self.assertEqual(self.app.document.text, self.text)
        self.assertEqual(self.app.document.replaced, 0)

    def test_utf8_to_ansi(self):
        self.write("书.txt", self.text.encode("utf-8"))
        self.load(self.input)
        self.choose(self.ansi)

        self.panel.save()
        self.settle()

        output = os.path.join(self.directory, "书_ansi.txt")
        self.assertEqual(self.read_bytes(output), self.text.encode(gui.TARGETS[self.ansi].codec))

    def test_characters_ansi_cannot_hold_are_replaced_and_marked(self):
        self.write("书.txt", ("中文\n" * 40 + "表情😀\n").encode("utf-8"))
        self.load(self.input)
        self.choose(self.ansi)

        self.assertIn("有 1 个字符（1 行）无法用", self.status())
        self.assertIn("将替换为相近字符：😀→〓", self.status())
        self.assertEqual(self.box(self.panel.changes_box), "第 41 行：😀→〓\n    表情〓")
        marked = self.panel.changes_box.tag_ranges(gui.MARK_TAG)
        self.assertEqual([str(index) for index in marked], ["2.6", "2.7"])
        self.assertEqual(self.action(), ("normal", "替换 1 个字符并保存"))

        self.panel.save()
        self.settle()

        output = os.path.join(self.directory, "书_ansi.txt")
        codec = gui.TARGETS[self.ansi].codec
        self.assertEqual(self.read_bytes(output), ("中文\n" * 40 + "表情〓\n").encode(codec))
        self.assertIn("替换了 1 个字符", self.status())

        self.choose("UTF-8（带 BOM）")
        self.assertEqual(self.action(), ("normal", "转为 UTF-8（带 BOM） 并保存"))

    def test_output_follows_the_target_unless_the_user_chose_one(self):
        self.load(self.input)
        self.choose("GB18030")
        self.assertEqual(self.panel.output_path.get(), os.path.join(self.directory, "书_gb18030.txt"))

        mine = os.path.join(self.directory, "我的.txt")
        self.panel.output_path.set(mine)
        self.choose("UTF-8")
        self.assertEqual(self.panel.output_path.get(), mine)

    def test_output_follows_a_target_chosen_while_no_file_is_read(self):
        self.load(self.input)
        self.app.input_path.set(self.input)  # As typing does, this forgets the file.
        self.choose("GB18030")

        self.load(self.input)

        self.assertEqual(self.panel.output_path.get(), os.path.join(self.directory, "书_gb18030.txt"))

    def test_target_is_kept_for_the_next_file(self):
        self.choose("UTF-16 BE")
        self.load(self.input)

        self.assertEqual(self.panel.output_path.get(), os.path.join(self.directory, "书_utf16be.txt"))
        self.assertEqual(self.action(), ("normal", "转为 UTF-16 BE 并保存"))

    def test_undecodable_bytes_are_warned_about(self):
        self.write("书.txt", self.original + b"\xff\xff\n")
        self.load(self.input)

        self.assertIn("无法解码", self.status())
        self.panel.save()
        self.settle()
        self.assertIn("已保存", self.status())
        self.assertIn("无法解码", self.status())

    def test_existing_output_needs_confirming(self):
        self.write("书_utf8.txt", "keep")
        self.load(self.input)

        with patch.object(self.app, "confirm_overwrite", return_value=False) as ask:
            self.panel.save()
            self.settle()

        ask.assert_called_once_with(self.output)
        self.assertEqual(self.read_bytes(self.output), b"keep")

    def test_output_cannot_be_the_input(self):
        self.load(self.input)
        self.panel.output_path.set(self.input)

        self.panel.save()
        self.settle()

        self.assertEqual(self.status(), "输出文件不能与输入文件相同")
        self.assertEqual(self.read_bytes(self.input), self.original)

    def test_failed_save_is_reported_and_can_be_retried(self):
        self.load(self.input)

        with patch.object(gui, "write_bytes", side_effect=OSError("磁盘已满")):
            self.panel.save()
            self.settle()
        self.assertEqual(self.status(), "处理失败：磁盘已满")
        self.assertEqual(self.action()[0], "normal")

        self.panel.save()
        self.settle()
        self.assertTrue(os.path.exists(self.output))

    def test_changing_the_input_path_forgets_the_preview(self):
        self.load(self.input)

        self.app.input_path.set(self.input + "x")

        self.assertEqual(self.box(self.panel.original_box), "")
        self.assertEqual(self.action(), ("disabled", "保存"))
        self.assertEqual(self.status(), "输入文件已更改，按回车键读取")


if __name__ == "__main__":
    unittest.main()
