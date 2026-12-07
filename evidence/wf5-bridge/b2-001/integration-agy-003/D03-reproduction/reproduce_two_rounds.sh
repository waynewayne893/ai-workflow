#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
EV_DIR="$(dirname "$SCRIPT_DIR")"
REPO_ROOT="$(cd "$EV_DIR/../../../.." && pwd)"
OUT_DIR="${1:-$SCRIPT_DIR}"

SCRATCH_BASE="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/623f9c5d-5c7a-49f5-876a-89fdd0cc6052/scratch/wf5-br-b2-int-agy-003"
mkdir -p "$SCRATCH_BASE"

PARENT="a5f7b3d25480e2979d16d7b9171f6ec89f57faf7"
CANDIDATE="b8dbdf258557c71550dcb134600471b98c91dd7a"
ORIG_INT="7dee54ff4b84439b08dc3c89699f862cef24a15c"
FIX01="e9bd2a408e50850526bd40f9fda924367ecb44b4"

PROOF="$REPO_ROOT/evidence/wf5-bridge/b2-001/integration-fix02"
SCHEMA_CHECK="evidence/wf5-bridge/b2-001/integration-001/D04-validate-schemas.py"
AGY1_TEST="$REPO_ROOT/evidence/wf5-bridge/b2-001/integration-agy-001/D07-boundary-tests/boundary-integration.test.ts"
AGY2_TEST="$REPO_ROOT/evidence/wf5-bridge/b2-001/integration-agy-002/D08-boundary-tests/independent-fix01-review.test.ts"
EXP_REL="experiments/wf5-bridge-b2"
PY_SCHEMA="/opt/pipx/venvs/check-jsonschema/bin/python"

FIX01_D06_SHA="2be46f3fd9c2c7f7d228b8b857312b7c3640a81ef04d2373e77e7a856709b9c8"
PATCH_SHA="$(sha256sum "$PROOF/D12-source.patch" | cut -d ' ' -f 1)"

mkdir -p \
  "$OUT_DIR/historical-agy001-on-original" \
  "$OUT_DIR/historical-agy002-on-fix01" \
  "$OUT_DIR/historical-agy002-raw-on-fix02" \
  "$OUT_DIR/baseline-102-on-parent"

# 1. Historical AGY-001 12 probes on Original Integration (7dee54ff...)
w_agy1="$SCRATCH_BASE/hist-agy001-orig"
rm -rf "$w_agy1"
mkdir -p "$w_agy1/repo" "$w_agy1/state"
git -C "$REPO_ROOT" archive "$ORIG_INT" | tar -x -C "$w_agy1/repo"
set +e
TMPDIR="$w_agy1/state" CANDIDATE_B2_ROOT="$w_agy1/repo/$EXP_REL" \
  BOUNDARY_EVIDENCE_OUT="$OUT_DIR/historical-agy001-on-original/boundary-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$AGY1_TEST" \
  > "$OUT_DIR/historical-agy001-on-original/boundary.tap" \
  2> "$OUT_DIR/historical-agy001-on-original/boundary.stderr"
agy1_rc=$?
set -e
printf '%s\n' "$agy1_rc" > "$OUT_DIR/historical-agy001-on-original/boundary.exit"
rm -rf "$w_agy1"
test "$agy1_rc" -eq 0

# 2. Historical AGY-002 10 probes on Integration FIX01 (e9bd2a40...)
w_agy2="$SCRATCH_BASE/hist-agy002-fix01"
rm -rf "$w_agy2"
mkdir -p "$w_agy2/repo" "$w_agy2/state"
git -C "$REPO_ROOT" archive "$FIX01" | tar -x -C "$w_agy2/repo"
set +e
TMPDIR="$w_agy2/state" CANDIDATE_B2_ROOT="$w_agy2/repo/$EXP_REL" \
  BOUNDARY_EVIDENCE_OUT="$OUT_DIR/historical-agy002-on-fix01/independent-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$AGY2_TEST" \
  > "$OUT_DIR/historical-agy002-on-fix01/independent.tap" \
  2> "$OUT_DIR/historical-agy002-on-fix01/independent.stderr"
agy2_rc=$?
set -e
printf '%s\n' "$agy2_rc" > "$OUT_DIR/historical-agy002-on-fix01/independent.exit"
rm -rf "$w_agy2"
test "$agy2_rc" -eq 0

