#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 3 ]; then
  printf '%s\n' 'Usage: bash D07-reproduce.sh BASE_REPO SOURCE_PATCH EMPTY_RUN_ROOT' >&2
  exit 2
fi
base=$(realpath "$1")
patch=$(realpath "$2")
out=$(realpath -m "$3")
test ! -e "$out"
mkdir -p "$out"
tools=$(dirname "$(realpath "$0")")
parent=4b8b92226e727385abc288f994b86e51ee0e4cef
for round in 1 2; do
  logs="$out/round-$round"
  mkdir -p "$logs"
  isolated=$(mktemp -d -t "wf5-integration-r${round}.XXXXXXXX")
  mkdir "$isolated/repo" "$isolated/state"
  git -C "$base" archive "$parent" | tar -x -C "$isolated/repo"
  (
    cd "$isolated/repo"
    git apply --check "$patch"
    git apply "$patch"
    export TMPDIR="$isolated/state"
    experiment=experiments/wf5-bridge-b2
    {
      printf 'parent=%s\nround=%s\ncheckout=%s\nTMPDIR=%s\n' "$parent" "$round" "$PWD" "$TMPDIR"
      printf 'started_utc='
      date -u +'%Y-%m-%dT%H:%M:%SZ'
      uname -srm
      node --version
      python3 --version
      git --version
      python3 -c 'import importlib.metadata as m; print("jsonschema " + m.version("jsonschema"))'
      if command -v tsc >/dev/null; then tsc --version; else printf 'tsc UNVERIFIED (not on PATH)\n'; fi
      printf 'source_patch_sha256='
      sha256sum "$patch" | cut -d ' ' -f 1
    } > "$logs/environment.txt"
    printf '%s\n' \
      "git archive $parent | tar -x -C isolated/repo" \
      'git apply --check D12-source.patch' \
      'git apply D12-source.patch' \
      "node $experiment/test/dsh/generate.ts" \
      'python3 -B D04-validate-schemas.py isolated/repo generated.json' \
      "node --test --test-concurrency=1 --test-reporter=tap $experiment/test/b2.test.ts $experiment/test/fix01.test.ts $experiment/test/dsh.integration.test.ts" \
      > "$logs/commands.txt"
    set +e
    node "$experiment/test/dsh/generate.ts" > "$isolated/generated.json" 2> "$logs/generation.stderr"
    gen=$?
    sha256sum "$isolated/generated.json" | cut -d ' ' -f 1 > "$logs/fixture.sha256"
    python3 -B "$tools/D04-validate-schemas.py" "$PWD" "$isolated/generated.json" \
      > "$logs/schema.stdout.json" 2> "$logs/schema.stderr"
    schema=$?
    node --test --test-concurrency=1 --test-reporter=tap \
      "$experiment/test/b2.test.ts" "$experiment/test/fix01.test.ts" "$experiment/test/dsh.integration.test.ts" \
      > "$logs/suite.tap" 2> "$logs/suite.stderr"
    suite=$?
    set -e
    printf '{"generation":%d,"schema":%d,"suite":%d}\n' "$gen" "$schema" "$suite" > "$logs/exits.json"
    test "$gen:$schema:$suite" = 0:0:0
  )
done
cmp "$out/round-1/fixture.sha256" "$out/round-2/fixture.sha256"
