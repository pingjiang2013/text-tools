# -*- coding: utf-8 -*-
"""Drives the 文本工具 window, kept hidden, for the GUI tests."""

import gc
import os
import tempfile
import time
import tkinter as tk
import unittest
from unittest.mock import patch

try:
    import customtkinter as ctk

    import text_tools_gui
except ModuleNotFoundError:  # customtkinter comes from the script's own metadata.
    text_tools_gui = None

SKIP_REASON = "run with: uv run --with customtkinter"


def release_window(test):
    """Free a test's window here, on the main thread, once it is destroyed.

    Left to the garbage collector it can be freed in a later test's worker
    thread, where each tkinter variable waits a second for the main loop.
    Register this before any other cleanup, so that it runs last.
    """
    for name in [name for name in vars(test) if not name.startswith("_")]:
        delattr(test, name)
    gc.collect()


@unittest.skipIf(text_tools_gui is None, SKIP_REASON)
class WindowTestCase(unittest.TestCase):
    """Opens the window at TOOL, with a temporary directory in self.directory."""

    TOOL = text_tools_gui.DEFAULT_TOOL if text_tools_gui else ""

    def setUp(self):
        self.addCleanup(release_window, self)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = directory.name
        try:
            self.root = ctk.CTk()
        except tk.TclError as error:
            self.skipTest(f"no display: {error}")
        self.addCleanup(self.root.destroy)
        self.root.withdraw()
        for change in (
            # Look for finished work more often than a person needs, to save time.
            patch.object(text_tools_gui, "POLL_INTERVAL_MS", 10),
            # A real question would wait on the screen for an answer.
            patch.object(
                text_tools_gui.messagebox, "askyesno", side_effect=AssertionError("asked")
            ),
        ):
            change.start()
            self.addCleanup(change.stop)
        self.app = text_tools_gui.App(self.root, self.TOOL)
        self.addCleanup(lambda: self.root.after_cancel(self.app.poll_id))
        self.panel = self.app.panels[self.TOOL]

    def write(self, name, data):
        path = os.path.join(self.directory, name)
        mode = "wb" if isinstance(data, bytes) else "w"
        with open(path, mode, **({} if mode == "wb" else {"encoding": "utf-8", "newline": ""})) as f:
            f.write(data)
        return path

    def read_bytes(self, path):
        with open(path, "rb") as f:
            return f.read()

    def settle(self):
        """Wait for the worker thread, including work a finished step starts."""
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            self.root.update()
            if not self.app.busy and self.app.events.empty():
                break
            time.sleep(0.01)
        self.root.update()
        self.assertFalse(self.app.busy)

    def load(self, path):
        self.app.input_path.set(path)
        self.app.load()
        self.settle()

    def status(self, panel=None):
        return (panel or self.panel).status()

    def action(self, panel=None):
        button = (panel or self.panel).main_button
        return button.cget("state"), button.cget("text")

    def box(self, box):
        return box.get("1.0", "end").rstrip("\n")

    def continue_shown(self, panel=None):
        return bool((panel or self.panel).continue_button.winfo_manager())
