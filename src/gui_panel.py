# -*- coding: utf-8 -*-
"""Pieces shared by the tool panels of the 文本工具 window (text_tools_gui.py).

Each tool is a ToolPanel. The window owns the input file, its encoding, the
worker thread and the sidebar; a panel owns its options, preview and Save. A
tool for the window's input file is a PreviewPanel: those all read, preview and
save alike, so that such a tool's module holds only what is its own.
"""

from __future__ import annotations

import contextlib
import io
import os
import re
import sys
import tkinter as tk
from tkinter import filedialog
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
    card,
    entry,
    form_label,
    outline_button,
    wrap_width,
)
from text_editor import open_at_line
from text_io import read_decoded, split_lines, without_ending, write_lines
from util_common import FormError, check_output_file, same_file

PREVIEW_LINES = 500
FORM_LABEL_WIDTH = 124  # Fits 要删除的内容 with its padding.
PREVIEW_LINE_CHARS = 500  # A very long line can make the text box crawl.
READY_MESSAGE = "选择文件后可先预览，保存时才会写入，原文件不会被修改"
SAVE = "保存"  # On the main button while there is nothing to save.
OUT_OF_SEQUENCE = "章节号不按顺序、当作正文的行"  # Heads those lines in a list.
UNCHANGED = "……"  # Stands for the lines between two places a pane shows.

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


def launch(tool: str) -> int:
    """Open the window at one tool, for the tool's own script."""
    import text_tools_gui  # It imports every tool, so this can't be at the top.

    return text_tools_gui.main(["--tool", tool, *sys.argv[1:]])


# Files and paths.


class Document(NamedTuple):
    """An input file as read for the panels."""

    path: str
    text: str  # With its own line endings.
    lines: list  # The lines of text, each with its own ending. Not to be changed.
    encoding: str
    replaced: int  # Characters that couldn't be decoded, now �.


@contextlib.contextmanager
def quietly():
    """The cores report to the console, which may not exist or show every character."""
    output = io.StringIO()
    with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
        yield


def read_document(path: str, encoding=None) -> Document:
    with quietly():
        text, used, replaced = read_decoded(path, encoding)
    return Document(path, text, split_lines(text), used, replaced)


def check_input(input_path: str) -> None:
    if not input_path.strip():
        raise FormError("请选择要处理的文件")
    if not os.path.isfile(input_path):
        raise FormError("找不到输入文件")


def typed_path(folder: str, typed: str, missing: str) -> str:
    """The path typed in a field, where a bare name goes in folder. missing is
    the message for an empty field."""
    if not typed.strip():
        raise FormError(missing)
    return os.path.join(folder, typed.strip())


def check_output(input_path: str, output_path: str) -> str:
    """Return the path to write. A bare file name goes next to the input file."""
    check_input(input_path)
    path = typed_path(os.path.dirname(input_path), output_path, "请选择输出文件")
    if same_file(input_path, path):
        raise FormError("输出文件不能与输入文件相同")
    check_output_file(path)
    return path


# What the panels say.


def encoding_label(encoding: str) -> str:
    # utf-8-sig only means a byte order mark is removed if there is one.
    return "UTF-8" if encoding == "utf-8-sig" else encoding


def file_summary(encoding: str, total: int, out_of_sequence: int = 0) -> str:
    """The start of a preview's summary, about the file: 编码 UTF-8，共 120 行."""
    summary = f"编码 {encoding_label(encoding)}，共 {total} 行"
    if out_of_sequence:
        summary += f"，{out_of_sequence} 个章节号不按顺序，当作正文"
    return summary


def replaced_warning(replaced: int) -> str:
    return f"有 {replaced} 处无法解码，已标记为 �，请确认编码是否正确"


def size_text(size: int, byte: str = "字节") -> str:
    if size < 1024:
        return f"{size} {byte}"
    if size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    return f"{size / 1024 / 1024:.1f} MB"


# What the panes show.


def clip_line(line: str) -> str:
    text = without_ending(line)
    if len(text) > PREVIEW_LINE_CHARS:
        text = text[:PREVIEW_LINE_CHARS] + "……"
    return text


def left_out(total: int, unit: str, verb: str = "显示") -> str:
    """The note after a pane's first PREVIEW_LINES items, if it leaves any out."""
    if total <= PREVIEW_LINES:
        return ""
    return f"\n\n…… 仅{verb}前 {PREVIEW_LINES} {unit}，共 {total} {unit}"


def clip_lines(lines: list) -> str:
    """Join the lines a preview pane shows, saying so when some are left out."""
    shown = "\n".join(clip_line(line) for line in lines[:PREVIEW_LINES])
    return shown + left_out(len(lines), "行", "预览")


