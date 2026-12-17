# -*- coding: utf-8 -*-
"""Pieces shared by the tool panels of the 文本工具 window (text_tools_gui.py).

Each tool is a ToolPanel. The window owns the input file, its encoding, the
worker thread and the sidebar; a panel owns its options, preview and Save.
"""

from __future__ import annotations

import contextlib
import io
import os
import sys
import re
from typing import NamedTuple

import customtkinter as ctk

from gui_common import (
    ACCENT,
    ACCENT_HOVER,
    BORDER,
    FIELD,
    HOVER,
    MUTED,
    SUCCESS,
    TEXT,
    TEXT_FILE_TYPES,
    WARNING,
    Fonts,
    FormError,
    card,
    entry,
    form_label,
    outline_button,
    wrap_width,
)
from text_editor import open_at_line
from text_io import read_decoded
from util_common import same_file

PREVIEW_LINES = 500
FORM_LABEL_WIDTH = 124  # Fits 要删除的内容 with its padding.
PREVIEW_LINE_CHARS = 500  # A very long line can make the text box crawl.
READY_MESSAGE = "选择文件后可先预览，保存时才会写入，原文件不会被修改"

AUTO_ENCODING = "自动检测"
ENCODINGS = {
    AUTO_ENCODING: None,
    "UTF-8": "utf-8-sig",
    "GB18030": "gb18030",
    "Big5": "big5",
    "Shift-JIS": "cp932",
    "EUC-JP": "euc_jp",
    "UTF-16": "utf-16",
    "UTF-16 LE": "utf-16-le",
    "UTF-16 BE": "utf-16-be",
    "UTF-32": "utf-32",
    "UTF-32 LE": "utf-32-le",
    "UTF-32 BE": "utf-32-be",
}


class Document(NamedTuple):
    """An input file as read for the panels. text keeps its line endings."""

    path: str
    text: str
    encoding: str
    replaced: int


def check_input(input_path: str) -> None:
    if not input_path.strip():
        raise FormError("请选择要处理的文件")
    if not os.path.isfile(input_path):
        raise FormError("找不到输入文件")


def check_output(input_path: str, output_path: str) -> str:
    """Return the path to write. A bare file name goes next to the input file."""
    check_input(input_path)
    if not output_path.strip():
        raise FormError("请选择输出文件")
    path = os.path.join(os.path.dirname(input_path), output_path.strip())
    if same_file(input_path, path):
        raise FormError("输出文件不能与输入文件相同")
    if os.path.isdir(path):
        raise FormError("输出路径是文件夹，请填写文件名")
    if not os.path.isdir(os.path.dirname(os.path.abspath(path))):
        raise FormError("输出文件夹不存在")
    return path


def encoding_label(encoding: str) -> str:
    # utf-8-sig only means a byte order mark is removed if there is one.
    return "UTF-8" if encoding == "utf-8-sig" else encoding


def replaced_warning(replaced: int) -> str:
    return f"有 {replaced} 处无法解码，已标记为 �，请确认编码是否正确"


