# -*- coding: utf-8 -*-
"""Open a text file at a line in an editor that is already installed."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

# A portable copy, which Windows has no record of.
PORTABLE_NOTEPAD_PLUS_PLUS = Path(r"C:\Soft\notepad++\notepad++.exe")


def _colon_line(path: str, line: int) -> list:
    return [f"{path}:{line}"]


def _vscode(path: str, line: int) -> list:
    return ["--goto", f"{path}:{line}"]


def _notepad_plus_plus(path: str, line: int) -> list:
    return [f"-n{line}", path]


def _xed(path: str, line: int) -> list:
    return ["--line", str(line), path]


def _windows_editors() -> list:
    """Notepad++ first: it starts faster than VS Code."""
    folders = [
        Path(os.environ[name])
        for name in ("ProgramFiles", "ProgramFiles(x86)")
        if os.environ.get(name)
    ]
    vscode = [folder / "Microsoft VS Code" / "Code.exe" for folder in folders]
    if os.environ.get("LOCALAPPDATA"):
        vscode.insert(
            0, Path(os.environ["LOCALAPPDATA"], "Programs", "Microsoft VS Code", "Code.exe")
        )
    command = shutil.which("code")
    if command:
        # PATH has bin\code.cmd, which would flash a console window and let
        # cmd.exe misread characters such as & in a file name.
        vscode.insert(0, Path(command).parent.parent / "Code.exe")
    return [
        (PORTABLE_NOTEPAD_PLUS_PLUS, _notepad_plus_plus),
        *((folder / "Notepad++" / "notepad++.exe", _notepad_plus_plus) for folder in folders),
        *((path, _vscode) for path in vscode),
        *((folder / "Sublime Text" / "sublime_text.exe", _colon_line) for folder in folders),
    ]


def _other_editors() -> list:
    editors = [
        (shutil.which("code"), _vscode),
        (
            "/Applications/Visual Studio Code.app/Contents/Resources/app/bin/code",
            _vscode,
        ),
        (shutil.which("subl"), _colon_line),
        ("/Applications/Sublime Text.app/Contents/SharedSupport/bin/subl", _colon_line),
    ]
    if sys.platform == "darwin":
        editors.append((shutil.which("xed"), _xed))  # Xcode's
    return editors


def editor_command(path: str, line: int) -> list | None:
    """The command that shows line (from 1) of path, or None without an editor."""
    path = os.path.abspath(path)
    for program, arguments in _windows_editors() if os.name == "nt" else _other_editors():
        if program and os.path.isfile(program):
            return [str(program), *arguments(path, line)]
    return None


def open_at_line(path: str, line: int) -> bool:
    """Show line (from 1) of path. False when no suitable editor is installed."""
    command = editor_command(path, line)
    if command is None:
        return False
    subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return True
