#!/usr/bin/env bash
set -euo pipefail
ROOT=/tmp/gb-r02-reproduce
rm -rf "$ROOT"
mkdir -p "$ROOT/src" "$ROOT/test"
cp /opt/cursor/artifacts/gb-r02/src/budget-authority.js "$ROOT/src/budget-authority.js"
cp /opt/cursor/artifacts/gb-r02/test/run-tests.mjs "$ROOT/test/run-tests.mjs"
# The preserved test file points at /tmp/gb-r02-sandbox. Rewrite only the reproduce copy.
python3 - "$ROOT" << 'PY'
import pathlib, sys
root = pathlib.Path(sys.argv[1])
file = root / "test" / "run-tests.mjs"
file.write_text(file.read_text().replace("/tmp/gb-r02-sandbox", str(root)))
PY
cd "$ROOT"
npm init -y >/dev/null
npm install --no-fund --no-audit miniflare@4.20260730.0 wrangler@4.170.0
./node_modules/.bin/workerd --version
node test/run-tests.mjs