def clip_rows(rows: list, unit: str = "个") -> str:
    """Join the rows of a list pane, saying so when some are left out."""
    return "\n".join(rows[:PREVIEW_LINES]) + left_out(len(rows), unit)


def listed(number: int, line: str) -> str:
    """A row of a list pane: a line of the file and its number, from 1."""
    return f"{number}\t{clip_line(line)}"


def listed_titles(titles: list) -> list:
    """Rows for (line number, line) pairs, without the lines' indents."""
    return [listed(number, line.strip()) for number, line in titles]


def list_text(rows: list, *notes) -> str:
    """The text of a list pane: its rows, then each (heading, rows) of notes
    that has any rows."""
    parts = [clip_rows(rows)]
    parts += [f"{heading}：\n{clip_rows(more)}" for heading, more in notes if more]
    return "\n\n".join(part for part in parts if part)


def titles_text(titles: list, out_of_sequence: list = ()) -> str:
    """Each title's line number and text, then the lines left as body text
    because their chapter number breaks the sequence."""
    return list_text(
        listed_titles(titles), (OUT_OF_SEQUENCE, listed_titles(out_of_sequence))
    )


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


def path_row(parent, fonts: Fonts, label, variable, button_text, command, row):
    form_label(parent, fonts, label, row)
    top = 14 if row == 0 else 6
    field = entry(parent, fonts, variable)
    field.grid(row=row, column=1, sticky="ew", pady=(top, 6))
    button = outline_button(parent, fonts, button_text, command)
    button.grid(row=row, column=2, padx=14, pady=(top, 6))
    return field, button


def checkbox(parent, fonts: Fonts, text, variable, command=None) -> ctk.CTkCheckBox:
    return ctk.CTkCheckBox(
        parent,
        text=text,
        variable=variable,
        command=command,
        font=fonts.body,
        text_color=TEXT,
        fg_color=ACCENT,
        hover_color=ACCENT_HOVER,
        border_color=BORDER,
        checkbox_width=20,
        checkbox_height=20,
        border_width=2,
    )


def checkbox_row(parent, fonts: Fonts, text, variable, row, command=None):
    """A check box as the last row of a form card."""
    box = checkbox(parent, fonts, text, variable, command)
    box.grid(row=row, column=1, columnspan=2, sticky="w", pady=(6, 14))
    return box


def option_menu(
    parent, fonts: Fonts, values, variable, width, command=None
) -> ctk.CTkOptionMenu:
    return ctk.CTkOptionMenu(
        parent,
        values=values,
        variable=variable,
        command=command,
        width=width,
        height=34,
        font=fonts.body,
        dropdown_font=fonts.body,
        fg_color=FIELD,
        button_color=BORDER,
        button_hover_color=HOVER,
        text_color=TEXT,
    )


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


def set_text(box: ctk.CTkTextbox, text: str) -> None:
    box.configure(state="normal")
    box.delete("1.0", "end")
    box.insert("end", text)
    box.configure(state="disabled")


