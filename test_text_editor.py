# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import text_editor


class EditorCommandTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        self.file = os.path.abspath("书 & 1.txt")

    def program(self, *parts):
        path = self.directory.joinpath(*parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
        return path

    def command(self, editors):
        name = "_windows_editors" if os.name == "nt" else "_other_editors"
        with patch.object(text_editor, name, return_value=editors):
            return text_editor.editor_command(self.file, 12)

    def test_each_editor_is_told_the_line(self):
        program = self.program("editor")
        for arguments, expected in (
            (text_editor._vscode, ["--goto", f"{self.file}:12"]),
            (text_editor._colon_line, [f"{self.file}:12"]),
            (text_editor._notepad_plus_plus, ["-n12", self.file]),
            (text_editor._xed, ["--line", "12", self.file]),
        ):
            with self.subTest(arguments.__name__):
                self.assertEqual(
                    self.command([(program, arguments)]), [str(program), *expected]
                )

    def test_editors_not_installed_are_passed_over(self):
        program = self.program("editor")
        missing = self.directory / "missing"

        command = self.command(
            [(None, text_editor._xed), (missing, text_editor._xed), (program, text_editor._vscode)]
        )

        self.assertEqual(command[0], str(program))

    def test_windows_runs_code_exe_not_the_cmd_on_path(self):
        launcher = self.program("VS Code", "bin", "code.cmd")
        with patch.object(text_editor.shutil, "which", return_value=str(launcher)):
            editors = text_editor._windows_editors()

        vscode = [path for path, arguments in editors if arguments is text_editor._vscode]
        self.assertEqual(vscode[0], self.directory / "VS Code" / "Code.exe")

    def test_windows_prefers_notepad_plus_plus(self):
        editors = text_editor._windows_editors()

        self.assertEqual(
            editors[0],
            (text_editor.PORTABLE_NOTEPAD_PLUS_PLUS, text_editor._notepad_plus_plus),
        )

    def test_without_an_editor_nothing_is_started(self):
        with patch.object(text_editor, "editor_command", return_value=None), patch.object(
            text_editor.subprocess, "Popen"
        ) as popen:
            self.assertFalse(text_editor.open_at_line(self.file, 1))
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
