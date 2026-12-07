#!/usr/bin/env bash
# Logic validation harness for wf5-input-001-export.sh.
# Uses a SYNTHETIC repository only. Produces NO valid transfer artifact.
set -Eeuo pipefail
BASE="/workspace/wf5-input-001/selftest"
SCRIPT="/workspace/wf5-input-001/wf5-input-001-export.sh"
rm -rf "$BASE"/repo* "$BASE"/out-* "$BASE"/t*.log "$BASE"/expected.env
mkdir -p "$BASE"
REPO="$BASE/repo"
mkdir -p "$REPO"
cd "$REPO"

git init -q -b main
git config user.email "selftest@example.invalid"
git config user.name "selftest"
git remote add origin "https://github.com/waynewayne893/ai-workflow.git"

mkdir -p docs/v5 evidence/wf5-joint/g0-004-p2-design-001
printf 'agents\n' > AGENTS.md
printf 'readme\n' > README.md
printf 'handoff\n' > HANDOFF.md
printf 'shared contract 0.3.0-draft\n' > docs/v5/shared-contract.md
printf 'architecture\n' > docs/v5/architecture.md
printf 'roadmap\n' > docs/v5/roadmap.md
for f in D03-evidence-lifecycle-design D05-control-linearization-design D07-core-design-candidate \
         D09-design-tradeoffs-and-counterexamples D10-independent-review-handoff; do
  printf '%s\n' "$f" > "docs/v5/$f.md"
done
printf 'design evidence\n' > evidence/wf5-joint/g0-004-p2-design-001/DESIGN-001.md
git add -A && git commit -qm "main baseline"
MAIN="$(git rev-parse HEAD)"

git checkout -q -b fix04-tmp
printf 'fix04\n' > fix04.txt
git add -A && git commit -qm "core fix04"
FIX04="$(git rev-parse HEAD)"

git checkout -q -b fix/wf5-core-g0-003-a-fix05
mkdir -p prototypes/g0-003-atomic-state-mock evidence/wf5-core/g0-003-a-fix05
printf 'mock\n' > prototypes/g0-003-atomic-state-mock/mock.py
printf 'atomic\n' > prototypes/g0-003-atomic-state-mock/atomic_state.py
printf 'd02 design\n' > evidence/wf5-core/g0-003-a-fix05/D02-evidence-disposition-design.md
git add -A && git commit -qm "core fix05"
FIX05="$(git rev-parse HEAD)"

git checkout -q -b review/wf5-core-g0-003-a-review-004 "$MAIN"
printf 'review004\n' > review004.txt
git add -A && git commit -qm "review 004"
REVIEW004="$(git rev-parse HEAD)"

git checkout -q -b review/wf5-bridge-b2-integration-agy-003 "$MAIN"
printf 'bridge fix02\n' > bridge-fix02.txt
git add -A && git commit -qm "bridge fix02"
BRIDGE_FIX02="$(git rev-parse HEAD)"
printf 'agy003\n' > agy003.txt
git add -A && git commit -qm "bridge agy003"
AGY003="$(git rev-parse HEAD)"

git checkout -q -b research/wf5-g0-004-p2-design-001 "$MAIN"
printf 'design extra\n' > evidence/wf5-joint/g0-004-p2-design-001/DESIGN-001-extra.md
# Deliberate content divergence on one Required Reading path across refs.
printf 'architecture (design-branch variant)\n' > docs/v5/architecture.md
git add -A && git commit -qm "design 001"
DESIGN001="$(git rev-parse HEAD)"

git checkout -q --orphan orphan-tmp
git rm -rq --cached . >/dev/null 2>&1 || true
printf 'orphan\n' > orphan.txt
git add -A && git commit -qm "orphan"
ORPHAN="$(git rev-parse HEAD)"
git checkout -q main
git branch -qD orphan-tmp
git branch -qD fix04-tmp

FIX05_TREE="$(git rev-parse "${FIX05}^{tree}")"
DESIGN_TREE="$(git rev-parse "${DESIGN001}^{tree}")"
CONTRACT_BLOB="$(git rev-parse "${MAIN}:docs/v5/shared-contract.md")"