class ToolPanel(ctk.CTkFrame):
    """One tool in the window."""

    key = ""
    title = ""
    description = ""
    needs_file = False  # Uses the window's input file and encoding.

    def __init__(self, master, app) -> None:
        super().__init__(master, fg_color="transparent")
        self.app = app
        self.fonts: Fonts = app.fonts
        self.result_path = ""  # What 用结果继续 opens.
        self.grid_columnconfigure(0, weight=1)
        self.build()

    # For subclasses.

    def build(self) -> None:
        """Build the widgets, with output_row, results_card and actions_row."""
        raise NotImplementedError

    def output_folder(self) -> str:
        """The folder a bare output name goes in."""
        raise NotImplementedError

    def busy_widgets(self) -> list:
        """Widgets to disable while the window is working."""
        return [self.output_entry, self.output_button]

    def update_action(self) -> None:
        """Enable or disable the main button for the current state."""
        raise NotImplementedError

    # Shared parts.

    def output_row(
        self, parent, row: int, label: str = "输出文件", button_text: str = "另存为…"
    ) -> None:
        self.output_path = tk.StringVar()
        self.output_entry, self.output_button = path_row(
            parent, self.fonts, label, self.output_path, button_text, self.browse_output, row
        )

    def browse_output(self) -> None:
        chosen = self.ask_output(
            os.path.join(self.output_folder(), self.output_path.get().strip())
        )
        if chosen:
            self.output_path.set(os.path.normpath(chosen))

    def ask_output(self, current: str) -> str:
        """Let the user choose the output, starting from current."""
        return filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(),
            filetypes=TEXT_FILE_TYPES,
            defaultextension=".txt",
            initialdir=os.path.dirname(current) or None,
            initialfile=os.path.basename(current) or None,
            # The main button asks instead, so a typed path gets the same question.
            confirmoverwrite=False,
        )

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

    def actions_row(self, row: int, text: str, command) -> None:
        """The bottom row, with the main button and room for 用结果继续."""
        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.grid(row=row, column=0, sticky="e", pady=(0, 16))
        self.continue_button = outline_button(
            actions, self.fonts, "用结果继续 →", self.continue_with_result, width=130, height=40
        )
        self.main_button = primary_button(actions, self.fonts, text, command)
        self.main_button.pack(side="left")

    def set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        for widget in (*self.busy_widgets(), self.continue_button):
            widget.configure(state=state)
        self.update_action()

    def offer_continue(self, path: str, encoding: str = "UTF-8") -> None:
        """Show 用结果继续 for a file just written in encoding, a label of ENCODINGS."""
        self.result_path = path
        self.result_encoding = encoding
        self.continue_button.pack(side="left", padx=(0, 10), before=self.main_button)

    def hide_continue(self) -> None:
        self.result_path = ""
        self.continue_button.pack_forget()

    def continue_with_result(self) -> None:
        if self.result_path and not self.app.busy:
            self.app.continue_with(self.result_path, self.result_encoding)

    def set_status(self, message: str, colour) -> None:
        self.status_label.configure(text=message, text_color=colour)

    def status(self) -> str:
        return self.status_label.cget("text")