# 3. Diagnostic: raw AGY-002 10 defect-reproduction probes on FIX02 (b8dbdf25...)
w_agy2_raw="$SCRATCH_BASE/hist-agy002-raw-fix02"
rm -rf "$w_agy2_raw"
mkdir -p "$w_agy2_raw/repo" "$w_agy2_raw/state"
git -C "$REPO_ROOT" archive "$CANDIDATE" | tar -x -C "$w_agy2_raw/repo"
set +e
TMPDIR="$w_agy2_raw/state" CANDIDATE_B2_ROOT="$w_agy2_raw/repo/$EXP_REL" \
  BOUNDARY_EVIDENCE_OUT="$OUT_DIR/historical-agy002-raw-on-fix02/independent-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$AGY2_TEST" \
  > "$OUT_DIR/historical-agy002-raw-on-fix02/independent.tap" \
  2> "$OUT_DIR/historical-agy002-raw-on-fix02/independent.stderr"
agy2_raw_rc=$?
set -e
printf '%s\n' "$agy2_raw_rc" > "$OUT_DIR/historical-agy002-raw-on-fix02/independent.exit"
rm -rf "$w_agy2_raw"

# 4. Independent baseline 102-test run on parent (a5f7b3d2...)
w_base="$SCRATCH_BASE/baseline-parent-102"
rm -rf "$w_base"
mkdir -p "$w_base/repo" "$w_base/state"
git -C "$REPO_ROOT" archive "$PARENT" | tar -x -C "$w_base/repo"
set +e
TMPDIR="$w_base/state" node --test --test-concurrency=1 --test-reporter=tap \
  "$w_base/repo/$EXP_REL/test/b2.test.ts" \
  "$w_base/repo/$EXP_REL/test/fix01.test.ts" \
  "$w_base/repo/$EXP_REL/test/dsh.integration.test.ts" \
  "$w_base/repo/$EXP_REL/test/dsh.integration-fix01.test.ts" \
  > "$OUT_DIR/baseline-102-on-parent/original.tap" \
  2> "$OUT_DIR/baseline-102-on-parent/original.stderr"
base_rc=$?
set -e
printf '%s\n' "$base_rc" > "$OUT_DIR/baseline-102-on-parent/original.exit"
rm -rf "$w_base"
test "$base_rc" -eq 0

# 5. Two-round isolated rebuild from a5f7b3d2 + D12-source.patch & full 115-test execution
for i in 1 2; do
  logs="$OUT_DIR/round-$i"
  mkdir -p "$logs"
  rtmp="$SCRATCH_BASE/repro-round-$i"
  rm -rf "$rtmp"
  mkdir -p "$rtmp/repo" "$rtmp/state" "$rtmp/cand"

  git -C "$REPO_ROOT" archive "$PARENT" | tar -x -C "$rtmp/repo"
  git -C "$REPO_ROOT" archive "$CANDIDATE" "$EXP_REL" | tar -x -C "$rtmp/cand"
  git -C "$rtmp/repo" apply --check "$PROOF/D12-source.patch"
  git -C "$rtmp/repo" apply "$PROOF/D12-source.patch"
  diff -ruN "$rtmp/cand/$EXP_REL" "$rtmp/repo/$EXP_REL"
  diff_rc=$?

  started=$(date -u +'%Y-%m-%dT%H:%M:%SZ')
  {
    printf 'parent=%s\ncandidate=%s\ndiff_vs_candidate=%s\nworktree=%s\nTMPDIR=%s\n' \
      "$PARENT" "$CANDIDATE" "$diff_rc" "$rtmp/repo" "$rtmp/state"
    node --version
    "$PY_SCHEMA" --version
    "$PY_SCHEMA" -c 'import importlib.metadata as m; print("jsonschema " + m.version("jsonschema"))'
    git --version
    printf 'started_utc=%s\nsource_patch_sha256=%s\n' "$started" "$PATCH_SHA"
    if command -v tsc >/dev/null 2>&1; then tsc --version; else printf 'tsc UNVERIFIED (not available)\n'; fi
  } > "$logs/environment.txt"

  printf '%s\n' \
    "git archive $PARENT | tar -x -C isolated/repo" \
    "git apply --check D12-source.patch && git apply D12-source.patch" \
    "diff -ruN candidate/$EXP_REL isolated/repo/$EXP_REL" \
    "node $EXP_REL/test/dsh/generate.ts" \
    "$PY_SCHEMA -B $SCHEMA_CHECK isolated/repo generated.json" \
    "node --input-type=module -e 'import {dshDescriptor} from ...'" \
    "$PY_SCHEMA -B (Draft202012Validator on descriptor.json)" \
    "TMPDIR=isolated/state node --test --test-concurrency=1 --test-reporter=tap $EXP_REL/test/{b2,fix01,dsh.integration,dsh.integration-fix01,dsh.integration-fix02}.test.ts" \
    > "$logs/commands.txt"

  set +e
  TMPDIR="$rtmp/state" node "$rtmp/repo/$EXP_REL/test/dsh/generate.ts" \
    > "$rtmp/generated.json" 2> "$logs/generation.stderr"
  gen_rc=$?
  "$PY_SCHEMA" -B "$rtmp/repo/$SCHEMA_CHECK" "$rtmp/repo" "$rtmp/generated.json" \
    > "$logs/schema.stdout.json" 2> "$logs/schema.stderr"
  sch_rc=$?
  (
    cd "$rtmp/repo"
    node --input-type=module -e 'import {dshDescriptor} from "./experiments/wf5-bridge-b2/src/dsh/capabilities.ts"; console.log(JSON.stringify(dshDescriptor));'
  ) > "$rtmp/descriptor.json" 2> "$logs/descriptor-generation.stderr"
  desc_gen_rc=$?
  "$PY_SCHEMA" -B - "$rtmp/repo/$EXP_REL/interfaces/native-capability-descriptor.schema.json" "$rtmp/descriptor.json" \
    > "$logs/descriptor.stdout.json" 2> "$logs/descriptor.stderr" <<'PY'
