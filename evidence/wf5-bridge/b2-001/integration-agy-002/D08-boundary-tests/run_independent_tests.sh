#!/usr/bin/env bash
set -euo pipefail
script_dir=$(dirname "$(realpath "$0")")
ev_dir=$(dirname "$script_dir")
repo_ro=$(realpath "${1:-$(realpath "$ev_dir/../../../..")/../repo-ro}")
cand_sha="e9bd2a408e50850526bd40f9fda924367ecb44b4"

tmp=$(mktemp -d -t wf5-int-agy002-d08.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/repo" "$tmp/state"
git -C "$repo_ro" archive "$cand_sha" | tar -x -C "$tmp/repo"
b2_root="$tmp/repo/experiments/wf5-bridge-b2"

before=$(find "$b2_root" -type f | LC_ALL=C sort | xargs sha256sum)
started=$(date -u +'%Y-%m-%dT%H:%M:%SZ')

set +e
TMPDIR="$tmp/state" CANDIDATE_B2_ROOT="$b2_root" \
  BOUNDARY_EVIDENCE_OUT="$script_dir/independent-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$script_dir/independent-fix01-review.test.ts" \
  > "$script_dir/independent.tap" 2> "$script_dir/independent.stderr"
rc=$?
set -e

finished=$(date -u +'%Y-%m-%dT%H:%M:%SZ')
after=$(find "$b2_root" -type f | LC_ALL=C sort | xargs sha256sum)
test "$before" = "$after"

node -e "
const fs = require('node:fs');
fs.writeFileSync('$script_dir/independent.meta.json', JSON.stringify({
  candidate_commit: '$cand_sha',
  started_utc: '$started',
  finished_utc: '$finished',
  exit_code: $rc,
  node_version: process.version,
  candidate_files_unchanged: true,
  candidate_file_count: $(printf '%s\n' "$before" | wc -l)
}, null, 2) + '\n');
"
test "$rc" -eq 0