cat >"$BASE/expected.env" <<EOF
MAIN=$MAIN
FIX04=$FIX04
FIX05=$FIX05
REVIEW004=$REVIEW004
AGY003=$AGY003
DESIGN001=$DESIGN001
BRIDGE_FIX02=$BRIDGE_FIX02
FIX05_TREE=$FIX05_TREE
DESIGN_TREE=$DESIGN_TREE
CONTRACT_BLOB=$CONTRACT_BLOB
ORPHAN=$ORPHAN
EOF

set -a; . "$BASE/expected.env"; set +a

pass_env() { # pass_env <extra env assignments...>
  local -a extra=("$@")
  env WF5_SELFTEST=1 \
    WF5_EXPECT_MAIN="$MAIN" WF5_EXPECT_FIX05="$FIX05" WF5_EXPECT_REVIEW004="$REVIEW004" \
    WF5_EXPECT_AGY003="$AGY003" WF5_EXPECT_DESIGN001="$DESIGN001" WF5_EXPECT_FIX04="$FIX04" \
    WF5_EXPECT_BRIDGE_FIX02="$BRIDGE_FIX02" WF5_EXPECT_FIX05_TREE="$FIX05_TREE" \
    WF5_EXPECT_DESIGN_TREE="$DESIGN_TREE" WF5_EXPECT_CONTRACT_BLOB="$CONTRACT_BLOB" \
    "${extra[@]}"
}

RESULT=""
report() { # report <name> <expected-rc> <actual-rc>
  local name="$1" want="$2" got="$3"
  if [ "$want" = "$got" ]; then
    echo "PASS  $name  (exit $got as expected)"
  else
    echo "FAIL  $name  (expected exit $want, got $got)"
    RESULT="HAS_FAILURES"
  fi
}

# ---- T1 happy path -------------------------------------------------------
set +e
pass_env bash "$SCRIPT" "$REPO" "$BASE/out-happy" >"$BASE/t1.log" 2>&1
rc=$?
set -e
report "T1 happy path" 0 "$rc"
[ -s "$BASE/out-happy/WF5-MINIMAX-INPUT-001.bundle" ] || { echo "FAIL  T1 bundle missing"; RESULT="HAS_FAILURES"; }
[ -s "$BASE/out-happy/WF5-MINIMAX-INPUT-001-MANIFEST.txt" ] || { echo "FAIL  T1 manifest missing"; RESULT="HAS_FAILURES"; }
grep -q 'SELFTEST / NOT A VALID TRANSFER ARTIFACT' "$BASE/out-happy/WF5-MINIMAX-INPUT-001-MANIFEST.txt" \
  || { echo "FAIL  T1 manifest not stamped as selftest"; RESULT="HAS_FAILURES"; }
grep -q 'INPUT SNAPSHOT READY FOR HUMAN TRANSFER' "$BASE/out-happy/WF5-MINIMAX-INPUT-001-MANIFEST.txt" \
  && { echo "FAIL  T1 manifest wrongly claims transfer readiness"; RESULT="HAS_FAILURES"; }
grep -q 'CONTENT_DIVERGES' "$BASE/out-happy/WF5-MINIMAX-INPUT-001-MANIFEST.txt" \
  || { echo "FAIL  T1 content divergence across refs not detected"; RESULT="HAS_FAILURES"; }
if awk -F'|' '/^## 8\./{s=1;next} /^## 9\./{s=0} s && $5 ~ /^AMBIGUOUS_PATHS/{f=1} END{exit !f}' \
     "$BASE/out-happy/WF5-MINIMAX-INPUT-001-MANIFEST.txt"; then
  echo "FAIL  T1 false AMBIGUOUS_PATHS on unique paths"; RESULT="HAS_FAILURES"
fi
echo "      (T1 extra checks: CONTENT_DIVERGES detected, no false ambiguity)"

