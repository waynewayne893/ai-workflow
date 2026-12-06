#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 3 ]; then
  echo 'Usage: bash reproduce.sh BASELINE_GIT_REPO FIX01_PATCH EMPTY_RUN_DIRECTORY' >&2
  exit 2
fi
base="$(cd "$1" && pwd)"
patch="$(realpath "$2")"
run="$(mkdir -p "$3" && cd "$3" && pwd)"
test -z "$(ls -A "$run")"
mkdir "$run/repo" "$run/state"
git -C "$base" archive c5ba2401d38fa6d07d80ed595b6de22bb701c595 experiments/wf5-bridge-b2 | tar -x -C "$run/repo"
cd "$run/repo"
git apply --check "$patch"
git apply "$patch"
cd experiments/wf5-bridge-b2
node --version
sha256sum "$patch"
TMPDIR="$run/state" node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts
