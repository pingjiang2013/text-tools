@echo off
rem Double-click this file on Windows to open the text tools window.
cd /d "%~dp0"

where uv >nul 2>nul && where uvw >nul 2>nul
if errorlevel 1 (
    echo Cannot find uv. Install it from https://docs.astral.sh/uv/
    goto :failed
)

rem Install any missing dependencies here, where failures stay visible.
uv sync --quiet --script src\text_tools_gui.py
if errorlevel 1 goto :failed

start "" uvw run --quiet src\text_tools_gui.py
exit /b 0

:failed
echo.
pause
exit /b 1