@contextlib.contextmanager
def quietly():
    """The cores report to the console, which may not exist or show every character."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        yield


def read_document(path: str, encoding=None) -> Document:
    with quietly():
        text, used, replaced = read_decoded(path, encoding)
    return Document(path, text, used, replaced)


def clip_line(line: str) -> str:
    text = line.rstrip("\r\n")
    if len(text) > PREVIEW_LINE_CHARS:
        text = text[:PREVIEW_LINE_CHARS] + "……"
    return text


def clip_lines(lines: list) -> str:
    """Join the lines a preview pane shows, saying so when some are left out."""
    text = "\n".join(clip_line(line) for line in lines[:PREVIEW_LINES])
    if len(lines) > PREVIEW_LINES:
        text += f"\n\n…… 仅预览前 {PREVIEW_LINES} 行，共 {len(lines)} 行"
    return text


def clip_rows(rows: list) -> str:
    """Join the rows of a list pane, saying so when some are left out."""
    text = "\n".join(rows[:PREVIEW_LINES])
    if len(rows) > PREVIEW_LINES:
        text += f"\n\n…… 仅显示前 {PREVIEW_LINES} 个，共 {len(rows)} 个"
    return text


def titles_text(titles: list, out_of_sequence: list = ()) -> str:
    """Each title's line number and text, then the lines left as body text
    because their chapter number breaks the sequence."""
    text = clip_rows([f"{number}\t{clip_line(line).strip()}" for number, line in titles])
    if out_of_sequence:
        text += "\n\n章节号不按顺序、当作正文的行：\n" + clip_rows(
            [f"{number}\t{clip_line(line).strip()}" for number, line in out_of_sequence]
        )
    return text.lstrip("\n")


def line_of_original(row: int, text: str) -> int | None:
    """The file line on a row of a pane filled by clip_lines."""
    return row if row <= PREVIEW_LINES else None


def line_of_listed(row: int, text: str) -> int | None:
    """The file line on a row of a list, whose rows start "line number, tab"."""
    match = re.match(r"(\d+)\t", text)
    return int(match[1]) if match else None


# Widgets in the shared look; the plainer ones come from gui_common.


def form_card(parent) -> ctk.CTkFrame:
    """A card of labelled rows. The label column has one width in every card,
    so the window's input file lines up with each tool's own fields."""
    form = card(parent)
    form.grid_columnconfigure(0, minsize=FORM_LABEL_WIDTH)
    form.grid_columnconfigure(1, weight=1)
    return form


def primary_button(parent, fonts: Fonts, text, command) -> ctk.CTkButton:
    return ctk.CTkButton(
        parent,
        text=text,
        width=170,
        height=40,
        font=fonts.action,
        fg_color=HOVER,
        hover_color=ACCENT_HOVER,
        text_color="#FFFFFF",
        text_color_disabled=MUTED,
        state="disabled",
        command=command,
    )


def set_primary(button: ctk.CTkButton, enabled: bool, text: str) -> None:
    if enabled:
        button.configure(state="normal", fg_color=ACCENT, text=text)
    else:
        button.configure(state="disabled", fg_color=HOVER, text=text)


def path_row(parent, fonts: Fonts, label, variable, button_text, command, row):
    form_label(parent, fonts, label, row)
    top = 14 if row == 0 else 6
    field = entry(parent, fonts, variable)
    field.grid(row=row, column=1, sticky="ew", pady=(top, 6))
    button = outline_button(parent, fonts, button_text, command)
    button.grid(row=row, column=2, padx=14, pady=(top, 6))
    return field, button


def textbox(parent, fonts: Fonts) -> ctk.CTkTextbox:
    return ctk.CTkTextbox(
        parent,
        font=fonts.body,
        fg_color=FIELD,
        text_color=TEXT,
        border_color=BORDER,
        border_width=1,
        wrap="char",
        state="disabled",
    )


def pane(parent, fonts: Fonts, title: str, column: int) -> ctk.CTkTextbox:
    """One of two side-by-side text panes, titled in row 1 and shown in row 2."""
    left = 14 if column == 0 else 5
    right = 14 if column == 1 else 5
    ctk.CTkLabel(
        parent, text=title, font=fonts.body, text_color=MUTED, anchor="w"
    ).grid(row=1, column=column, sticky="ew", padx=(left, right))
    box = textbox(parent, fonts)
    box.grid(row=2, column=column, sticky="nsew", padx=(left, right), pady=(0, 14))
    return box


def set_text(box: ctk.CTkTextbox, text: str) -> None:
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("end", text)
    box.configure(state="disabled")


class ToolPanel(ctk.CTkFrame):
    """One tool in the window. Subclasses build their widgets in build()."""

    key = ""
    title = ""
    description = ""
    needs_file = True  # Uses the window's input file and encoding.

    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.fonts: Fonts = app.fonts
        self.document: Document | None = None
        self.result_path = ""
        self.output_for = ""  # The input the output path was filled in for.
        self.grid_columnconfigure(0, weight=1)
        self.build()

    # For subclasses.

    def build(self) -> None:
        raise NotImplementedError

    def busy_widgets(self) -> list:
        """Widgets to disable while the window is working."""
        return []

    def show_document(self, document: Document) -> None:
        """Called on the main thread when this panel shows a newly read file."""
        self.document = document

    def clear(self) -> None:
        """Forget anything shown for the old document."""

    def update_action(self) -> None:
        """Enable or disable the main button for the current state."""

    # Shared parts.

    def results_card(self, row: int) -> ctk.CTkFrame:
        """A card with the status line on top. Content goes from row 1."""
        results = card(self)
        results.grid(row=row, column=0, sticky="nsew", pady=(12, 12))
        self.grid_rowconfigure(row, weight=1)
        results.grid_columnconfigure(0, weight=1)
        self.status_label = ctk.CTkLabel(
            results,
            text=READY_MESSAGE,
            font=self.fonts.strong,
            text_color=MUTED,
            anchor="w",
            justify="left",
        )
        self.status_label.grid(
            row=0, column=0, columnspan=3, sticky="ew", padx=14, pady=(10, 4)
        )
        # Keep long messages, such as an output path, inside the window.
        results.bind(
            "<Configure>",
            lambda event: self.status_label.configure(
                wraplength=wrap_width(self, event.width)
            ),
        )
        return results

    def actions_row(self, row: int) -> ctk.CTkFrame:
        """The bottom row. Add the main button after the continue button."""
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=row, column=0, sticky="e", pady=(0, 16))
        self.continue_button = outline_button(
            actions, self.fonts, "用结果继续 →", self.continue_with_result, width=130, height=40
        )
        return actions

    def open_lines_from(self, box: ctk.CTkTextbox, line_of) -> None:
        """Double-clicking a row of box opens the input file there in an editor.

        line_of(row, text) gives the row's file line, or None if it has none.
        """

        def double_clicked(event) -> None:
            index = box.index(f"@{event.x},{event.y}")
            shown = box.dlineinfo(index)
            if shown and event.y >= shown[1] + shown[3]:
                return  # In the empty space below the last row.
            self.open_row(box, int(index.split(".")[0]), line_of)

        box.bind("<Double-Button-1>", double_clicked)

    def open_row(self, box: ctk.CTkTextbox, row: int, line_of) -> None:
        if self.document is None or box.compare("end-1c", "==", "1.0"):
            return
        line = line_of(row, box.get(f"{row}.0", f"{row}.end"))
        if line is None:
            return
        path = self.document.path
        if not os.path.isfile(path):
            self.set_status("找不到输入文件", WARNING)
            return
        try:
            opened = open_at_line(path, line)
        except OSError as error:
            self.set_status(f"无法打开编辑器：{error}", WARNING)
            return
        if not opened:
            editors = (
                "VS Code 或 Sublime Text"
                if sys.platform == "darwin"
                else "VS Code、Notepad++ 或 Sublime Text"
            )
            self.set_status(f"没有找到能跳到指定行的编辑器，请安装 {editors}", WARNING)

    def output_row(self, parent, row: int) -> None:
        self.output_path = ctk.StringVar()
        self.output_entry, self.output_button = path_row(
            parent, self.fonts, "输出文件", self.output_path, "另存为…", self.browse_output, row
        )

    def browse_output(self) -> None:
        from tkinter import filedialog

        base = self.document.path if self.document else self.app.input_path.get()
        current = os.path.join(os.path.dirname(base), self.output_path.get().strip())
        chosen = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            filetypes=TEXT_FILE_TYPES,
            defaultextension=".txt",
            initialdir=os.path.dirname(current) or None,
            initialfile=os.path.basename(current) or None,
            # Save asks instead, so a typed path gets the same question.
            confirmoverwrite=False,
        )
        if chosen:
            self.output_path.set(os.path.normpath(chosen))

    def fill_output(self, input_path: str, default: str) -> None:
        """Suggest an output, keeping one the user chose for this same input."""
        if input_path != self.output_for or not self.output_path.get().strip():
            self.output_path.set(default)
        self.output_for = input_path

    def output_target(self) -> str | None:
        """The checked output path, or None after showing why it can't be used."""
        input_path = self.document.path
        try:
            path = check_output(input_path, self.output_path.get())
        except FormError as error:
            self.set_status(error.args[0], WARNING)
            return None
        if os.path.exists(path) and not self.app.confirm_overwrite(path):
            return None
        return path

    def forget_document(self, message: str = "", colour=MUTED) -> None:
        self.document = None
        self.clear()
        self.hide_continue()
        self.update_action()
        if message:
            self.set_status(message, colour)

    def set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for widget in self.busy_widgets():
            widget.configure(state=state)
        if hasattr(self, "continue_button"):
            self.continue_button.configure(state=state)
        self.update_action()

    def show_summary(self, summary: str) -> None:
        """Show a preview summary, with a warning about undecodable bytes."""
        replaced = self.document.replaced if self.document else 0
        if replaced:
            self.set_status(f"{summary}。{replaced_warning(replaced)}", WARNING)
        else:
            self.set_status(summary, TEXT)

    def compute(self, work, status: str, done) -> None:
        """Work out a preview on the worker thread, dropping it if the file changed."""
        document = self.document

        def finish(result) -> None:
            if document is self.document:
                done(result)

        self.app.run(work, status, finish, failed=self.clear)

    def show_saved(
        self, message: str, path: str, replaced: int = 0, encoding: str = "UTF-8"
    ) -> None:
        """Report a file written in encoding, a label of ENCODINGS."""
        if replaced:
            self.set_status(f"{message}。{replaced_warning(replaced)}", WARNING)
        else:
            self.set_status(message, SUCCESS)
        self.offer_continue(path, encoding)

    def offer_continue(self, path: str, encoding: str = "UTF-8") -> None:
        """Show 用结果继续 for a file just written in encoding, a label of
        ENCODINGS. main_button must be packed."""
        self.result_path = path
        self.result_encoding = encoding
        self.continue_button.pack(side="left", padx=(0, 10), before=self.main_button)

    def hide_continue(self) -> None:
        self.result_path = ""
        if hasattr(self, "continue_button"):
            self.continue_button.pack_forget()

    def continue_with_result(self) -> None:
        if self.result_path and not self.app.busy:
            self.app.continue_with(self.result_path, self.result_encoding)

    def set_status(self, message: str, colour) -> None:
        self.status_label.configure(text=message, text_color=colour)

    def status(self) -> str:
        return self.status_label.cget("text")