# ---- T2 drift on main ---------------------------------------------------
cp -a "$REPO" "$BASE/repo-drift"
git -C "$BASE/repo-drift" checkout -q main
printf 'drift\n' > "$BASE/repo-drift/drift.txt"
git -C "$BASE/repo-drift" add -A
git -C "$BASE/repo-drift" commit -qm "drift commit"
set +e
pass_env bash "$SCRIPT" "$BASE/repo-drift" "$BASE/out-drift" >"$BASE/t2.log" 2>&1
rc=$?
set -e
report "T2 branch drift hard stop" 3 "$rc"
[ -f "$BASE/out-drift/WF5-MINIMAX-INPUT-001.bundle" ] \
  && { echo "FAIL  T2 produced a bundle despite drift"; RESULT="HAS_FAILURES"; }
[ -f "$BASE/out-drift/WF5-MINIMAX-INPUT-001-STOP-REPORT.txt" ] \
  || { echo "FAIL  T2 stop report missing"; RESULT="HAS_FAILURES"; }

# ---- T3 unreachable fixed commit ---------------------------------------
set +e
pass_env WF5_EXPECT_FIX04="$ORPHAN" bash "$SCRIPT" "$REPO" "$BASE/out-unreach" >"$BASE/t3.log" 2>&1
rc=$?
set -e
report "T3 unreachable FIX04 hard stop" 4 "$rc"

# ---- T4 suspected secret ------------------------------------------------
cp -a "$REPO" "$BASE/repo-secret"
git -C "$BASE/repo-secret" checkout -q main
printf 'token ghp_abcdefghijklmnopqrstuvwxyz012345\n' > "$BASE/repo-secret/leak.txt"
git -C "$BASE/repo-secret" add -A
git -C "$BASE/repo-secret" commit -qm "leak"
SECRET_MAIN="$(git -C "$BASE/repo-secret" rev-parse HEAD)"
set +e
pass_env WF5_EXPECT_MAIN="$SECRET_MAIN" bash "$SCRIPT" "$BASE/repo-secret" "$BASE/out-secret" >"$BASE/t4.log" 2>&1
rc=$?
set -e
report "T4 suspected secret hard stop" 5 "$rc"
grep -q 'ghp_abcdefghijklmnopqrstuvwxyz012345' "$BASE/out-secret/raw/work/secret-hits.txt" 2>/dev/null \
  && { echo "FAIL  T4 secret value leaked unredacted into evidence"; RESULT="HAS_FAILURES"; }

# ---- T5 override without selftest --------------------------------------
set +e
env WF5_EXPECT_MAIN="$MAIN" bash "$SCRIPT" "$REPO" "$BASE/out-ovr" >"$BASE/t5.log" 2>&1
rc=$?
set -e
report "T5 baseline override refused" 2 "$rc"

# ---- T6 shallow clone ---------------------------------------------------
git clone -q --depth 1 "file://$REPO" "$BASE/repo-shallow" 2>/dev/null || true
if [ -d "$BASE/repo-shallow/.git" ]; then
  git -C "$BASE/repo-shallow" remote set-url origin "https://github.com/waynewayne893/ai-workflow.git"
  set +e
  pass_env bash "$SCRIPT" "$BASE/repo-shallow" "$BASE/out-shallow" >"$BASE/t6.log" 2>&1
  rc=$?
  set -e
  report "T6 shallow clone refused" 2 "$rc"
else
  echo "SKIP  T6 shallow clone (could not create shallow clone)"
fi

# ---- T7 wrong repository identity --------------------------------------
cp -a "$REPO" "$BASE/repo-wrong"
git -C "$BASE/repo-wrong" remote set-url origin "https://github.com/someone-else/other-repo.git"
set +e
pass_env bash "$SCRIPT" "$BASE/repo-wrong" "$BASE/out-wrong" >"$BASE/t7.log" 2>&1
rc=$?
set -e
report "T7 wrong repo identity refused" 2 "$rc"

echo ""
echo "=== selftest result: ${RESULT:-ALL_PASS} ==="
