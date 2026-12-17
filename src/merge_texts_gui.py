#!/usr/bin/env python
# -*- coding: utf-8 -*-
# /// script
# requires-python = ">=3.11"
# dependencies = [
#     "customtkinter>=6,<7",
#     "chardet>=5,<6",
# ]
# ///
"""The 文本合并 tool of the 文本工具 window, for merge_texts.py.

Run with ``uv run merge_texts_gui.py`` to open the window at this tool.
Choosing a folder lists its files in Windows Explorer's name order. They can
then be reordered or left out of the merge. As with merge_texts.py, merging
rewrites any source file that isn't UTF-8 as UTF-8, after backing it up unless
that is switched off.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk
from tkinter import filedialog, font as tkfont, ttk
from typing import NamedTuple

import customtkinter as ctk

import gui_panel
import merge_texts as core
from gui_common import (
    ACCENT,
    ACCENT_HOVER,
    BORDER,
    CARD,
    FIELD,
    HOVER,
    MUTED,
    SUCCESS,
    TEXT,
    UI_FONT,
    WARNING,
)
from gui_panel import TEXT_FILE_TYPES, FormError, ToolPanel, quietly
from util_common import same_file

TOOL = "merge"
DEFAULT_EXTENSION = ".txt"
DEFAULT_OUTPUT_NAME = "merged.txt"
# Shift and Control, plus Command on a Mac. That bit means Num Lock on Windows.
SELECTION_MODIFIERS = 0x000D if sys.platform == "darwin" else 0x0005


class FileRow(NamedTuple):
    name: str
    lines: int
    size: int


def check_folder(folder: str) -> None:
    if not folder.strip():
        raise FormError("请选择文件夹")
    if not os.path.isdir(folder):
        raise FormError("找不到文件夹")


def normalize_extension(text: str) -> str:
    extension = text.strip()
    if not extension.strip("."):
        raise FormError("请填写扩展名")
    return extension if extension.startswith(".") else "." + extension


def check_output(folder: str, names: list, output: str) -> str:
    """Return the path to write. A bare file name goes in the chosen folder."""
    if not output.strip():
        raise FormError("请选择输出文件")
    path = os.path.join(folder, output.strip())
    if os.path.isdir(path):
        raise FormError("输出路径是文件夹，请填写文件名")
    if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
        raise FormError("输出文件夹不存在")
    if any(same_file(os.path.join(folder, name), path) for name in names):
        raise FormError("输出文件不能是要合并的文件")
    return path


def move_rows(rows: list, selected: list, delta: int) -> tuple:
    """Move the selected rows one place up (-1) or down (+1), keeping their order.

    Rows already against the end stop there, and the rest close up behind them.
    Returns the new rows and the new positions of the selected rows.
    """
    rows = list(rows)
    chosen = set(selected)
    for index in sorted(chosen, reverse=delta > 0):
        target = index + delta
        if 0 <= target < len(rows) and target not in chosen:
            rows[index], rows[target] = rows[target], rows[index]
            chosen.remove(index)
            chosen.add(target)
    return rows, sorted(chosen)


def move_row(rows: list, source: int, target: int) -> list:
    """Move one row so that it ends up at position ``target``."""
    rows = list(rows)
    rows.insert(target, rows.pop(source))
    return rows


def remove_rows(rows: list, selected: list) -> list:
    chosen = set(selected)
    return [row for index, row in enumerate(rows) if index not in chosen]


def format_size(size: int) -> str:
    if size < 0:
        return "?"
    if size < 1024:
        return f"{size} B"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / (1024 * 1024):.1f} MB"


def read_rows(folder: str, names: list) -> list:
    return [FileRow(n, *core.file_stats(os.path.join(folder, n))) for n in names]


def merged_message(count: int, path: str, result: core.MergeResult, backup: bool) -> str:
    message = f"已合并 {count} 个文件：{path}"
    if result.converted:
        tail = "原文件已备份为 .bak" if backup else "未备份"
        message += f"。其中 {result.converted} 个已改写为 UTF-8，{tail}"
    if result.replaced:
        message += f"。有 {result.replaced} 处无法解码，已标记为 �，请确认编码是否正确"
    return message


class Panel(ToolPanel):
    key = TOOL
    title = "文本合并"
    description = "把文件夹中的文本文件按资源管理器的顺序合并成一个文件"
    needs_file = False

    def build(self) -> None:
        self.rows: list = []
        self.scanned_folder = ""
        self.drag_index = None
        self.folder = tk.StringVar()
        self.extension = tk.StringVar(value=DEFAULT_EXTENSION)
        self.output_path = tk.StringVar()
        self.backup = tk.BooleanVar(value=True)
        fonts = self.fonts

        form = gui_panel.form_card(self)
        form.grid(row=0, column=0, sticky="ew")

        self.folder_entry, self.folder_button = gui_panel.path_row(
            form, fonts, "文件夹", self.folder, "浏览…", self.browse_folder, 0
        )
        self.folder_entry.bind("<Return>", lambda _event: self.scan())

        gui_panel.form_label(form, fonts, "扩展名", 1)
        extension_row = ctk.CTkFrame(form, fg_color="transparent")
        extension_row.grid(row=1, column=1, sticky="w", pady=(6, 6))
        self.extension_entry = gui_panel.entry(
            extension_row, fonts, self.extension, width=100
        )
        self.extension_entry.pack(side="left")
        self.extension_entry.bind("<Return>", lambda _event: self.scan())
        self.scan_button = gui_panel.outline_button(
            extension_row, fonts, "重新扫描", self.scan, width=96
        )
        self.scan_button.pack(side="left", padx=(10, 0))

        self.output_entry, self.output_button = gui_panel.path_row(
            form, fonts, "输出文件", self.output_path, "另存为…", self.browse_output, 2
        )

        self.backup_box = ctk.CTkCheckBox(
            form,
            text="合并时非 UTF-8 的源文件会被改写为 UTF-8，改写前备份为 .bak",
            variable=self.backup,
            font=fonts.body,
            text_color=TEXT,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            border_color=BORDER,
            checkbox_width=20,
            checkbox_height=20,
            border_width=2,
        )
        self.backup_box.grid(row=3, column=1, columnspan=2, sticky="w", pady=(6, 14))

        files = self.results_card(1)
        files.grid_rowconfigure(1, weight=1)
        self.set_status("选择文件夹后会列出文件，可调整顺序后再合并", MUTED)
        self._build_file_list(files)

        buttons = ctk.CTkFrame(files, fg_color="transparent")
        buttons.grid(row=1, column=2, sticky="n", padx=14, pady=(0, 14))
        self.up_button = gui_panel.outline_button(
            buttons, fonts, "上移", lambda: self.move_selection(-1)
        )
        self.up_button.pack(pady=(0, 8))
        self.down_button = gui_panel.outline_button(
            buttons, fonts, "下移", lambda: self.move_selection(1)
        )
        self.down_button.pack(pady=(0, 8))
        self.remove_button = gui_panel.outline_button(
            buttons, fonts, "移除", self.remove_selection
        )
        self.remove_button.pack()

        actions = self.actions_row(2)
        self.main_button = gui_panel.primary_button(actions, fonts, "合并", self.merge)
        self.main_button.pack(side="left")

        self.folder.trace_add("write", lambda *_: self._discard_list())
        self.extension.trace_add("write", lambda *_: self._discard_list())

    def _build_file_list(self, parent) -> None:
        holder = ctk.CTkFrame(parent, fg_color="transparent")
        holder.grid(row=1, column=0, columnspan=2, sticky="nsew", padx=(14, 0), pady=(0, 14))
        holder.grid_columnconfigure(0, weight=1)
        holder.grid_rowconfigure(0, weight=1)

        window = self.winfo_toplevel()
        self.list_style = ttk.Style(window)
        self.list_style.theme_use("clam")
        self.tree = ttk.Treeview(
            holder,
            columns=("number", "name", "lines", "size"),
            show="headings",
            selectmode="extended",
            style="Merge.Treeview",
        )
        # CustomTkinter scales its own widgets for the display, but not this one.
        scale = ctk.ScalingTracker.get_window_scaling(window)
        columns = (
            ("number", "#", 44, "center", False),
            ("name", "文件名", 320, "w", True),
            ("lines", "行数", 70, "e", False),
            ("size", "大小", 84, "e", False),
        )
        for column, title, width, anchor, stretch in columns:
            self.tree.heading(column, text=title, anchor=anchor)
            self.tree.column(
                column, width=round(width * scale), anchor=anchor, stretch=stretch
            )
        self.tree.grid(row=0, column=0, sticky="nsew")
        scrollbar = ctk.CTkScrollbar(holder, command=self.tree.yview)
        scrollbar.grid(row=0, column=1, sticky="ns", padx=(4, 0))
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.bind("<ButtonPress-1>", self._drag_start)
        self.tree.bind("<B1-Motion>", self._drag_motion)
        self.tree.bind("<ButtonRelease-1>", self._drag_end)
        self.tree.bind("<Delete>", lambda _event: self.remove_selection())

        self._apply_list_style(ctk.get_appearance_mode())
        ctk.AppearanceModeTracker.add(self._apply_list_style, self.tree)

    def _apply_list_style(self, mode: str) -> None:
        """Colour the list, which CustomTkinter's themes don't reach."""
        pick = 1 if mode.lower() == "dark" else 0
        window = self.winfo_toplevel()
        scale = ctk.ScalingTracker.get_window_scaling(window)
        row_font = (UI_FONT, -round(13 * scale))
        linespace = tkfont.Font(root=window, font=row_font).metrics("linespace")
        self.list_style.configure(
            "Merge.Treeview",
            background=FIELD[pick],
            fieldbackground=FIELD[pick],
            foreground=TEXT[pick],
            bordercolor=BORDER[pick],
            lightcolor=FIELD[pick],
            darkcolor=FIELD[pick],
            font=row_font,
            rowheight=linespace + round(8 * scale),
        )
        self.list_style.map(
            "Merge.Treeview",
            background=[("selected", ACCENT[pick])],
            foreground=[("selected", "#FFFFFF")],
        )
        self.list_style.configure(
            "Merge.Treeview.Heading",
            background=CARD[pick],
            foreground=MUTED[pick],
            bordercolor=BORDER[pick],
            lightcolor=CARD[pick],
            darkcolor=CARD[pick],
            font=row_font,
            relief="flat",
        )
        self.list_style.map(
            "Merge.Treeview.Heading", background=[("active", HOVER[pick])]
        )

    def busy_widgets(self) -> list:
        return [
            self.folder_entry,
            self.folder_button,
            self.extension_entry,
            self.scan_button,
            self.output_entry,
            self.output_button,
            self.backup_box,
            self.up_button,
            self.down_button,
            self.remove_button,
        ]

    # Actions

    def browse_folder(self) -> None:
        chosen = filedialog.askdirectory(
            parent=self.winfo_toplevel(), initialdir=self.folder.get() or None
        )
        if chosen:
            self.folder.set(os.path.normpath(chosen))
            self.scan()

    def browse_output(self) -> None:
        folder = self.folder.get()
        current = os.path.join(folder, self.output_path.get().strip())
        chosen = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            filetypes=TEXT_FILE_TYPES,
            defaultextension=".txt",
            initialdir=os.path.dirname(current) or None,
            initialfile=os.path.basename(current) or None,
            # merge() asks instead, so a typed path gets the same question.
            confirmoverwrite=False,
        )
        if chosen:
            self.output_path.set(os.path.normpath(chosen))

    def scan(self) -> None:
        if self.app.busy:
            return
        folder = self.folder.get()
        try:
            check_folder(folder)
            extension = normalize_extension(self.extension.get())
        except FormError as error:
            self._set_rows([])
            self.set_status(error.args[0], WARNING)
            return
        if folder != self.scanned_folder or not self.output_path.get().strip():
            self.output_path.set(os.path.join(folder, DEFAULT_OUTPUT_NAME))
        output = os.path.join(folder, self.output_path.get().strip())

        def work():
            names = core.list_text_files(folder, extension, output)
            return folder, extension, read_rows(folder, names)

        self.app.run(work, "正在读取文件夹…", self._show_scanned)

    def merge(self) -> None:
        if self.app.busy or not self.rows:
            return
        folder = self.folder.get()
        names = [row.name for row in self.rows]
        try:
            path = check_output(folder, names, self.output_path.get())
        except FormError as error:
            self.set_status(error.args[0], WARNING)
            return
        if os.path.exists(path) and not self.app.confirm_overwrite(path):
            return
        backup = self.backup.get()

        def work():
            # merge_texts reports to the console, which may not exist here or
            # may not be able to show its emoji.
            with quietly():
                result = core.merge(folder, names, path, backup=backup)
            # Rewriting a file as UTF-8 changes its size.
            return path, result, backup, read_rows(folder, names)

        self.app.run(work, "正在合并…", self._show_merged)

    def move_selection(self, delta: int) -> None:
        selected = self._selected()
        if self.app.busy or not selected:
            return
        self.rows, selected = move_rows(self.rows, selected, delta)
        self._show_rows(selected)
        self.tree.see(str(selected[0] if delta < 0 else selected[-1]))

    def remove_selection(self) -> None:
        selected = self._selected()
        if self.app.busy or not selected:
            return
        rows = remove_rows(self.rows, selected)
        # Leave the row after the removed ones selected, for removing several.
        next_row = min(selected[0], len(rows) - 1)
        self._set_rows(rows, [next_row] if rows else [])
        self.set_status(f"还剩 {len(rows)} 个文件，重新扫描可恢复", TEXT)

    def _selected(self) -> list:
        return sorted(int(item) for item in self.tree.selection())

    def _drag_start(self, event) -> None:
        self.drag_index = None
        if self.app.busy or event.state & SELECTION_MODIFIERS:
            return
        if self.tree.identify_region(event.x, event.y) == "cell":
            row = self.tree.identify_row(event.y)
            self.drag_index = int(row) if row else None

    def _drag_motion(self, event) -> None:
        if self.drag_index is None or self.app.busy:
            return
        if event.y < 0:
            self.tree.yview_scroll(-1, "units")
        elif event.y > self.tree.winfo_height():
            self.tree.yview_scroll(1, "units")
        row = self.tree.identify_row(event.y)
        if row and int(row) != self.drag_index:
            target = int(row)
            self.rows = move_row(self.rows, self.drag_index, target)
            self.drag_index = target
            self._show_rows([target])

    def _drag_end(self, _event) -> None:
        self.drag_index = None

    # Display

    def _discard_list(self) -> None:
        """The list no longer matches the folder and extension, so forget it."""
        self.hide_continue()
        if self.rows:
            self._set_rows([])
            self.set_status("文件夹或扩展名已更改，请重新扫描", MUTED)

    def _show_scanned(self, result) -> None:
        folder, extension, rows = result
        self.scanned_folder = folder
        self.hide_continue()
        self._set_rows(rows)
        if rows:
            self.set_status(
                f"共 {len(rows)} 个文件，已按资源管理器的顺序排列，可拖动或用右侧按钮调整",
                TEXT,
            )
        else:
            self.set_status(f"文件夹中没有 {extension} 文件", WARNING)

    def _show_merged(self, result) -> None:
        path, merge_result, backup, rows = result
        selected = self._selected()
        self.rows = rows
        self._show_rows(selected)
        self.set_status(
            merged_message(len(rows), path, merge_result, backup),
            WARNING if merge_result.replaced else SUCCESS,
        )
        self.offer_continue(path)

    def _set_rows(self, rows: list, selected=()) -> None:
        self.rows = rows
        self._show_rows(list(selected))
        self.update_action()

    def _show_rows(self, selected: list) -> None:
        """Rows are named by position and updated in place, which keeps the scroll."""
        existing = len(self.tree.get_children())
        for index, row in enumerate(self.rows):
            values = (index + 1, row.name, row.lines, format_size(row.size))
            if index < existing:
                self.tree.item(str(index), values=values)
            else:
                self.tree.insert("", "end", iid=str(index), values=values)
        for index in range(len(self.rows), existing):
            self.tree.delete(str(index))
        self.tree.selection_set([str(index) for index in selected])

    def update_action(self) -> None:
        if self.rows and not self.app.busy:
            gui_panel.set_primary(self.main_button, True, f"合并 {len(self.rows)} 个文件")
        else:
            gui_panel.set_primary(self.main_button, False, "合并")


def main() -> int:
    import text_tools_gui

    return text_tools_gui.main(["--tool", TOOL, *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())
