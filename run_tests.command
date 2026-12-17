#!/bin/bash
# Double-click this file on a Mac to run all the text tools' tests.
# Arguments are passed on to run_tests.py instead, for example test files.
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
if ! command -v uv >/dev/null; then
    echo "Cannot find uv. Install it from https://docs.astral.sh/uv/"
    status=1
else
    [ "$#" -eq 0 ] && set -- --all
    uv run --quiet --no-project --python 3.13 --with-requirements tests/requirements-test.txt \
        python tests/run_tests.py "$@"
    status=$?
fi
echo
if [ "$status" -eq 0 ]; then echo "Tests passed."; else echo "Tests FAILED (exit $status)."; fi
read -r -p "Press Return to close."
exit "$status"
