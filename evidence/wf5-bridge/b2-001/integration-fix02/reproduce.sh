#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 2 ]; then
  printf 'Usage: bash reproduce.sh REPOSITORY NEW_OUTPUT_DIRECTORY\n' >&2
  exit 2
fi
repo=$(realpath "$1")
out=$(realpath -m "$2")
proof=$(dirname "$(realpath "$0")")
parent=a5f7b3d25480e2979d16d7b9171f6ec89f57faf7
schema=evidence/wf5-bridge/b2-001/integration-001/D04-validate-schemas.py
experiment=experiments/wf5-bridge-b2
mkdir "$out"
for i in 1 2; do
  logs="$out/round-$i"
  root=$(mktemp -d -t "wf5-bridge-fix02-round-$i.XXXXXXXX")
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
      "node --input-type=module (import and serialize dshDescriptor from $experiment/src/dsh/capabilities.ts)" \
      'python3 -B (Draft202012Validator.check_schema and .validate on native-capability-descriptor.schema.json and serialized descriptor)' \
      "node --test --test-concurrency=1 --test-reporter=tap $experiment/test/{b2,fix01,dsh.integration,dsh.integration-fix01,dsh.integration-fix02}.test.ts" \
      > "$logs/commands.txt"
    set +e
    node "$experiment/test/dsh/generate.ts" > "$root/generated.json" 2> "$logs/generation.stderr"
    generation=$?
    sha256sum "$root/generated.json" | cut -d ' ' -f1 > "$logs/generated.sha256"
    python3 -B "$schema" "$PWD" "$root/generated.json" > "$logs/schema.stdout.json" 2> "$logs/schema.stderr"
    schema_run=$?
    node --input-type=module -e 'import {dshDescriptor} from "./experiments/wf5-bridge-b2/src/dsh/capabilities.ts"; console.log(JSON.stringify(dshDescriptor));' \
      > "$root/descriptor.json" 2> "$logs/descriptor-generation.stderr"
    descriptor_generation=$?
    python3 -B - "$experiment/interfaces/native-capability-descriptor.schema.json" "$root/descriptor.json" \
      > "$logs/descriptor.stdout.json" 2> "$logs/descriptor.stderr" <<'PY'
import hashlib
import json
from pathlib import Path
import sys
from jsonschema import Draft202012Validator

schema, descriptor = (Path(arg).read_bytes() for arg in sys.argv[1:])
document = json.loads(schema)
Draft202012Validator.check_schema(document)
Draft202012Validator(document).validate(json.loads(descriptor))
print(json.dumps({
    "status": "PASS",
    "draft": "2020-12",
    "descriptor_sha256": hashlib.sha256(descriptor).hexdigest(),
    "schema_sha256": hashlib.sha256(schema).hexdigest(),
}))
PY
    descriptor=$?
    node --test --test-concurrency=1 --test-reporter=tap \
      "$experiment/test/"{b2,fix01,dsh.integration,dsh.integration-fix01,dsh.integration-fix02}.test.ts \
      > "$logs/suite.tap" 2> "$logs/suite.stderr"
    suite=$?
    typecheck=null
    if command -v tsc >/dev/null; then
      printf '%s\n' 'tsc --noEmit --strict --target es2023 --module nodenext --allowImportingTsExtensions --resolveJsonModule (all experiment .ts files)' >> "$logs/commands.txt"
      mapfile -t sources < <(find "$experiment/src" "$experiment/test" -name '*.ts' | sort)
      tsc --noEmit --strict --target es2023 --module nodenext --allowImportingTsExtensions --resolveJsonModule "${sources[@]}" \
        > "$logs/typecheck.stdout" 2> "$logs/typecheck.stderr"
      typecheck=$?
    fi
    set -e
    printf '{"generation":%d,"schema":%d,"descriptor_generation":%d,"descriptor":%d,"suite":%d,"typecheck":%s}\n' \
      "$generation" "$schema_run" "$descriptor_generation" "$descriptor" "$suite" "$typecheck" > "$logs/exits.json"
    test "$generation:$schema_run:$descriptor_generation:$descriptor:$suite" = '0:0:0:0:0'
  )
done
cmp "$out/round-1/generated.sha256" "$out/round-2/generated.sha256"
cmp "$out/round-1/descriptor.stdout.json" "$out/round-2/descriptor.stdout.json"
