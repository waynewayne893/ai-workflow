#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 2 ]; then
  echo 'Usage: bash reproduce.sh REPOSITORY NEW_OUTPUT_DIRECTORY' >&2
  exit 2
fi
repo=$(realpath "$1")
out=$(realpath -m "$2")
proof=$(dirname "$(realpath "$0")")
parent=9d0535e02da38b436109c93222adc375872ecf20
candidate=7dee54ff4b84439b08dc3c89699f862cef24a15c
schema=evidence/wf5-bridge/b2-001/integration-001/D04-validate-schemas.py
boundary=evidence/wf5-bridge/b2-001/integration-agy-001/D07-boundary-tests/boundary-integration.test.ts
experiment=experiments/wf5-bridge-b2
test ! -e "$out"
mkdir "$out"
baseline=$(mktemp -d -t wf5-bridge-fix01-baseline.XXXXXXXX)
mkdir "$baseline/repo" "$baseline/state" "$out/before"
git -C "$repo" archive "$candidate" | tar -x -C "$baseline/repo"
TMPDIR="$baseline/state" CANDIDATE_B2_ROOT="$baseline/repo/$experiment" BOUNDARY_EVIDENCE_OUT="$out/before/boundary-results.json" \
  node --test --test-concurrency=1 --test-reporter=tap "$repo/$boundary" \
  > "$out/before/boundary.tap" 2> "$out/before/boundary.stderr"
TMPDIR="$baseline/state" node --test --test-concurrency=1 --test-reporter=tap \
  "$baseline/repo/$experiment/test/"{b2,fix01,dsh.integration}.test.ts \
  > "$out/before/original-88.tap" 2> "$out/before/original-88.stderr"
for i in 1 2; do
  logs="$out/round-$i"
  root=$(mktemp -d -t "wf5-bridge-fix01-round-$i.XXXXXXXX")
  mkdir "$logs" "$root/repo" "$root/state"
  git -C "$repo" archive "$parent" | tar -x -C "$root/repo"
  (
    cd "$root/repo"
    git apply --check "$proof/D12-source.patch"
    git apply "$proof/D12-source.patch"
    export TMPDIR="$root/state"
    {
      printf 'parent=%s\nworktree=%s\nTMPDIR=%s\n' "$parent" "$PWD" "$TMPDIR"
      node --version
      python3 --version
      git --version
      python3 -c 'import importlib.metadata as m; print("jsonschema " + m.version("jsonschema"))'
      printf 'started_utc='
      date -u +'%Y-%m-%dT%H:%M:%SZ'
      printf 'source_patch_sha256='
      sha256sum "$proof/D12-source.patch" | cut -d ' ' -f 1
      if command -v tsc >/dev/null; then tsc --version; else printf 'tsc UNVERIFIED (not available)\n'; fi
    } > "$logs/environment.txt"
    printf '%s\n' "git archive $parent | tar -x -C isolated/repo" \
      'git apply --check D12-source.patch' 'git apply D12-source.patch' \
      "node $experiment/test/dsh/generate.ts" \
      "python3 -B $schema isolated/repo fixtures.json" \
      "node --test --test-concurrency=1 --test-reporter=tap $experiment/test/{b2,fix01,dsh.integration,dsh.integration-fix01}.test.ts" \
      > "$logs/commands.txt"
    set +e
    node "$experiment/test/dsh/generate.ts" > "$logs/generated.json" 2> "$logs/generation.stderr"
    generation=$?
    python3 -B "$schema" "$PWD" "$logs/generated.json" > "$logs/schema.stdout.json" 2> "$logs/schema.stderr"
    schema_run=$?
    node --test --test-concurrency=1 --test-reporter=tap "$experiment/test/"{b2,fix01,dsh.integration,dsh.integration-fix01}.test.ts \
      > "$logs/suite.tap" 2> "$logs/suite.stderr"
    suite=$?
    set -e
    printf '{"generation":%d,"schema":%d,"suite":%d}\n' "$generation" "$schema_run" "$suite" > "$logs/exits.json"
    test "$generation:$schema_run:$suite" = '0:0:0'
  )
done
cmp "$out/round-1/generated.json" "$out/round-2/generated.json"
