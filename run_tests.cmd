@echo off
rem Double-click this file on Windows to run all the text tools' tests.
rem Arguments are passed on to run_tests.py instead, for example test files.
setlocal
cd /d "%~dp0"
set "PATH=%PATH%;%USERPROFILE%\.local\bin"
set "PYTHONIOENCODING=utf-8"
where uv >nul 2>nul
if errorlevel 1 (
    echo Cannot find uv. Install it from https://docs.astral.sh/uv/
    set "STATUS=1"
    goto :done
)
set "ARGS=%*"
if not defined ARGS set "ARGS=--all"
uv run --quiet --no-project --python 3.13 --with-requirements tests\requirements-test.txt python tests\run_tests.py %ARGS%
set "STATUS=%errorlevel%"
:done
echo.
if "%STATUS%"=="0" (echo Tests passed.) else (echo Tests FAILED ^(exit %STATUS%^).)
pause
exit /b %STATUS%
