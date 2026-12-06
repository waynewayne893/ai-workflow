#!/usr/bin/env bash
set -euo pipefail
if [ "$#" != 3 ]; then
    echo 'Usage: bash reproduce.sh GIT_REPO FIX03_PATCH FRESH_RUN_DIRECTORY' >&2
    exit 2
fi
repo="$(realpath "$1")"
patch="$(realpath "$2")"
mkdir -p "$3"
run="$(realpath "$3")"
test -z "$(ls -A "$run")"
mkdir "$run/source" "$run/state"
git -C "$repo" archive a51aa63165a86c26e1b4c079e9cc9647b130c199 prototypes/g0-003-atomic-state-mock | tar -x -C "$run/source"
git -C "$run/source" apply --check "$patch"
git -C "$run/source" apply "$patch"
proto="$run/source/prototypes/g0-003-atomic-state-mock"
env -C "$proto" sha256sum -c SHA256SUMS
TMPDIR="$run/state" PYTHONPATH="$proto" env -C "$proto" python3 -B -m unittest discover -v
