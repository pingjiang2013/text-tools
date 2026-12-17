# -*- coding: utf-8 -*-
"""Look and window behaviour of the 文本工具 window."""

from __future__ import annotations

import os
import sys
import tkinter as tk

import customtkinter as ctk

# Long enough for CustomTkinter to finish redrawing the Windows title bar.
PRESENT_WINDOW_DELAY_MS = 250
RAISE_ABOVE_OTHERS_MS = 200

# (light, dark) pairs, the same palette as the 文件名工具 and 视频下载 apps.
BACKGROUND = ("#F4F5F8", "#131418")
CARD = ("#FFFFFF", "#1D1F24")
FIELD = ("#F4F5F8", "#131418")
BORDER = ("#DFE1E7", "#32353D")
HOVER = ("#E8EAF0", "#2A2D34")
TEXT = ("#1B1D22", "#ECEDF1")
MUTED = ("#646975", "#A0A4AF")
ACCENT = ("#2563EB", "#2F6FED")
ACCENT_HOVER = ("#1D4FC4", "#4A84F2")
DANGER = ("#C93434", "#E5534B")
SUCCESS = ("#15803D", "#3FB968")
WARNING = ("#B45309", "#E3A23B")

if sys.platform == "win32":
    UI_FONT = "Microsoft YaHei UI"
elif sys.platform == "darwin":
    UI_FONT = "PingFang SC"
else:
    UI_FONT = "Noto Sans CJK SC"

# For the dialogs that open or save text files.
TEXT_FILE_TYPES = [("文本文件", "*.txt"), ("所有文件", "*")]


class FormError(ValueError):
    """The inputs can't be used. The argument is the message to show."""


class Fonts:
    """The windows' fonts. Fonts need a Tk root, so make this after it."""

    def __init__(self) -> None:
        self.title = ctk.CTkFont(family=UI_FONT, size=22, weight="bold")
        self.body = ctk.CTkFont(family=UI_FONT, size=13)
        self.strong = ctk.CTkFont(family=UI_FONT, size=13, weight="bold")
        self.action = ctk.CTkFont(family=UI_FONT, size=15, weight="bold")


# Widgets in the shared look.


def card(parent) -> ctk.CTkFrame:
    return ctk.CTkFrame(
        parent, fg_color=CARD, border_color=BORDER, border_width=1, corner_radius=10
    )


def entry(parent, fonts: Fonts, variable, **options) -> ctk.CTkEntry:
    return ctk.CTkEntry(
        parent,
        textvariable=variable,
        font=fonts.body,
        height=34,
        fg_color=FIELD,
        border_color=BORDER,
        border_width=1,
        text_color=TEXT,
        **options,
    )


def outline_button(parent, fonts: Fonts, text, command, width=84, height=34, **options):
    return ctk.CTkButton(
        parent,
        text=text,
        width=width,
        height=height,
        font=fonts.body,
        fg_color="transparent",
        hover_color=HOVER,
        text_color=TEXT,
        border_color=BORDER,
        border_width=1,
        command=command,
        **options,
    )


def wrap_width(widget, card_width: int) -> int:
    """The wraplength that keeps a label inside a card this many pixels wide.

    CustomTkinter scales wraplength up for a high-DPI display, so undo that here.
    """
    return max(200, int(card_width / ctk.ScalingTracker.get_widget_scaling(widget)) - 40)


def form_label(parent, fonts: Fonts, text: str, row: int) -> None:
    ctk.CTkLabel(parent, text=text, font=fonts.body, text_color=TEXT).grid(
        row=row, column=0, sticky="w", padx=14, pady=(14 if row == 0 else 6, 6)
    )


def set_windows_app_id(app_id: str) -> None:
    """Group under this app so the Windows taskbar shows its icon, not Python's."""
    if os.name == "nt":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)


def set_window_icon(root, icon_ico, icon_png) -> None:
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        return  # The .app has a sharper icon of its own, which this would replace.
    # A missing icon must not stop the app from opening.
    try:
        if os.name == "nt":
            # Calling this also stops CustomTkinter applying its own icon.
            root.iconbitmap(str(icon_ico))
        else:
            # Tk drops the image unless a reference to it is kept.
            root.icon_image = tk.PhotoImage(file=str(icon_png))
            root.iconphoto(True, root.icon_image)
    except tk.TclError:
        pass


def present_window(root) -> None:
    """Show the window in front of whatever opened it.

    The launcher chain (shortcut, cmd, uvw, uv, python) can lose the right
    to take the foreground, leaving only a flashing taskbar button.
    """
    try:
        if root.state() == "iconic":
            root.deiconify()
        root.lift()
        root.attributes("-topmost", True)
        root.after(RAISE_ABOVE_OTHERS_MS, lambda: root.attributes("-topmost", False))
        root.focus_force()
        take_windows_foreground(root.winfo_id())
    except tk.TclError:
        pass  # Closed already; nothing to show.


def take_windows_foreground(window_id: int) -> None:
    """Take the foreground, which lift and focus_force can't do alone on Windows."""
    if os.name != "nt":
        return
    import ctypes
    from ctypes import wintypes

    user32 = ctypes.WinDLL("user32")  # Private: argtypes here affect nobody else.
    kernel32 = ctypes.WinDLL("kernel32")
    user32.GetParent.argtypes = [wintypes.HWND]
    user32.GetParent.restype = wintypes.HWND
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, wintypes.LPVOID]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
    user32.SetForegroundWindow.argtypes = [wintypes.HWND]

    # Tk's window id is a child of the native top-level window.
    window = user32.GetParent(window_id)
    foreground = user32.GetForegroundWindow()
    if not window or window == foreground:
        return
    current_thread = kernel32.GetCurrentThreadId()
    foreground_thread = (
        user32.GetWindowThreadProcessId(foreground, None) if foreground else 0
    )
    attached = bool(foreground_thread) and bool(
        user32.AttachThreadInput(current_thread, foreground_thread, True)
    )
    try:
        user32.SetForegroundWindow(window)
    finally:
        if attached:
            user32.AttachThreadInput(current_thread, foreground_thread, False)
