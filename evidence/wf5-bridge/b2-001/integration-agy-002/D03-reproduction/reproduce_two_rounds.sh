#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo 'Usage: bash reproduce_two_rounds.sh REPOSITORY_AT_E9BD2A40 OUTPUT_DIR' >&2
  exit 2
fi
repo=$(realpath "$1")
out=$(realpath -m "$2")

parent=9d0535e02da38b436109c93222adc375872ecf20
old_cand=7dee54ff4b84439b08dc3c89699f862cef24a15c
new_cand=e9bd2a408e50850526bd40f9fda924367ecb44b4
proof="$repo/evidence/wf5-bridge/b2-001/integration-fix01"
schema="evidence/wf5-bridge/b2-001/integration-001/D04-validate-schemas.py"
boundary_test="$repo/evidence/wf5-bridge/b2-001/integration-agy-001/D07-boundary-tests/boundary-integration.test.ts"
exp_rel="experiments/wf5-bridge-b2"
py_schema="/opt/pipx/venvs/check-jsonschema/bin/python"

mkdir -p "$out/historical-agy001-baseline" "$out/historical-agy001-on-fix01"

# 1. Historical AGY-001 12-probe baseline on old candidate 7dee54ff...
old_tmp=$(mktemp -d -t wf5-int-agy002-old.XXXXXXXX)
trap 'rm -rf "$old_tmp"' EXIT
mkdir "$old_tmp/repo" "$old_tmp/state"
git -C "$repo" archive "$old_cand" | tar -x -C "$old_tmp/repo"
set +e
TMPDIR="$old_tmp/state" CANDIDATE_B2_ROOT="$old_tmp/repo/$exp_rel" \
  BOUNDARY_EVIDENCE_OUT="$out/historical-agy001-baseline/boundary-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$boundary_test" \
  > "$out/historical-agy001-baseline/boundary.tap" \
  2> "$out/historical-agy001-baseline/boundary.stderr"
old_rc=$?
set -e
printf '%s\n' "$old_rc" > "$out/historical-agy001-baseline/boundary.exit"
test "$old_rc" -eq 0

# 2. Diagnostic comparison: unmodified AGY-001 12 probes against isolated FIX01 e9bd2a40...
new_diag=$(mktemp -d -t wf5-int-agy002-diag.XXXXXXXX)
mkdir "$new_diag/repo" "$new_diag/state"
git -C "$repo" archive "$new_cand" | tar -x -C "$new_diag/repo"
set +e
TMPDIR="$new_diag/state" CANDIDATE_B2_ROOT="$new_diag/repo/$exp_rel" \
  BOUNDARY_EVIDENCE_OUT="$out/historical-agy001-on-fix01/boundary-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$boundary_test" \
  > "$out/historical-agy001-on-fix01/boundary.tap" \
  2> "$out/historical-agy001-on-fix01/boundary.stderr"
diag_rc=$?
set -e
printf '%s\n' "$diag_rc" > "$out/historical-agy001-on-fix01/boundary.exit"
rm -rf "$new_diag"

# 3. Two-round isolated rebuild from 9d0535e0 + D12-source.patch + verification
fix01_sha=$(sha256sum "$proof/D06-normalized-fixtures.json" | cut -d ' ' -f 1)
patch_sha=$(sha256sum "$proof/D12-source.patch" | cut -d ' ' -f 1)

for i in 1 2; do
  logs="$out/round-$i"
  mkdir -p "$logs"
  rtmp=$(mktemp -d -t "wf5-int-agy002-r$i.XXXXXXXX")
  mkdir -p "$rtmp/repo" "$rtmp/state" "$rtmp/cand"
  git -C "$repo" archive "$parent" | tar -x -C "$rtmp/repo"
  git -C "$repo" archive "$new_cand" "$exp_rel" | tar -x -C "$rtmp/cand"
  git -C "$rtmp/repo" apply --check "$proof/D12-source.patch"
  git -C "$rtmp/repo" apply "$proof/D12-source.patch"
  diff -ruN "$rtmp/cand/$exp_rel" "$rtmp/repo/$exp_rel"
  diff_rc=$?

  started=$(date -u +'%Y-%m-%dT%H:%M:%SZ')
  {
    printf 'parent=%s\ncandidate=%s\ndiff_vs_candidate=%s\nworktree=%s\nTMPDIR=%s\n' \
      "$parent" "$new_cand" "$diff_rc" "$rtmp/repo" "$rtmp/state"
    node --version
    "$py_schema" --version
    "$py_schema" -c 'import importlib.metadata as m; print("jsonschema " + m.version("jsonschema"))'
    git --version
    printf 'started_utc=%s\nsource_patch_sha256=%s\n' "$started" "$patch_sha"
    if command -v tsc >/dev/null 2>&1; then tsc --version; else printf 'tsc UNVERIFIED (not available)\n'; fi
  } > "$logs/environment.txt"

  printf '%s\n' \
    "git archive $parent | tar -x -C isolated/repo" \
    "git apply --check D12-source.patch && git apply D12-source.patch" \
    "diff -ruN candidate/$exp_rel isolated/repo/$exp_rel" \
    "node $exp_rel/test/dsh/generate.ts" \
    "$py_schema -B $schema isolated/repo generated.json" \
    "TMPDIR=isolated/state node --test --test-concurrency=1 --test-reporter=tap $exp_rel/test/{b2,fix01,dsh.integration,dsh.integration-fix01}.test.ts" \
    > "$logs/commands.txt"

  set +e
  TMPDIR="$rtmp/state" node "$rtmp/repo/$exp_rel/test/dsh/generate.ts" \
    > "$rtmp/generated.json" 2> "$logs/generation.stderr"
  gen_rc=$?
  "$py_schema" -B "$rtmp/repo/$schema" "$rtmp/repo" "$rtmp/generated.json" \
    > "$logs/schema.stdout.json" 2> "$logs/schema.stderr"
  sch_rc=$?
  TMPDIR="$rtmp/state" node --test --test-concurrency=1 --test-reporter=tap \
    "$rtmp/repo/$exp_rel/test/b2.test.ts" \
    "$rtmp/repo/$exp_rel/test/fix01.test.ts" \
    "$rtmp/repo/$exp_rel/test/dsh.integration.test.ts" \
    "$rtmp/repo/$exp_rel/test/dsh.integration-fix01.test.ts" \
    > "$logs/suite.tap" 2> "$logs/suite.stderr"
  suite_rc=$?
  set -e

  gen_sha=$(sha256sum "$rtmp/generated.json" | cut -d ' ' -f 1)
  printf '%s\n' "$gen_sha" > "$logs/generated.sha256"
  cmp "$rtmp/generated.json" "$proof/D06-normalized-fixtures.json"
  finished=$(date -u +'%Y-%m-%dT%H:%M:%SZ')

  printf '{"generation":%d,"schema":%d,"suite":%d}\n' "$gen_rc" "$sch_rc" "$suite_rc" > "$logs/exits.json"
  "$py_schema" -c "import json; print(json.dumps({'round':$i,'started_utc':'$started','finished_utc':'$finished','diff_vs_candidate':$diff_rc,'generated_sha256':'$gen_sha','expected_fixtures_sha256':'$fix01_sha','generation_exit':$gen_rc,'schema_exit':$sch_rc,'suite_exit':$suite_rc}, indent=2))" \
    > "$logs/meta.json"

  rm -rf "$rtmp"
  test "$gen_rc:$sch_rc:$suite_rc" = "0:0:0"
  test "$gen_sha" = "$fix01_sha"
done
