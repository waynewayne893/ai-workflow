#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../../../.." && pwd)"
SCRATCH_ROOT="/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-br-b2-integration-agy-001"
PARENT="4b8b92226e727385abc288f994b86e51ee0e4cef"
CANDIDATE="7dee54ff4b84439b08dc3c89699f862cef24a15c"
PATCH_FILE="$REPO_ROOT/evidence/wf5-bridge/b2-001/integration-001/D12-source.patch"
JSONSCHEMA_PY="/opt/pipx/venvs/check-jsonschema/bin/python"

PATCH_SHA="$(sha256sum "$PATCH_FILE" | awk '{print $1}')"
test "$PATCH_SHA" = "582b596b206f053206adba2c783a30bce50c3940f8f9467266c0d61124de9c82"

for round in 1 2; do
  ROUND_SCRATCH="$SCRATCH_ROOT/repro-round-$round"
  ROUND_OUT="$SCRIPT_DIR/round-$round"
  rm -rf "$ROUND_SCRATCH"
  mkdir -p "$ROUND_SCRATCH/repo" "$ROUND_SCRATCH/tmp" "$ROUND_OUT"

  git -C "$REPO_ROOT" archive "$PARENT" | tar -x -C "$ROUND_SCRATCH/repo"
  (
    cd "$ROUND_SCRATCH/repo"
    git apply --check "$PATCH_FILE"
    git apply "$PATCH_FILE"
  )

  START_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
  {
    printf 'parent=%s\n' "$PARENT"
    printf 'candidate=%s\n' "$CANDIDATE"
    printf 'round=%s\n' "$round"
    printf 'isolated_repo=%s\n' "$ROUND_SCRATCH/repo"
    printf 'tmpdir=%s\n' "$ROUND_SCRATCH/tmp"
    printf 'started_utc=%s\n' "$START_UTC"
    printf 'uname=%s\n' "$(uname -srm)"
    printf 'node=%s\n' "$(node --version)"
    printf 'python3=%s\n' "$(python3 --version)"
    printf 'jsonschema_python=%s\n' "$("$JSONSCHEMA_PY" -c 'import importlib.metadata as m; print(m.version("jsonschema"))')"
    printf 'git=%s\n' "$(git --version)"
    if command -v tsc >/dev/null 2>&1; then
      printf 'tsc=%s\n' "$(tsc --version)"
    else
      printf 'tsc=UNVERIFIED (not installed)\n'
    fi
    printf 'source_patch_sha256=%s\n' "$PATCH_SHA"
  } > "$ROUND_OUT/environment.txt"

  printf '%s\n' \
    "git -C $REPO_ROOT archive $PARENT | tar -x -C $ROUND_SCRATCH/repo" \
    "git apply --check $PATCH_FILE" \
    "git apply $PATCH_FILE" \
    "TMPDIR=$ROUND_SCRATCH/tmp node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts test/dsh.integration.test.ts" \
    > "$ROUND_OUT/commands.txt"

  BEFORE_HASHES="$(cd "$ROUND_SCRATCH/repo/experiments/wf5-bridge-b2" && find . -type f | sort | xargs sha256sum)"

  set +e
  (
    cd "$ROUND_SCRATCH/repo/experiments/wf5-bridge-b2"
    export TMPDIR="$ROUND_SCRATCH/tmp"
    node --test --test-concurrency=1 --test-reporter=tap \
      test/b2.test.ts test/fix01.test.ts test/dsh.integration.test.ts \
      > "$ROUND_OUT/suite.tap" 2> "$ROUND_OUT/suite.stderr"
  )
  SUITE_EXIT=$?
  set -e

  END_UTC="$(date -u +'%Y-%m-%dT%H:%M:%SZ')"
  AFTER_HASHES="$(cd "$ROUND_SCRATCH/repo/experiments/wf5-bridge-b2" && find . -type f | sort | xargs sha256sum)"
  SOURCE_UNCHANGED=false
  if [ "$BEFORE_HASHES" = "$AFTER_HASHES" ]; then
    SOURCE_UNCHANGED=true
  fi

  printf '{"suite":%d}\n' "$SUITE_EXIT" > "$ROUND_OUT/exits.json"
  python3 -B - <<PY
import hashlib, json, pathlib
round_out = pathlib.Path("$ROUND_OUT")
tap = round_out / "suite.tap"
err = round_out / "suite.stderr"
tmp_dir = pathlib.Path("$ROUND_SCRATCH/tmp")
scenario_dirs = [p.name for p in tmp_dir.iterdir() if p.is_dir() and p.name.startswith("scenario-")]
meta = {
    "round": $round,
    "cwd": "$ROUND_SCRATCH/repo/experiments/wf5-bridge-b2",
    "tmpdir": "$ROUND_SCRATCH/tmp",
    "command": "node --test --test-concurrency=1 --test-reporter=tap test/b2.test.ts test/fix01.test.ts test/dsh.integration.test.ts",
    "node_version": "$(node --version)",
    "tsc_status": "UNVERIFIED",
    "start_utc": "$START_UTC",
    "end_utc": "$END_UTC",
    "exit_code": $SUITE_EXIT,
    "stdout_file": "suite.tap",
    "stdout_bytes": tap.stat().st_size,
    "stdout_sha256": hashlib.sha256(tap.read_bytes()).hexdigest(),
    "stderr_file": "suite.stderr",
    "stderr_bytes": err.stat().st_size,
    "stderr_sha256": hashlib.sha256(err.read_bytes()).hexdigest(),
    "source_files_unchanged": $( [ "$SOURCE_UNCHANGED" = "true" ] && echo "True" || echo "False" ),
    "tmpdir_scenario_count": len(scenario_dirs),
}
(round_out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
PY
  test "$SUITE_EXIT" -eq 0
done

echo "TWO_ROUND_REPRO_OK"
