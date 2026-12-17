<#
.SYNOPSIS
Builds dist\TextTools.exe: the text tools window in one file, with Python and every
dependency inside. Run on Windows with PowerShell 7:

    pwsh -File packaging/build_exe.ps1            # one .exe
    pwsh -File packaging/build_exe.ps1 -OneDir    # a folder, dist\TextTools\, that starts faster

Needs only uv (https://docs.astral.sh/uv/); it fetches Python and PyInstaller itself.
PyInstaller can't cross-compile, so this doesn't work on a Mac.
#>
param([switch]$OneDir)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true

if (-not $IsWindows) { throw 'A Windows .exe can only be built on Windows.' }
$env:PATH += ";$env:USERPROFILE\.local\bin"
if (-not (Get-Command uv -ErrorAction Ignore)) {
    throw 'Cannot find uv. Install it from https://docs.astral.sh/uv/'
}

$Name = 'TextTools'
$Root = Split-Path $PSScriptRoot
$Source = Join-Path $Root 'src'
$Main = Join-Path $Source 'text_tools_gui.py'
$Dist = Join-Path $Root 'dist'
$Build = Join-Path $Root 'build'
$Icon = Join-Path $Source 'text_tools.ico'
$Mode = $OneDir ? '--onedir' : '--onefile'
$Exe = $OneDir ? (Join-Path $Dist $Name "$Name.exe") : (Join-Path $Dist "$Name.exe")

# The app's own dependencies come from the list at the top of text_tools_gui.py.
uv run --quiet --no-project --python 3.13 --with-requirements $Main --with 'pyinstaller>=6.15,<7' `
    pyinstaller --noconfirm --clean --log-level WARN --windowed $Mode --name $Name --icon $Icon `
    --distpath $Dist --workpath $Build --specpath $Build `
    --collect-data customtkinter `
    --add-data "${Icon};." `
    --add-data "$(Join-Path $Source 'text_tools.png');." `
    $Main

Write-Host ('Built: {0} ({1:N1} MB)' -f $Exe, ((Get-Item $Exe).Length / 1MB))
