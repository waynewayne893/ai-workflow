#!/usr/bin/env bash
set -euo pipefail
if [ "$#" != 3 ]; then
    echo 'Usage: bash reproduce.sh GIT_REPO FIX02_PATCH FRESH_RUN_DIRECTORY' >&2
    exit 2
fi
repo="$(cd "$1" && pwd)"
patch="$(realpath "$2")"
mkdir -p "$3"
run="$(cd "$3" && pwd)"
test -z "$(ls -A "$run")"
mkdir "$run/source" "$run/state"
git -C "$repo" archive 523cd95a70ef00165f8b64bdb55cb17209cfdf95 prototypes/g0-003-atomic-state-mock | tar -x -C "$run/source"
cd "$run/source"
git apply --check "$patch"
git apply "$patch"
cd prototypes/g0-003-atomic-state-mock
sha256sum -c SHA256SUMS
TMPDIR="$run/state" python3 -B -m unittest discover -v
