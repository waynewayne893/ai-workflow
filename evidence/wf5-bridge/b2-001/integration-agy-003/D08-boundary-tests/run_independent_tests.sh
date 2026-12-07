#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EV_DIR="$(dirname "$SCRIPT_DIR")"
REPO_ROOT="${1:-$(cd "$EV_DIR/../../../.." && pwd)}"

PARENT="a5f7b3d25480e2979d16d7b9171f6ec89f57faf7"
CANDIDATE="b8dbdf258557c71550dcb134600471b98c91dd7a"
PATCH="$REPO_ROOT/evidence/wf5-bridge/b2-001/integration-fix02/D12-source.patch"
EXP_REL="experiments/wf5-bridge-b2"

tmp="$(mktemp -d -t wf5-int-agy003-d08.XXXXXXXX)"
trap 'rm -rf "$tmp"' EXIT
mkdir -p "$tmp/repo" "$tmp/state" "$tmp/cand"

git -C "$REPO_ROOT" archive "$PARENT" | tar -x -C "$tmp/repo"
git -C "$REPO_ROOT" archive "$CANDIDATE" "$EXP_REL" | tar -x -C "$tmp/cand"
git -C "$tmp/repo" apply --check "$PATCH"
git -C "$tmp/repo" apply "$PATCH"
diff -ruN "$tmp/cand/$EXP_REL" "$tmp/repo/$EXP_REL"

b2_root="$tmp/repo/$EXP_REL"
before="$(find "$b2_root" -type f | LC_ALL=C sort | xargs sha256sum)"

# Run 1: Independent FIX02 Boundary & Adversarial Review Suite (T01-T08)
started_ind="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
set +e
TMPDIR="$tmp/state" CANDIDATE_B2_ROOT="$b2_root" \
  BOUNDARY_EVIDENCE_OUT="$SCRIPT_DIR/independent-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$SCRIPT_DIR/independent-fix02-review.test.ts" \
  > "$SCRIPT_DIR/independent.tap" 2> "$SCRIPT_DIR/independent.stderr"
rc_ind=$?
set -e
finished_ind="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"

# Run 2: Historical AGY-001 12-Scenario Safety Verification on FIX02
started_agy1="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
set +e
TMPDIR="$tmp/state" CANDIDATE_B2_ROOT="$b2_root" \
  AGY001_EVIDENCE_OUT="$SCRIPT_DIR/agy001-safety-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$SCRIPT_DIR/agy001-safety-on-fix02.test.ts" \
  > "$SCRIPT_DIR/agy001-safety.tap" 2> "$SCRIPT_DIR/agy001-safety.stderr"
rc_agy1=$?
set -e
finished_agy1="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"

# Run 3: Historical AGY-002 10-Scenario Safety Verification on FIX02
started_agy2="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
set +e
TMPDIR="$tmp/state" CANDIDATE_B2_ROOT="$b2_root" \
  AGY002_EVIDENCE_OUT="$SCRIPT_DIR/agy002-safety-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$SCRIPT_DIR/agy002-safety-on-fix02.test.ts" \
  > "$SCRIPT_DIR/agy002-safety.tap" 2> "$SCRIPT_DIR/agy002-safety.stderr"
rc_agy2=$?
set -e
finished_agy2="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"

after="$(find "$b2_root" -type f | LC_ALL=C sort | xargs sha256sum)"
test "$before" = "$after"

node -e "
const fs = require('node:fs');
fs.writeFileSync('$SCRIPT_DIR/independent.meta.json', JSON.stringify({
  parent_commit: '$PARENT',
  candidate_commit: '$CANDIDATE',
  rebuilt_byte_identical: true,
  candidate_files_unchanged: true,
  candidate_file_count: $(printf '%s\n' "$before" | wc -l),
  node_version: process.version,
  runs: {
    independent_fix02_review: { started_utc: '$started_ind', finished_utc: '$finished_ind', exit_code: $rc_ind },
    agy001_safety_on_fix02: { started_utc: '$started_agy1', finished_utc: '$finished_agy1', exit_code: $rc_agy1 },
    agy002_safety_on_fix02: { started_utc: '$started_agy2', finished_utc: '$finished_agy2', exit_code: $rc_agy2 }
  }
}, null, 2) + '\n');
"

test "$rc_ind:$rc_agy1:$rc_agy2" = "0:0:0"
echo "INDEPENDENT_BOUNDARY_SUITE_OK"
