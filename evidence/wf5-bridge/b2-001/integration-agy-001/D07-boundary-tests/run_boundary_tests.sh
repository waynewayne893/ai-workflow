#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../../.." && pwd)"
SCRATCH_ROOT="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-br-b2-integration-agy-001/boundary-run"
PARENT="4b8b92226e727385abc288f994b86e51ee0e4cef"
PATCH_FILE="$REPO_ROOT/evidence/wf5-bridge/b2-001/integration-001/D12-source.patch"

rm -rf "$SCRATCH_ROOT"
mkdir -p "$SCRATCH_ROOT/repo" "$SCRATCH_ROOT/tmp"
git -C "$REPO_ROOT" archive "$PARENT" | tar -x -C "$SCRATCH_ROOT/repo"
(
  cd "$SCRATCH_ROOT/repo"
  git apply --check "$PATCH_FILE"
  git apply "$PATCH_FILE"
)

START_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
export TMPDIR="$SCRATCH_ROOT/tmp"
export CANDIDATE_B2_ROOT="$SCRATCH_ROOT/repo/experiments/wf5-bridge-b2"
export BOUNDARY_EVIDENCE_OUT="$SCRIPT_DIR/boundary-results.json"

set +e
node --test --test-concurrency=1 --test-reporter=tap "$SCRIPT_DIR/boundary-integration.test.ts" \
  > "$SCRIPT_DIR/boundary.tap" 2> "$SCRIPT_DIR/boundary.stderr"
EXIT_CODE=$?
set -e
END_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"

python3 -B - <<PY
import hashlib, json, pathlib
out = pathlib.Path("$SCRIPT_DIR")
tap = out / "boundary.tap"
err = out / "boundary.stderr"
res = out / "boundary-results.json"
meta = {
    "command": "node --test --test-concurrency=1 --test-reporter=tap boundary-integration.test.ts",
    "candidate_b2_root": "$CANDIDATE_B2_ROOT",
    "node_version": "$(node --version)",
    "start_utc": "$START_UTC",
    "end_utc": "$END_UTC",
    "exit_code": $EXIT_CODE,
    "tap_bytes": tap.stat().st_size,
    "tap_sha256": hashlib.sha256(tap.read_bytes()).hexdigest(),
    "stderr_bytes": err.stat().st_size,
    "stderr_sha256": hashlib.sha256(err.read_bytes()).hexdigest(),
    "results_sha256": hashlib.sha256(res.read_bytes()).hexdigest() if res.exists() else None,
}
(out / "boundary.meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
PY

test "$EXIT_CODE" -eq 0
echo "BOUNDARY_SUITE_OK exit=0"
