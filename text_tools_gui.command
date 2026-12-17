#!/bin/sh
# Double-click this file on a Mac to open the text tools window.
cd "$(dirname "$0")" || exit 1
exec uv run --quiet src/text_tools_gui.py
