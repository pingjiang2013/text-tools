# -*- coding: utf-8 -*-
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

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

    def test_mac_uses_xed_only_from_xcode(self):
        # /usr/bin/xed is on every Mac, but fails without Xcode.
        with patch.object(text_editor.sys, "platform", "darwin"), patch.object(
            text_editor.shutil, "which", side_effect=lambda name: f"/usr/bin/{name}"
        ):
            editors = text_editor._other_editors()

        xed = [path for path, arguments in editors if arguments is text_editor._xed]
        self.assertEqual(xed, [text_editor.XCODE_XED])

    def test_windows_runs_code_exe_not_the_cmd_on_path(self):
        launcher = self.program("VS Code", "bin", "code.cmd")
        with patch.object(text_editor.shutil, "which", return_value=str(launcher)):
            editors = text_editor._windows_editors()

        vscode = [path for path, arguments in editors if arguments is text_editor._vscode]
        self.assertEqual(vscode[0], self.directory / "VS Code" / "Code.exe")

    def test_windows_prefers_notepad_plus_plus(self):
        program = self.program("notepad++.exe")
        with patch.object(text_editor, "_registered_program", return_value=program) as find:
            editors = text_editor._windows_editors()

        find.assert_called_once_with("notepad++.exe")
        self.assertEqual(editors[0], (program, text_editor._notepad_plus_plus))

    def registered(self, entries):
        """What is found when the registry holds entries: {root: path}."""
        registry = MagicMock(HKEY_CURRENT_USER="user", HKEY_LOCAL_MACHINE="machine")

        def open_key(root, key):
            self.assertEqual(key, text_editor.APP_PATHS + r"\notepad++.exe")
            if root not in entries:
                raise FileNotFoundError(key)
            opened = MagicMock()
            opened.__enter__.return_value = root
            return opened

        registry.OpenKey.side_effect = open_key
        registry.QueryValueEx.side_effect = lambda root, name: (entries[root], 1)
        with patch.object(text_editor, "winreg", registry):
            return text_editor._registered_program("notepad++.exe")

    def test_registry_gives_the_program(self):
        user = self.program("user", "notepad++.exe")
        machine = self.program("machine", "notepad++.exe")
        missing = str(self.directory / "missing.exe")
        for entries, expected in (
            ({"machine": str(machine)}, machine),
            ({"machine": f'"{machine}"'}, machine),
            ({"user": str(user), "machine": str(machine)}, user),
            ({"user": missing, "machine": str(machine)}, machine),
            ({"machine": missing}, None),
            ({}, None),
        ):
            with self.subTest(entries):
                self.assertEqual(self.registered(entries), expected)

    def test_without_a_registry_no_program_is_found(self):
        with patch.object(text_editor, "winreg", None):
            self.assertIsNone(text_editor._registered_program("notepad++.exe"))

    def test_without_an_editor_nothing_is_started(self):
        with patch.object(text_editor, "editor_command", return_value=None), patch.object(
            text_editor.subprocess, "Popen"
        ) as popen:
            self.assertFalse(text_editor.open_at_line(self.file, 1))
        popen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
