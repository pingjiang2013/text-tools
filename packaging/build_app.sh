#!/bin/bash
# Builds dist/TextTools.dmg: 文本工具.app, the text tools window with Python and
# every dependency inside, to drag to Applications. Run on a Mac:
#
#     packaging/build_app.sh
#
# Needs only uv (https://docs.astral.sh/uv/); it fetches Python and PyInstaller
# itself. The app runs on the kind of processor it was built on. It is signed
# ad hoc, not notarized, so macOS blocks the first opening of a downloaded copy.
set -euo pipefail

[ "$(uname)" = Darwin ] || { echo "A Mac app can only be built on a Mac." >&2; exit 1; }
command -v uv >/dev/null || { echo "Cannot find uv. Install it from https://docs.astral.sh/uv/" >&2; exit 1; }

name=TextTools
title=文本工具
root=$(cd "$(dirname "$0")/.." && pwd)
source=$root/src
main=$source/text_tools_gui.py
dist=$root/dist
build=$root/build
version=$(sed -n 's/^VERSION = "\(.*\)"$/\1/p' "$main")
[ -n "$version" ] || { echo "Cannot find VERSION in $main" >&2; exit 1; }

# The app includes a record of where Python was installed, so keep the home folder,
# and with it the user's name, out of that path.
export UV_PYTHON_INSTALL_DIR=/private/tmp/text-tools-python

# The app's own dependencies come from the list at the top of text_tools_gui.py.
uv run --quiet --no-project --managed-python --python 3.13 --with-requirements "$main" --with 'pyinstaller>=6.15,<7' \
    pyinstaller --noconfirm --clean --log-level WARN --windowed --onedir --name "$name" \
    --icon "$root/packaging/text_tools.icns" --osx-bundle-identifier io.github.pingjiang2013.text-tools \
    --distpath "$dist" --workpath "$build" --specpath "$build" \
    --collect-data customtkinter \
    --add-data "$source/text_tools.ico:." \
    --add-data "$source/text_tools.png:." \
    "$main"

stage=$build/dmg
app=$stage/$title.app
rm -rf "$stage"
mkdir -p "$stage"
mv "$dist/$name.app" "$app"
rm -rf "${dist:?}/$name"

# The newest macOS that any part of the app needs is the oldest it can run on.
minimum=$(find "$app" -type f \( -perm +111 -o -name '*.so' -o -name '*.dylib' \) -exec otool -l {} + 2>/dev/null |
    awk '$1 == "minos" { print $2 } $2 == "LC_VERSION_MIN_MACOSX" { old = 1 } old && $1 == "version" { print $2; old = 0 }' |
    sort -V | tail -1)
[ -n "$minimum" ] || { echo "Cannot tell which macOS the app needs" >&2; exit 1; }

plist=$app/Contents/Info.plist
set_key() { plutil -replace "$1" -string "$2" "$plist"; }
set_key CFBundleName "$title"
set_key CFBundleDisplayName "$title"
set_key CFBundleShortVersionString "$version"
set_key CFBundleVersion "$version"
set_key CFBundleDevelopmentRegion zh_CN
set_key LSMinimumSystemVersion "$minimum"

# Changing Info.plist broke PyInstaller's signature, and macOS calls an app with a
# broken one damaged.
xattr -cr "$app"
codesign --force --deep --sign - "$app"
codesign --verify --deep --strict "$app"

ln -s /Applications "$stage/Applications"
hdiutil create -quiet -ov -volname "$title" -srcfolder "$stage" -fs HFS+ -format UDZO "$dist/$name.dmg"
hdiutil verify -quiet "$dist/$name.dmg"

echo "Built: $dist/$name.dmg ($(du -h "$dist/$name.dmg" | cut -f1 | tr -d ' ')), version $version, macOS $minimum or later, $(uname -m)"