class PreviewPanel(ToolPanel):
    """A tool for the window's input file, which previews its result.

    Reading a file or changing an option makes the result and shows it. Save
    writes that same result, whatever has happened to the input file since.
    """

    needs_file = True
    working = ""  # The status while the result is made.

    def __init__(self, master, app) -> None:
        self.document: Document | None = None
        self.result = None  # What make() returned, once it is shown.
        self.shown_options: tuple | None = None  # What it was made with.
        self.boxes: list = []  # The text boxes that show it.
        self.output_for = ""  # The input the output path was filled in for.
        self.suggested = ""  # The output path filled in.
        super().__init__(master, app)

    # For subclasses: what the tool does,

    def options(self) -> tuple:
        """The settings for make(). Raises FormError if one can't be used."""
        return ()

    def make(self, document: Document, *options):
        """The tool's result for a file, made on the worker thread: any setting
        of a widget has to come in as an option."""
        raise NotImplementedError

    def output_lines(self, result) -> list:
        """The lines to save, each with its own line ending."""
        return result.lines

    def write(self, path: str, document: Document, result) -> None:
        """Save the result, on the worker thread."""
        write_lines(path, self.output_lines(result))

    def default_output(self, input_path: str) -> str:
        """The output to suggest for an input file."""
        raise NotImplementedError

    # what it shows,

    def build_form(self, form) -> None:
        """Fill the card of settings, with at least output_row."""
        self.output_row(form, 0)
        form.grid_rowconfigure(1, minsize=8)

    def build_results(self, results) -> None:
        """Fill the card of the preview, with text_boxes."""
        raise NotImplementedError

    def fill_boxes(self, result) -> None:
        raise NotImplementedError

    # and what it says.

    def summary(self, result) -> str:
        """The status above a preview."""
        raise NotImplementedError

    def save_text(self, result) -> str:
        """What the main button offers to do, "" when there is nothing to save."""
        raise NotImplementedError

    def saved_note(self, result) -> str:
        """What the status says was done, once it is saved."""
        raise NotImplementedError

    def saved_encoding(self) -> str:
        """The label of ENCODINGS to read a saved file with."""
        return "UTF-8"

    # The parts of the panel.

    def build(self) -> None:
        form = form_card(self)
        form.grid(row=0, column=0, sticky="ew")
        self.build_form(form)
        self.build_results(self.results_card(1))
        self.actions_row(2, SAVE, self.save)

    def text_boxes(self, results, *boxes, weights=(1, 1)) -> list:
        """Text boxes side by side in the results card, for (title, line_of) pairs.

        line_of(row, text) gives the input file's line on a row, or None: that
        line opens in an editor when the row is double-clicked. A box whose
        rows are no lines of the file has None for line_of itself.
        """
        results.grid_rowconfigure(2, weight=1)
        made = []
        for column, (title, line_of) in enumerate(boxes):
            results.grid_columnconfigure(column, weight=weights[column], uniform="panes")
            padx = (14 if column == 0 else 5, 14 if column == len(boxes) - 1 else 5)
            ctk.CTkLabel(
                results, text=title, font=self.fonts.body, text_color=MUTED, anchor="w"
            ).grid(row=1, column=column, sticky="ew", padx=padx)
            box = textbox(results, self.fonts)
            box.grid(row=2, column=column, sticky="nsew", padx=padx, pady=(0, 14))
            if line_of is not None:
                self.open_lines_from(box, line_of)
            made.append(box)
        self.boxes += made
        return made

    def open_lines_from(self, box: ctk.CTkTextbox, line_of) -> None:
        """Double-clicking a row of box opens the input file there in an editor."""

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

    # From a file to its preview.

    def show_document(self, document: Document) -> None:
        """Preview a newly read file."""
        self.document = document
        self.fill_output()
        self.refresh()

    def forget_document(self, message: str = READY_MESSAGE, colour=MUTED) -> None:
        self.document = None
        self.clear()
        self.hide_continue()
        self.set_status(message, colour)

    def fill_output(self) -> None:
        """Suggest an output, keeping one the user chose for this same input."""
        path = self.document.path
        suggestion = str(self.default_output(path))
        if path != self.output_for or self.output_path.get().strip() in ("", self.suggested):
            self.output_path.set(suggestion)
        self.output_for = path
        self.suggested = suggestion

    def refresh(self) -> None:
        """Make the preview again, as after a changed option."""
        document = self.document
        if document is None or self.app.busy:
            return
        self.clear()
        self.hide_continue()
        try:
            options = self.options()
        except FormError as error:
            self.set_status(error.args[0], WARNING)
            return

        def show(result) -> None:
            if document is self.document:  # Not if the input changed meanwhile.
                self.show_preview(result, options)

        self.app.run(
            lambda: self.make(document, *options), self.working, show, failed=self.clear
        )

    def show_preview(self, result, options: tuple) -> None:
        self.result = result
        self.shown_options = options
        self.fill_boxes(result)
        self.show_message(self.summary(result), TEXT, self.document.replaced)
        self.update_action()

    def clear(self) -> None:
        """Forget the preview."""
        self.result = None
        self.shown_options = None
        for box in self.boxes:
            set_text(box, "")
        self.update_action()

    def show_message(self, message: str, colour, replaced: int) -> None:
        """Set the status, adding a warning if the file had undecodable bytes."""
        if replaced:
            self.set_status(f"{message}。{replaced_warning(replaced)}", WARNING)
        else:
            self.set_status(message, colour)

    def update_action(self) -> None:
        ready = self.result is not None and not self.app.busy
        text = self.save_text(self.result) if ready else ""
        set_primary(self.main_button, bool(text), text or SAVE)

    # From the preview to a saved file.

    def output_folder(self) -> str:
        path = self.document.path if self.document else self.app.input_path.get()
        return os.path.dirname(path)

    def save(self) -> None:
        document, result = self.document, self.result
        if self.app.busy or result is None or not self.save_text(result):
            return
        path = self.output_target()
        if path is None:
            return
        self.app.run(
            lambda: self.write(path, document, result),
            "正在保存…",
            lambda _: self.show_saved(path, document, result),
        )

    def output_target(self) -> str | None:
        """Where to save, or None if that can't be used or is to be kept."""
        try:
            path = self.check_target()
        except FormError as error:
            self.set_status(error.args[0], WARNING)
            return None
        return path if self.confirm_target(path) else None

    def check_target(self) -> str:
        """The output path typed. Raises FormError if it can't be used."""
        return check_output(self.document.path, self.output_path.get())

    def confirm_target(self, path: str) -> bool:
        """Ask before writing over what is there."""
        return not os.path.exists(path) or self.app.confirm_overwrite(path)

    def show_saved(self, path: str, document: Document, result) -> None:
        self.show_message(
            f"已保存：{path}（{self.saved_note(result)}）", SUCCESS, document.replaced
        )
        self.offer_continue(path, self.saved_encoding())


class TitlesPanel(PreviewPanel):
    """A tool for chapter titles, which can count numbered lines among them."""

    working = "正在查找章节标题…"

    def build_form(self, form) -> None:
        self.output_row(form, 0)
        self.numbered = tk.BooleanVar(value=False)
        self.numbered_box = checkbox_row(
            form, self.fonts, "编号行也算标题，如“2024 大事记”", self.numbered, 1, self.refresh
        )

    def busy_widgets(self) -> list:
        return [*super().busy_widgets(), self.numbered_box]

    def options(self) -> tuple:
        return (self.numbered.get(),)
