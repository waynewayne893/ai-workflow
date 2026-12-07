#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
EVIDENCE_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(cd -- "$EVIDENCE_DIR/../../../.." && pwd)"
BASE_COMMIT="5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842"
PATCH_FILE="$EVIDENCE_DIR/FIX04.patch"
COUNTER_SCRIPT="$EVIDENCE_DIR/scripts/count_and_verify.py"

if [[ -n "${REPRO_SCRATCH:-}" ]]; then
  WORK_ROOT="$REPRO_SCRATCH"
  rm -rf "$WORK_ROOT"
  mkdir -p "$WORK_ROOT"
else
  WORK_ROOT="$(mktemp -d "${TMPDIR:-/tmp}/wf5-fix04-repro.XXXXXX")"
  trap 'rm -rf "$WORK_ROOT"' EXIT
fi

PATCH_SHA256="$(sha256sum "$PATCH_FILE" | awk '{print $1}')"
PY_VER="$(python3 -V 2>&1)"
SQLITE_VER="$(python3 -B -c 'import sqlite3; print(sqlite3.sqlite_version)')"
GIT_VER="$(git --version)"

for n in 1 2; do
  ROUND_DIR="$WORK_ROOT/round-$n"
  REPO_COPY="$ROUND_DIR/repo"
  mkdir -p "$REPO_COPY"
  git -C "$REPO_ROOT" archive "$BASE_COMMIT" | tar -xf - -C "$REPO_COPY"
  git -C "$REPO_COPY" apply --whitespace=error "$PATCH_FILE"

  PROTO_DIR="$REPO_COPY/prototypes/g0-003-atomic-state-mock"
  (
    cd "$PROTO_DIR"
    sha256sum -c SHA256SUMS >/dev/null
  )

  # Verify protected files match BASE_COMMIT byte-for-byte inside the isolated copy.
  python3 -B - "$REPO_ROOT" "$REPO_COPY" "$BASE_COMMIT" <<'PY'
import hashlib, subprocess, sys
from pathlib import Path

repo_root = Path(sys.argv[1])
repo_copy = Path(sys.argv[2])
base = sys.argv[3]
for rel in (
    "prototypes/g0-003-atomic-state-mock/atomic_state.py",
    "prototypes/g0-003-atomic-state-mock/test_atomic_state.py",
    "prototypes/g0-003-atomic-state-mock/test_fix02.py",
    "docs/v5/shared-contract.md",
):
    expected = hashlib.sha256(subprocess.check_output(["git", "show", f"{base}:{rel}"], cwd=repo_root)).hexdigest()
    actual = hashlib.sha256((repo_copy / rel).read_bytes()).hexdigest()
    assert expected == actual, f"Protected mismatch in isolated round: {rel}"
PY

  STDOUT_FILE="$SCRIPT_DIR/repro-$n.stdout"
  STDERR_FILE="$SCRIPT_DIR/repro-$n.stderr"
  EXIT_FILE="$SCRIPT_DIR/repro-$n.exit"
  META_FILE="$SCRIPT_DIR/repro-$n.meta.json"
  COUNTS_FILE="$SCRIPT_DIR/instance-counts-round-$n.json"

  set +e
  (
    cd "$PROTO_DIR"
    python3 -B -m unittest discover -v >"$STDOUT_FILE" 2>"$STDERR_FILE"
  )
  RC=$?
  set -e
  echo "$RC" >"$EXIT_FILE"
  if [[ "$RC" -ne 0 ]]; then
    echo "Round $n unittest failed with exit $RC" >&2
    exit "$RC"
  fi

  (
    cd "$PROTO_DIR"
    python3 -B "$COUNTER_SCRIPT" count "$COUNTS_FILE" >/dev/null 2>&1
  )

  python3 -B - "$META_FILE" "$n" "$BASE_COMMIT" "$PATCH_SHA256" "$PROTO_DIR" "$PY_VER" "$SQLITE_VER" "$GIT_VER" "$RC" <<'PY'
import json, sys
from pathlib import Path

meta = {
    "round": int(sys.argv[2]),
    "base_commit": sys.argv[3],
    "patch_sha256": sys.argv[4],
    "isolated_prototype_dir": sys.argv[5],
    "command": "python3 -B -m unittest discover -v",
    "python_version": sys.argv[6],
    "sqlite_version": sys.argv[7],
    "git_version": sys.argv[8],
    "exit_code": int(sys.argv[9]),
    "self_test": "EXECUTOR_SELF_TEST",
}
Path(sys.argv[1]).write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n", encoding="utf-8")
PY
done

python3 -B "$COUNTER_SCRIPT" summarize "$REPO_ROOT" "$EVIDENCE_DIR"
