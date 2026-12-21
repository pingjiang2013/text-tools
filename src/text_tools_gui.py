#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""文本工具: one window for the text tools.

Run with ``uv run text_tools_gui.py``. The sidebar switches between tools. The
single-file tools share the input file and its encoding, so a file is chosen
once, and "用结果继续" makes a saved result the next input. Nothing is written
until a tool's Save is pressed, and input files are never modified, except that
文本合并 rewrites non-UTF-8 sources as UTF-8, as merge_texts.py does.

    uv run text_tools_gui.py [--tool remove-lines] [input.txt]
"""

from __future__ import annotations

import argparse
import math
import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

import chapter_numbers_gui
import convert_encoding_gui
import fix_text_linebreaks_gui
import fullwidth_to_halfwidth_gui
import gui_panel
import join_text_lines_gui
import merge_texts_gui
import normalize_body_indent_gui
import normalize_quotes_gui
import remove_blank_lines_gui
import remove_lines_by_content_gui
import remove_spaces_gui
import replace_chinese_chars_gui
import split_chapters_gui
import title_indent_gui
import title_spacing_gui
from gui_common import (
    ACCENT,
    BACKGROUND,
    BORDER,
    CARD,
    DANGER,
    FIELD,
    HOVER,
    MUTED,
    PRESENT_WINDOW_DELAY_MS,
    TEXT,
    WARNING,
    present_window,
    set_window_icon,
    set_windows_app_id,
)
from gui_panel import (
    AUTO_ENCODING,
    ENCODINGS,
    TEXT_FILE_TYPES,
    Fonts,
    FormError,
    check_input,
)

# Shown in the window. A release's tag is this with a v in front.
VERSION = "1.3.0"

SCRIPT_DIR = Path(__file__).resolve().parent
ICON_ICO = SCRIPT_DIR / "text_tools.ico"
ICON_PNG = SCRIPT_DIR / "text_tools.png"
WINDOWS_APP_ID = "text-tools.text-tools"
WINDOW_TITLE = "文本工具"
POLL_INTERVAL_MS = 50
MIN_WIDTH, MIN_HEIGHT = 900, 600
SIDEBAR_WIDTH = 190
SIDEBAR_BOTTOM_MARGIN = 12
# What the worker thread puts on App.events.
DONE, FAILED = "done", "failed"

# Sidebar order, in groups.
GROUPS = (
    (
        "单个文件",
        (
            normalize_quotes_gui.Panel,
            fix_text_linebreaks_gui.Panel,
            join_text_lines_gui.Panel,
            remove_lines_by_content_gui.Panel,
            remove_blank_lines_gui.Panel,
            remove_spaces_gui.Panel,
            chapter_numbers_gui.Panel,
            title_spacing_gui.Panel,
            title_indent_gui.Panel,
            normalize_body_indent_gui.Panel,
            replace_chinese_chars_gui.Panel,
            fullwidth_to_halfwidth_gui.Panel,
            convert_encoding_gui.Panel,
            split_chapters_gui.Panel,
        ),
    ),
    ("多个文件", (merge_texts_gui.Panel,)),
)
PANELS = [panel for _, panels in GROUPS for panel in panels]
TOOL_KEYS = [panel.key for panel in PANELS]
DEFAULT_TOOL = fix_text_linebreaks_gui.TOOL  # Not the first panel: most files start here.


class App:
    def __init__(self, root: ctk.CTk, tool: str = DEFAULT_TOOL) -> None:
        self.root = root
        self.events: queue.Queue = queue.Queue()
        self.busy = False
        self.document = None
        self.active = None
        self.last_file_tool = DEFAULT_TOOL

        root.title(WINDOW_TITLE)
        root.geometry("1120x760")
        root.minsize(MIN_WIDTH, MIN_HEIGHT)
        root.configure(fg_color=BACKGROUND)
        set_window_icon(root, ICON_ICO, ICON_PNG)

        self.fonts = Fonts()
        self.input_path = tk.StringVar()
        self.encoding = tk.StringVar(value=AUTO_ENCODING)
        self._build_layout()
        self.panels = {cls.key: cls(self.panel_holder, self) for cls in PANELS}

        self.input_path.trace_add("write", lambda *_: self._input_changed())
        self.encoding.trace_add("write", lambda *_: self._encoding_changed())
        self.poll_id = root.after(POLL_INTERVAL_MS, self._drain_events)
        self.show_tool(tool)

    # Layout

    def _build_layout(self) -> None:
        root = self.root
        root.grid_columnconfigure(1, weight=1)
        root.grid_rowconfigure(0, weight=1)

        sidebar = ctk.CTkFrame(root, fg_color=CARD, corner_radius=0, width=SIDEBAR_WIDTH)
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_propagate(False)
        sidebar.grid_columnconfigure(0, weight=1)
        heading = ctk.CTkFrame(sidebar, fg_color="transparent")
        heading.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 6))
        ctk.CTkLabel(
            heading, text=WINDOW_TITLE, font=self.fonts.action, text_color=TEXT, anchor="w"
        ).pack(side="left")
        self.version_label = ctk.CTkLabel(
            heading, text=f"v{VERSION}", font=self.fonts.body, text_color=MUTED
        )
        self.version_label.pack(side="right")
        self.nav_buttons = {}
        row = 1
        for group, panels in GROUPS:
            ctk.CTkLabel(
                sidebar, text=group, font=self.fonts.body, text_color=MUTED, anchor="w"
            ).grid(row=row, column=0, sticky="ew", padx=18, pady=(14, 2))
            row += 1
            for panel in panels:
                button = ctk.CTkButton(
                    sidebar,
                    text=panel.title,
                    anchor="w",
                    height=36,
                    corner_radius=8,
                    font=self.fonts.body,
                    fg_color="transparent",
                    hover_color=HOVER,
                    text_color=TEXT,
                    text_color_disabled=MUTED,
                    command=lambda key=panel.key: self.show_tool(key),
                )
                button.grid(row=row, column=0, sticky="ew", padx=10, pady=1)
                self.nav_buttons[panel.key] = button
                row += 1
        ctk.CTkFrame(sidebar, fg_color=BORDER, width=1, corner_radius=0).place(
            relx=1.0, rely=0, relheight=1.0, anchor="ne"
        )
        self._fit_sidebar(sidebar)

        content = ctk.CTkFrame(root, fg_color="transparent")
        content.grid(row=0, column=1, sticky="nsew", padx=20)
        content.grid_columnconfigure(0, weight=1)
        content.grid_rowconfigure(2, weight=1)

        header = ctk.CTkFrame(content, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", pady=(16, 8))
        self.title_label = ctk.CTkLabel(
            header, text="", font=self.fonts.title, text_color=TEXT, anchor="w"
        )
        self.title_label.pack(side="left")
        self.description_label = ctk.CTkLabel(
            header, text="", font=self.fonts.body, text_color=MUTED, anchor="w"
        )
        self.description_label.pack(side="left", padx=(14, 0), pady=(6, 0))

        self.file_card = gui_panel.form_card(content)
        self.file_card.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        self.input_entry, self.input_button = gui_panel.path_row(
            self.file_card, self.fonts, "输入文件", self.input_path, "浏览…", self.browse_input, 0
        )
        self.input_entry.bind("<Return>", lambda _event: self.load())
        self.reload_button = gui_panel.outline_button(
            self.file_card, self.fonts, "重新读取", self.load, width=96
        )
        self.reload_button.grid(row=0, column=3, padx=(0, 14), pady=(14, 6))

        gui_panel.form_label(self.file_card, self.fonts, "编码", 1)
        self.encoding_menu = ctk.CTkOptionMenu(
            self.file_card,
            values=list(ENCODINGS),
            variable=self.encoding,
            width=150,
            height=34,
            font=self.fonts.body,
            dropdown_font=self.fonts.body,
            fg_color=FIELD,
            button_color=BORDER,
            button_hover_color=HOVER,
            text_color=TEXT,
        )
        self.encoding_menu.grid(row=1, column=1, sticky="w", pady=(6, 14))

        self.panel_holder = ctk.CTkFrame(content, fg_color="transparent")
        self.panel_holder.grid(row=2, column=0, sticky="nsew")
        self.panel_holder.grid_columnconfigure(0, weight=1)
        self.panel_holder.grid_rowconfigure(0, weight=1)

    def _fit_sidebar(self, sidebar) -> None:
        """Keep the window tall enough to show every tool in the sidebar.

        The fonts, and so the height, differ between systems, so it is measured.
        """
        sidebar.grid_propagate(True)
        self.root.update_idletasks()
        needed = sidebar.winfo_reqheight() + SIDEBAR_BOTTOM_MARGIN
        sidebar.grid_propagate(False)
        # Measuring let it shrink to its contents; give back its own size.
        sidebar.configure(width=SIDEBAR_WIDTH, height=MIN_HEIGHT)
        # Measured in pixels; minsize takes unscaled sizes and scales them itself.
        scaling = ctk.ScalingTracker.get_window_scaling(self.root)
        self.root.minsize(MIN_WIDTH, max(MIN_HEIGHT, math.ceil(needed / scaling)))

    # Switching tools

    @property
    def active_panel(self):
        return self.panels[self.active]

    def show_tool(self, key: str) -> None:
        if self.busy or key == self.active:
            return
        if self.active is not None:
            self.active_panel.grid_remove()
        self.active = key
        panel = self.active_panel
        panel.grid(row=0, column=0, sticky="nsew")
        self.title_label.configure(text=panel.title)
        self.description_label.configure(text=panel.description)
        for name, button in self.nav_buttons.items():
            if name == key:
                button.configure(fg_color=HOVER, text_color=ACCENT, font=self.fonts.strong)
            else:
                button.configure(fg_color="transparent", text_color=TEXT, font=self.fonts.body)
        if panel.needs_file:
            self.last_file_tool = key
            self.file_card.grid()
            if self.document is not None and panel.document is not self.document:
                panel.show_document(self.document)
        else:
            self.file_card.grid_remove()

    # Input file

    def browse_input(self) -> None:
        current = self.input_path.get()
        chosen = filedialog.askopenfilename(
            parent=self.root,
            filetypes=TEXT_FILE_TYPES,
            initialdir=os.path.dirname(current) or None,
        )
        if chosen:
            self.input_path.set(os.path.normpath(chosen))
            self.load()

    def load(self) -> None:
        """Read the input file for the single-file tools."""
        if self.busy:
            return
        self._forget_document()
        path = self.input_path.get()
        try:
            check_input(path)
        except FormError as error:
            self._forget_document(error.args[0], WARNING)
            return
        encoding = ENCODINGS[self.encoding.get()]
        self.run(
            lambda: gui_panel.read_document(path, encoding),
            "正在读取…",
            self._show_document,
        )

    def continue_with(self, path: str, encoding: str | None = None) -> None:
        """Make a saved result the input of a single-file tool.

        encoding, a label of ENCODINGS, is how to read it, for a result that
        isn't written in the encoding the window was reading with.
        """
        if self.busy:
            return
        if not self.active_panel.needs_file:
            self.show_tool(self.last_file_tool)
        self.input_path.set(path)  # Forgets the document, so no reload follows.
        if encoding is not None:
            self.encoding.set(encoding)
        self.load()

    def _show_document(self, document) -> None:
        self.document = document
        if self.active_panel.needs_file:
            self.active_panel.show_document(document)

    def _forget_document(self, message: str = "", colour=MUTED) -> None:
        self.document = None
        for panel in self.panels.values():
            if panel.needs_file:
                panel.forget_document(message, colour)

    def _input_changed(self) -> None:
        if self.document is not None:
            self._forget_document("输入文件已更改，按回车键读取")

    def _encoding_changed(self) -> None:
        if self.document is not None:
            self.load()

    # Work in the background

    def run(self, work, status: str, done, failed=None) -> None:
        """Run work() on a thread, then done(result), or failed() if it raised."""
        panel = self.active_panel

        def guarded() -> None:
            try:
                result = work()
            except Exception as error:  # Anything else would leave the window busy.
                self.events.put((FAILED, panel, failed, str(error)))
            else:
                self.events.put((DONE, panel, done, result))

        self._set_busy(True)
        panel.set_status(status, MUTED)
        threading.Thread(target=guarded, daemon=True).start()

    def _drain_events(self) -> None:
        try:
            while True:
                kind, panel, callback, value = self.events.get_nowait()
                self._set_busy(False)
                if kind == DONE:
                    callback(value)
                else:
                    if callback is not None:
                        callback()
                    panel.set_status(f"处理失败：{value}", DANGER)
        except queue.Empty:
            pass
        self.poll_id = self.root.after(POLL_INTERVAL_MS, self._drain_events)

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        for widget in (
            self.input_entry,
            self.input_button,
            self.reload_button,
            self.encoding_menu,
            *self.nav_buttons.values(),
        ):
            widget.configure(state=state)
        self.active_panel.set_busy(busy)

    def confirm_overwrite(self, path: str) -> bool:
        return messagebox.askyesno(
            "文件已存在", f"要覆盖 {os.path.basename(path)} 吗？", parent=self.root
        )

    def confirm_overwrite_files(self, folder: str, count: int) -> bool:
        return messagebox.askyesno(
            "文件已存在",
            f"{os.path.basename(folder)} 里已有 {count} 个同名文件，要覆盖吗？",
            parent=self.root,
        )


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="打开文本工具窗口。")
    parser.add_argument(
        "--tool", choices=TOOL_KEYS, default=DEFAULT_TOOL, help="一开始显示的工具"
    )
    parser.add_argument("input", nargs="?", help="要读取的 TXT 文件（单文件工具）")
    return parser.parse_args(argv)


def main(argv=None) -> int:
    args = parse_args(argv)
    set_windows_app_id(WINDOWS_APP_ID)
    ctk.set_appearance_mode("system")
    root = ctk.CTk()
    app = App(root, args.tool)
    if args.input:
        app.continue_with(os.path.abspath(args.input))
    root.after(PRESENT_WINDOW_DELAY_MS, lambda: present_window(root))
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