import hashlib, json, sys
from pathlib import Path
from jsonschema import Draft202012Validator

schema_bytes, desc_bytes = (Path(p).read_bytes() for p in sys.argv[1:])
schema_doc = json.loads(schema_bytes)
Draft202012Validator.check_schema(schema_doc)
Draft202012Validator(schema_doc).validate(json.loads(desc_bytes))
print(json.dumps({
    "status": "PASS",
    "draft": "2020-12",
    "descriptor_sha256": hashlib.sha256(desc_bytes).hexdigest(),
    "schema_sha256": hashlib.sha256(schema_bytes).hexdigest(),
}))
PY
  desc_rc=$?
  TMPDIR="$rtmp/state" node --test --test-concurrency=1 --test-reporter=tap \
    "$rtmp/repo/$EXP_REL/test/b2.test.ts" \
    "$rtmp/repo/$EXP_REL/test/fix01.test.ts" \
    "$rtmp/repo/$EXP_REL/test/dsh.integration.test.ts" \
    "$rtmp/repo/$EXP_REL/test/dsh.integration-fix01.test.ts" \
    "$rtmp/repo/$EXP_REL/test/dsh.integration-fix02.test.ts" \
    > "$logs/suite.tap" 2> "$logs/suite.stderr"
  suite_rc=$?
  typecheck_rc="null"
  if command -v tsc >/dev/null 2>&1; then
    mapfile -t ts_sources < <(find "$rtmp/repo/$EXP_REL/src" "$rtmp/repo/$EXP_REL/test" -name '*.ts' | sort)
    tsc --noEmit --strict --target es2023 --module nodenext --allowImportingTsExtensions --resolveJsonModule "${ts_sources[@]}" \
      > "$logs/typecheck.stdout" 2> "$logs/typecheck.stderr"
    typecheck_rc=$?
  fi
  set -e

  gen_sha=$(sha256sum "$rtmp/generated.json" | cut -d ' ' -f 1)
  printf '%s\n' "$gen_sha" > "$logs/generated.sha256"
  finished=$(date -u +'%Y-%m-%dT%H:%M:%SZ')

  printf '{"generation":%d,"schema":%d,"descriptor_generation":%d,"descriptor":%d,"suite":%d,"typecheck":%s}\n' \
    "$gen_rc" "$sch_rc" "$desc_gen_rc" "$desc_rc" "$suite_rc" "$typecheck_rc" > "$logs/exits.json"
  "$PY_SCHEMA" -c "import json; print(json.dumps({'round':$i,'started_utc':'$started','finished_utc':'$finished','diff_vs_candidate':$diff_rc,'generated_sha256':'$gen_sha','expected_fix01_d06_sha256':'$FIX01_D06_SHA','generation_exit':$gen_rc,'schema_exit':$sch_rc,'descriptor_generation_exit':$desc_gen_rc,'descriptor_exit':$desc_rc,'suite_exit':$suite_rc,'typecheck_exit':None if '$typecheck_rc'=='null' else int('$typecheck_rc')}, indent=2))" \
    > "$logs/meta.json"

  rm -rf "$rtmp"
  test "$gen_rc:$sch_rc:$desc_gen_rc:$desc_rc:$suite_rc" = "0:0:0:0:0"
  test "$gen_sha" = "$FIX01_D06_SHA"
done

cmp "$OUT_DIR/round-1/generated.sha256" "$OUT_DIR/round-2/generated.sha256"
cmp "$OUT_DIR/round-1/descriptor.stdout.json" "$OUT_DIR/round-2/descriptor.stdout.json"
echo "TWO_ROUND_REPRO_OK"
