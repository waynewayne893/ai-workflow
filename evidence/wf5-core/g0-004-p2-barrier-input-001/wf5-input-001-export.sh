#!/usr/bin/env bash
# =============================================================================
# WF5-CORE-BARRIER-INPUT-001 — Offline Git Object Snapshot Preparation
# Purpose : MiniMax Engineering Input Transfer
# Target  : WF5-G0-004-P2-CORE-BARRIER-POC-001
#
# READ-ONLY WITH RESPECT TO THE SOURCE REPOSITORY AND THE REMOTE.
# This script does NOT: push, create PR/Issue, merge branches, modify source
# code, modify history, add credentials, install dependencies, start agents,
# re-run engineering regression, or auto-start any implementation task.
#
# Usage:
#   bash wf5-input-001-export.sh <path-to-authenticated-clone> <output-dir>
#
# Optional env:
#   FETCH=1   allow `git fetch` of the five fixed branches when missing locally
#             (read-only for the remote; only writes local refs)
#
# SELFTEST (script-logic validation only, never a valid transfer artifact):
#   WF5_SELFTEST=1 together with WF5_EXPECT_* overrides. Output is stamped
#   "SELFTEST / NOT A VALID TRANSFER ARTIFACT" and the ready line is suppressed.
#
# Exit codes:
#   0  INPUT SNAPSHOT READY FOR HUMAN TRANSFER (or SELFTEST COMPLETE)
#   2  usage / environment error
#   3  STOP: fixed branch drift
#   4  STOP: required commit not reachable from selected refs
#   5  STOP: suspected secret / data eligibility problem
#   6  STOP: bundle creation or bundle ref scope problem
#   7  STOP: independent verification failed
#   8  STOP: required reading / evidence completeness failed
# =============================================================================
set -Eeuo pipefail
IFS=$'\n\t'

TASK_ID="WF5-CORE-BARRIER-INPUT-001"
TARGET_TASK="WF5-G0-004-P2-CORE-BARRIER-POC-001"
EXPECTED_REPO="waynewayne893/ai-workflow"
BUNDLE_NAME="WF5-MINIMAX-INPUT-001.bundle"
MANIFEST_NAME="WF5-MINIMAX-INPUT-001-MANIFEST.txt"
STOP_NAME="WF5-MINIMAX-INPUT-001-STOP-REPORT.txt"
MAX_SCAN_BYTES=5242880   # 5 MiB; larger blobs are not secret-scanned (residual limit)

SELFTEST="${WF5_SELFTEST:-0}"
OVERRIDDEN=0

# ---------------------------------------------------------------- helpers ----
say() { printf '%s\n' "$*" | tee -a "$RAW_LOG"; }

die() { # die <code> <reason...>
  local code="$1"; shift
  say ""
  say "!!! STOP (exit $code): $*"
  {
    echo "$TASK_ID — STOP REPORT"
    echo "Generated (UTC): $(date -u +%Y-%m-%dT%H:%M:%SZ)"
    echo "Exit code       : $code"
    echo "Reason          : $*"
    echo "Source repo     : ${REPO:-<unset>}"
    echo "Output dir      : ${OUTDIR:-<unset>}"
    echo "Baseline overridden (selftest): $OVERRIDDEN"
    echo ""
    echo "No transfer artifact is produced by this run."
    echo "No history object was modified. No remote write operation was performed."
    echo "Raw log: ${RAW_LOG:-<unset>}"
    echo ""
    echo "Required action: report to Human / Engineering Brain. Do NOT substitute a"
    echo "new HEAD, do NOT add unapproved refs, do NOT rewrite history."
  } >"${OUTDIR:-.}/$STOP_NAME" 2>/dev/null || true
  exit "$code"
}

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | awk '{print $1}'
  elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | awk '{print $1}'
  else echo "UNAVAILABLE"; fi
}

# Baseline constants. Overridable ONLY under WF5_SELFTEST=1 (logic validation).
apply_override() { # apply_override <ENV_NAME> <VAR_NAME>
  local envname="$1" varname="$2" v="${!1:-}"
  [ -n "$v" ] || return 0
  [ "$SELFTEST" = "1" ] || die 2 "baseline override $envname is only permitted with WF5_SELFTEST=1"
  OVERRIDDEN=1
  printf -v "$varname" '%s' "$v"
}

# Baseline defaults. Overrides are applied later (after RAW_LOG exists) so that a
# refused override can be reported through the normal STOP path.
EXP_MAIN="ed637c00109c206803b13dba512c190bf22c820f"
EXP_FIX05="57e070cac766a24ba446337b7a143b416c5493cf"
EXP_REVIEW004="5d8500a846a11ff5f0f14341078f20de12b35a59"
EXP_AGY003="ff7b5acbab0dd1af17084ab48eab2997fbc1b578"
EXP_DESIGN001="eea671532ba64adf5fe6dd51ccebdc83ed416d4d"
EXP_FIX04="87b94eff015c24b626a8ef51102901607fc1d9a2"
EXP_BRIDGE_FIX02="b8dbdf258557c71550dcb134600471b98c91dd7a"
EXP_FIX05_TREE="15289fdcbf13d9b49a15bc7b1608c6090ffb25ea"
EXP_DESIGN_TREE="ae6d41984948f3e33d516c38cdba73dbf462fe4f"
EXP_CONTRACT_BLOB="7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8"

# Required Reading from the original MiniMax task book (section 2).
# Format: label | extended-regex matched against full path. Label contains no '|'.
REQ_ITEMS=(
  "AGENTS.md|(^|/)AGENTS\\.md$"
  "README.md|(^|/)README\\.md$"
  "HANDOFF.md|(^|/)HANDOFF\\.md$"
  "docs/v5/shared-contract.md|^docs/v5/shared-contract\\.md$"
  "docs/v5/architecture.md|^docs/v5/architecture\\.md$"
  "docs/v5/roadmap.md|^docs/v5/roadmap\\.md$"
  "D03-evidence-lifecycle-design.md|(^|/)D03-evidence-lifecycle-design\\.md$"
  "D05-control-linearization-design.md|(^|/)D05-control-linearization-design\\.md$"
  "D07-core-design-candidate.md|(^|/)D07-core-design-candidate\\.md$"
  "D09-design-tradeoffs-and-counterexamples.md|(^|/)D09-design-tradeoffs-and-counterexamples\\.md$"
  "D10-independent-review-handoff.md|(^|/)D10-independent-review-handoff\\.md$"
  "FIX05 D02 evidence-disposition design|(^|/)D02[^/]*\\.md$"
  "FIX05 mock.py|(^|/)mock\\.py$"
  "FIX05 atomic_state.py|(^|/)atomic_state\\.py$"
)

# --------------------------------------------------------------- args/env ----
[ "$#" -eq 2 ] || { echo "usage: $0 <path-to-authenticated-clone> <output-dir>" >&2; exit 2; }
REPO="$1"
OUTDIR="$2"
mkdir -p "$OUTDIR"
OUTDIR="$(cd "$OUTDIR" && pwd)"
RAW_LOG="$OUTDIR/raw/wf5-input-001-raw.log"
mkdir -p "$OUTDIR/raw"
: >"$RAW_LOG"
WORK="$OUTDIR/raw/work"
mkdir -p "$WORK"

START_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
say "=== $TASK_ID / target $TARGET_TASK ==="
say "start(UTC): $START_UTC"
say "repo      : $REPO"
say "outdir    : $OUTDIR"
say "git       : $(git --version)"
say "selftest  : $SELFTEST"
say "override  : $OVERRIDDEN"

git -C "$REPO" rev-parse --git-dir >/dev/null 2>&1 || die 2 "not a git repository: $REPO"
[ "$(git -C "$REPO" rev-parse --is-shallow-repository)" = "false" ] \
  || die 2 "repository is a shallow clone; shallow snapshots lack required parents"

ORIGIN_URL="$(git -C "$REPO" remote get-url origin 2>/dev/null || echo NONE)"
say "origin    : $ORIGIN_URL"
case "$ORIGIN_URL" in
  *"$EXPECTED_REPO"*) say "repo identity: MATCH ($EXPECTED_REPO)" ;;
  *) die 2 "origin does not match $EXPECTED_REPO (got: $ORIGIN_URL)" ;;
esac
OBJ_FORMAT="$(git -C "$REPO" rev-parse --show-object-format 2>/dev/null || echo unknown)"
say "object format: $OBJ_FORMAT"

# --- baseline override application (selftest only) + derived ref table ---
apply_override WF5_EXPECT_MAIN         EXP_MAIN
apply_override WF5_EXPECT_FIX05        EXP_FIX05
apply_override WF5_EXPECT_REVIEW004    EXP_REVIEW004
apply_override WF5_EXPECT_AGY003       EXP_AGY003
apply_override WF5_EXPECT_DESIGN001    EXP_DESIGN001
apply_override WF5_EXPECT_FIX04        EXP_FIX04
apply_override WF5_EXPECT_BRIDGE_FIX02 EXP_BRIDGE_FIX02
apply_override WF5_EXPECT_FIX05_TREE   EXP_FIX05_TREE
apply_override WF5_EXPECT_DESIGN_TREE  EXP_DESIGN_TREE
apply_override WF5_EXPECT_CONTRACT_BLOB EXP_CONTRACT_BLOB
[ "$OVERRIDDEN" = "0" ] || say "baseline override: ACTIVE (selftest only)"

BRANCHES=(
  "main|$EXP_MAIN"
  "fix/wf5-core-g0-003-a-fix05|$EXP_FIX05"
  "review/wf5-core-g0-003-a-review-004|$EXP_REVIEW004"
  "review/wf5-bridge-b2-integration-agy-003|$EXP_AGY003"
  "research/wf5-g0-004-p2-design-001|$EXP_DESIGN001"
)

# =========================================================== STEP 1: drift ===
say ""
say "--- STEP 1: fixed branch verification (no HEAD substitution) ---"
RESOLVED_REFS=()
RESOLVED_SHAS=()
DRIFT=0
for entry in "${BRANCHES[@]}"; do
  branch="${entry%%|*}"; expected="${entry##*|}"
  full=""
  for cand in "refs/heads/$branch" "refs/remotes/origin/$branch"; do
    if git -C "$REPO" rev-parse --verify --quiet "$cand" >/dev/null 2>&1; then full="$cand"; break; fi
  done
  if [ -z "$full" ]; then
    if [ "${FETCH:-0}" = "1" ]; then
      say "  fetch: $branch"
      git -C "$REPO" fetch --no-tags origin "+refs/heads/$branch:refs/remotes/origin/$branch" >>"$RAW_LOG" 2>&1 \
        || die 2 "fetch failed for $branch"
      full="refs/remotes/origin/$branch"
    else
      die 3 "fixed branch not present locally: $branch (re-run with FETCH=1 if intended)"
    fi
  fi
  actual="$(git -C "$REPO" rev-parse --verify "$full")"
  if [ "$actual" = "$expected" ]; then
    say "  OK    $branch -> $actual"
  else
    say "  DRIFT $branch"
    say "        expected: $expected"
    say "        actual  : $actual"
    DRIFT=1
  fi
  RESOLVED_REFS+=("$full")
  RESOLVED_SHAS+=("$actual")
done
[ "$DRIFT" = "0" ] || die 3 "fixed branch drift detected; a new HEAD must NOT be substituted"

# ==================================================== STEP 2: reachability ===
say ""
say "--- STEP 2: FIX04 / Bridge FIX02 reachability from selected refs ---"
REACH_REPORT=""
for pair in "Core FIX04|$EXP_FIX04" "Bridge Integration FIX02|$EXP_BRIDGE_FIX02"; do
  label="${pair%%|*}"; sha="${pair##*|}"
  git -C "$REPO" cat-file -e "${sha}^{commit}" 2>/dev/null \
    || die 4 "$label ($sha) not present in the local object store"
  holders=()
  for ref in "${RESOLVED_REFS[@]}"; do
    if git -C "$REPO" merge-base --is-ancestor "$sha" "$ref" 2>/dev/null; then holders+=("$ref"); fi
  done
  if [ "${#holders[@]}" -eq 0 ]; then
    say "  UNREACHABLE $label $sha"
    die 4 "$label ($sha) is not reachable from any selected ref; adding an unapproved ref is not permitted"
  fi
  say "  OK    $label $sha reachable from: ${holders[*]}"
  REACH_REPORT+="$label|$sha|${holders[*]}"$'\n'
done

# ==================================================== STEP 3: secret scan ===
say ""
say "--- STEP 3: suspected-secret / data-eligibility scan (read-only) ---"
PATTERNS_CS="$WORK/secret-patterns-cs.txt"
PATTERNS_CI="$WORK/secret-patterns-ci.txt"
# Case-sensitive patterns (each paired with a known-positive sample for self-check).
CS_PATTERNS=(
  'ghp_[A-Za-z0-9]{20,}'
  'github_pat_[A-Za-z0-9_]{20,}'
  'gho_[A-Za-z0-9]{20,}'
  'ghs_[A-Za-z0-9]{20,}'
  'ghu_[A-Za-z0-9]{20,}'
  '-----BEGIN (RSA |EC |DSA |OPENSSH |PGP )?PRIVATE KEY-----'
  'AKIA[0-9A-Z]{16}'
  'xox[baprs]-[A-Za-z0-9-]{10,}'
  'sk-[A-Za-z0-9]{20,}'
)
CS_POSITIVES=(
  'ghp_abcdefghijklmnopqrstuvwxyz012345'
  'github_pat_11ABCDEFG0abcdefghijklmnop'
  'gho_abcdefghijklmnopqrstuvwxyz012345'
  'ghs_abcdefghijklmnopqrstuvwxyz012345'
  'ghu_abcdefghijklmnopqrstuvwxyz012345'
  '-----BEGIN RSA PRIVATE KEY-----'
  'AKIAIOSFODNN7EXAMPLE'
  'xoxb-1234567890-abcdefghij'
  'sk-abcdefghijklmnopqrstuvwxyz0123'
)
# Case-insensitive patterns. NOTE: grep -E does NOT support "(?i)"; an inline
# flag would make grep exit 2, which must never be read as "no secret found".
CI_PATTERNS=(
  '(api[_-]?key|secret[_-]?key|access[_-]?token|auth[_-]?token|passwd|password)[[:space:]]*[:=][[:space:]]*[^[:space:]]{12,}'
)
CI_POSITIVES=(
  'api_key = "abcdefghijklmnop"'
)
printf '%s\n' "${CS_PATTERNS[@]}" >"$PATTERNS_CS"
printf '%s\n' "${CI_PATTERNS[@]}" >"$PATTERNS_CI"

CS_COUNT="${#CS_PATTERNS[@]}"; CI_COUNT="${#CI_PATTERNS[@]}"
[ "$CS_COUNT" -eq "${#CS_POSITIVES[@]}" ] || die 2 "CS pattern/positive sample count mismatch"
[ "$CI_COUNT" -eq "${#CI_POSITIVES[@]}" ] || die 2 "CI pattern/positive sample count mismatch"
i=0
for p in "${CS_PATTERNS[@]}"; do
  if ! printf '%s\n' "${CS_POSITIVES[$i]}" | LC_ALL=C grep -a -q -E -e "$p"; then
    die 2 "secret pattern self-check FAILED (case-sensitive #$i): $p"
  fi
  i=$((i+1))
done
i=0
for p in "${CI_PATTERNS[@]}"; do
  if ! printf '%s\n' "${CI_POSITIVES[$i]}" | LC_ALL=C grep -a -q -i -E -e "$p"; then
    die 2 "secret pattern self-check FAILED (case-insensitive #$i): $p"
  fi
  i=$((i+1))
done
say "  secret pattern self-check: $CS_COUNT case-sensitive + $CI_COUNT case-insensitive patterns validated"

git -C "$REPO" rev-list --objects "${RESOLVED_REFS[@]}" >"$WORK/objects.txt"
awk '{print $1}' "$WORK/objects.txt" | sort -u >"$WORK/oids.txt"
git -C "$REPO" cat-file --batch-check='%(objectname) %(objecttype) %(objectsize)' \
  <"$WORK/oids.txt" >"$WORK/types.txt"
awk '{oid=$1; $1=""; sub(/^ /,""); if (oid!="") print oid"\t"$0}' "$WORK/objects.txt" \
  | sort -u -k1,1 >"$WORK/oidpath.txt"

SCANNED=0; SKIPPED_BIG=0; SKIPPED_NONBLOB=0
: >"$WORK/secret-hits.txt"
: >"$WORK/grep.err"
while IFS=' ' read -r oid otype osize; do
  [ -n "${oid:-}" ] || continue
  if [ "$otype" != "blob" ]; then SKIPPED_NONBLOB=$((SKIPPED_NONBLOB+1)); continue; fi
  if [ "$osize" -gt "$MAX_SCAN_BYTES" ]; then SKIPPED_BIG=$((SKIPPED_BIG+1)); continue; fi
  if ! git -C "$REPO" cat-file blob "$oid" >"$WORK/blob.tmp" 2>/dev/null; then
    die 2 "cannot read blob $oid during secret scan"
  fi
  path="$(awk -F'\t' -v o="$oid" '$1==o{print $2; exit}' "$WORK/oidpath.txt")"
  set +e
  LC_ALL=C grep -a -n -E -f "$PATTERNS_CS" "$WORK/blob.tmp" >"$WORK/hit.tmp" 2>>"$WORK/grep.err"; rc1=$?
  LC_ALL=C grep -a -n -i -E -f "$PATTERNS_CI" "$WORK/blob.tmp" >>"$WORK/hit.tmp" 2>>"$WORK/grep.err"; rc2=$?
  set -e
  if [ "$rc1" -gt 1 ] || [ "$rc2" -gt 1 ]; then
    die 2 "secret scan grep error (rc=$rc1/$rc2); an error must never be treated as 'no secret'"
  fi
  if [ "$rc1" -eq 0 ] || [ "$rc2" -eq 0 ]; then
    {
      echo "OBJECT $oid  PATH ${path:-<unknown>}  SIZE $osize"
      sed -E 's/([A-Za-z0-9_\/-]{4})[A-Za-z0-9_\/-]{8,}/\1***REDACTED***/g' "$WORK/hit.tmp" \
        | sed -E 's/^/    /'
    } >>"$WORK/secret-hits.txt"
  fi
  SCANNED=$((SCANNED+1))
  if [ $((SCANNED % 1000)) -eq 0 ]; then say "  scanned blobs: $SCANNED"; fi
done <"$WORK/types.txt"

say "  blobs scanned          : $SCANNED"
say "  blobs skipped (>5 MiB) : $SKIPPED_BIG"
say "  non-blob objects       : $SKIPPED_NONBLOB"
HITS="$(wc -l <"$WORK/secret-hits.txt" | tr -d ' ')"
if [ "$HITS" -gt 0 ]; then
  say "  SUSPECTED SECRETS: $HITS hit line(s) — values redacted in raw/work/secret-hits.txt"
  die 5 "suspected secret / data-eligibility problem in selected reachable history; history must NOT be modified"
fi
say "  no suspected secret pattern matched"

# ================================================= STEP 4: bundle creation ===
say ""
say "--- STEP 4: bundle creation (selected refs only, full history) ---"
BUNDLE="$OUTDIR/$BUNDLE_NAME"
rm -f "$BUNDLE"
git -C "$REPO" bundle create "$BUNDLE" "${RESOLVED_REFS[@]}" >>"$RAW_LOG" 2>&1 \
  || die 6 "git bundle create failed"
[ -s "$BUNDLE" ] || die 6 "bundle file missing or empty"

git -C "$REPO" bundle list-heads "$BUNDLE" >"$WORK/bundle-heads.txt" 2>>"$RAW_LOG" \
  || die 6 "git bundle list-heads failed"
BUNDLE_REF_COUNT="$(wc -l <"$WORK/bundle-heads.txt" | tr -d ' ')"
say "  refs in bundle: $BUNDLE_REF_COUNT"
[ "$BUNDLE_REF_COUNT" -eq "${#RESOLVED_REFS[@]}" ] \
  || die 6 "bundle contains $BUNDLE_REF_COUNT refs, expected ${#RESOLVED_REFS[@]}"
while IFS=' ' read -r sha ref; do
  [ -n "${sha:-}" ] || continue
  say "    $ref -> $sha"
done <"$WORK/bundle-heads.txt"

BUNDLE_SHA256="$(sha256_of "$BUNDLE")"
BUNDLE_BYTES="$(wc -c <"$BUNDLE" | tr -d ' ')"
say "  bundle sha256: $BUNDLE_SHA256"
say "  bundle bytes : $BUNDLE_BYTES"

# =========================================== STEP 5: independent verify ====
say ""
say "--- STEP 5: independent verification in a fresh offline temp repo ---"
VROOT="$OUTDIR/raw/verify-tmp.$$"
mkdir -p "$VROOT"
V="$VROOT/verify"
git init --quiet "$V" >>"$RAW_LOG" 2>&1 || die 7 "cannot init verification repo"
# Offline posture: no remotes, no system/global config, no hooks, no credential use.
git -C "$V" config --local core.hooksPath /dev/null
export GIT_CONFIG_NOSYSTEM=1
export GIT_TERMINAL_PROMPT=0
export GIT_ALLOW_PROTOCOL=file

BUNDLE_VERIFY_OUT="$WORK/bundle-verify.txt"
set +e
git -C "$V" bundle verify "$BUNDLE" >"$BUNDLE_VERIFY_OUT" 2>&1
BUNDLE_VERIFY_RC=$?
set -e
say "  git bundle verify exit=$BUNDLE_VERIFY_RC"
sed 's/^/    /' "$BUNDLE_VERIFY_OUT" >>"$RAW_LOG"
[ "$BUNDLE_VERIFY_RC" -eq 0 ] || die 7 "git bundle verify failed"

RESTORE_OK=1
while IFS=' ' read -r sha ref; do
  [ -n "${sha:-}" ] || continue
  target="refs/wf5-verify/$ref"
  if git -C "$V" fetch --no-tags "$BUNDLE" "$ref:$target" >>"$RAW_LOG" 2>&1; then
    got="$(git -C "$V" rev-parse --verify "$target" 2>/dev/null || echo MISSING)"
    if [ "$got" = "$sha" ]; then
      say "    restored $ref -> $got"
    else
      RESTORE_OK=0; say "    RESTORE MISMATCH $ref: $got != $sha"
    fi
  else
    RESTORE_OK=0; say "    RESTORE FAILED $ref"
  fi
done <"$WORK/bundle-heads.txt"
[ "$RESTORE_OK" = "1" ] || die 7 "offline restore of selected refs failed"
say "  offline restore: all selected refs restored at expected SHAs"

FSCK_OUT="$WORK/fsck.txt"
set +e
git -C "$V" fsck --full --no-progress >"$FSCK_OUT" 2>&1
FSCK_RC=$?
set -e
say "  git fsck --full exit=$FSCK_RC"
sed 's/^/    /' "$FSCK_OUT" >>"$RAW_LOG"
[ "$FSCK_RC" -eq 0 ] || die 7 "git fsck --full reported problems"

say ""
say "  fixed object type verification (restored offline repo):"
OBJTYPE_REPORT=""
OBJTYPE_FAIL=0
check_type() { # check_type <sha> <expected-type> <label>
  local sha="$1" want="$2" label="$3" got
  got="$(git -C "$V" cat-file -t "$sha" 2>/dev/null || echo MISSING)"
  if [ "$got" = "$want" ]; then
    say "    OK    $label $sha type=$got"
  else
    say "    FAIL  $label $sha type=$got (expected $want)"
    OBJTYPE_FAIL=1
  fi
  OBJTYPE_REPORT+="$label|$sha|$got|$want"$'\n'
}
check_type "$EXP_MAIN"         commit "Formal Main"
check_type "$EXP_FIX05"        commit "Core FIX05"
check_type "$EXP_REVIEW004"    commit "Core REVIEW-004"
check_type "$EXP_AGY003"       commit "Bridge Independent AGY-003"
check_type "$EXP_DESIGN001"    commit "G0-004-P2 DESIGN-001"
check_type "$EXP_FIX04"        commit "Core FIX04"
check_type "$EXP_BRIDGE_FIX02" commit "Bridge Integration FIX02"
check_type "$EXP_FIX05_TREE"   tree   "Core FIX05 Tree"
check_type "$EXP_DESIGN_TREE"  tree   "Design Tree"
check_type "$EXP_CONTRACT_BLOB" blob  "Shared Contract Blob"
[ "$OBJTYPE_FAIL" = "0" ] || die 7 "fixed object type verification failed"

say ""
say "  tree / blob binding verification:"
TREE_FIX05_ACTUAL="$(git -C "$V" rev-parse "${EXP_FIX05}^{tree}")"
TREE_DESIGN_ACTUAL="$(git -C "$V" rev-parse "${EXP_DESIGN001}^{tree}")"
say "    FIX05^{tree}     = $TREE_FIX05_ACTUAL (expected $EXP_FIX05_TREE)"
say "    DESIGN001^{tree} = $TREE_DESIGN_ACTUAL (expected $EXP_DESIGN_TREE)"
[ "$TREE_FIX05_ACTUAL" = "$EXP_FIX05_TREE" ]   || die 7 "FIX05 tree mismatch"
[ "$TREE_DESIGN_ACTUAL" = "$EXP_DESIGN_TREE" ] || die 7 "DESIGN-001 tree mismatch"

CONTRACT_PATH=""
if git -C "$V" cat-file -e "${EXP_MAIN}:docs/v5/shared-contract.md" 2>/dev/null; then
  b="$(git -C "$V" rev-parse "${EXP_MAIN}:docs/v5/shared-contract.md")"
  say "    ${EXP_MAIN}:docs/v5/shared-contract.md = $b"
  [ "$b" = "$EXP_CONTRACT_BLOB" ] && CONTRACT_PATH="docs/v5/shared-contract.md"
fi
if [ -z "$CONTRACT_PATH" ]; then
  found="$(git -C "$V" ls-tree -r "$EXP_MAIN" \
    | awk -v b="$EXP_CONTRACT_BLOB" '$3==b{ $1=""; $2=""; $3=""; sub(/^[ \t]+/,""); print; exit }')"
  say "    blob $EXP_CONTRACT_BLOB located at Formal Main path: ${found:-NOT FOUND}"
  [ -n "$found" ] || die 7 "Shared Contract blob not found in the Formal Main tree"
  CONTRACT_PATH="$found"
  [ "$(git -C "$V" rev-parse "${EXP_MAIN}:${found}")" = "$EXP_CONTRACT_BLOB" ] \
    || die 7 "Shared Contract blob binding mismatch"
fi
say "    Shared Contract blob bound to: $CONTRACT_PATH"

say ""
say "  parent relationships:"
PARENT_REPORT=""
for pair in "Formal Main|$EXP_MAIN" "Core FIX04|$EXP_FIX04" "Core REVIEW-004|$EXP_REVIEW004" \
            "Core FIX05|$EXP_FIX05" "Bridge Integration FIX02|$EXP_BRIDGE_FIX02" \
            "Bridge Independent AGY-003|$EXP_AGY003" "G0-004-P2 DESIGN-001|$EXP_DESIGN001"; do
  label="${pair%%|*}"; sha="${pair##*|}"
  parents="$(git -C "$V" rev-list --parents -n 1 "$sha" | awk '{ $1=""; sub(/^ /,""); print }')"
  say "    $label $sha parents: ${parents:-<none>}"
  PARENT_REPORT+="$label|$sha|${parents:-<none>}"$'\n'
done
DESIGN_PARENTS="$(git -C "$V" rev-list --parents -n 1 "$EXP_DESIGN001" | awk '{ $1=""; sub(/^ /,""); print }')"
case " $DESIGN_PARENTS " in
  *" $EXP_MAIN "*) say "    DESIGN-001 direct parent includes Formal Main: OK" ;;
  *) die 7 "DESIGN-001 direct parent is not Formal Main ($EXP_MAIN); actual: ${DESIGN_PARENTS:-<none>}" ;;
esac

say ""
say "  ancestry matrix (informational; order: Main, FIX04, REVIEW-004, FIX05, BridgeFIX02, AGY-003, DESIGN-001):"
ANCESTRY_REPORT=""
ALL_FIXED=("$EXP_MAIN" "$EXP_FIX04" "$EXP_REVIEW004" "$EXP_FIX05" "$EXP_BRIDGE_FIX02" "$EXP_AGY003" "$EXP_DESIGN001")
for a in "${ALL_FIXED[@]}"; do
  row=""
  for b in "${ALL_FIXED[@]}"; do
    if [ "$a" = "$b" ]; then row+=" -"
    elif git -C "$V" merge-base --is-ancestor "$a" "$b" 2>/dev/null; then row+=" Y"
    else row+=" ."; fi
  done
  say "    ${a:0:12} |$row"
  ANCESTRY_REPORT+="${a:0:12} |$row"$'\n'
done

# ======================================= STEP 6: required reading + evidence ==
say ""
say "--- STEP 6: Required Reading readability + FIX05 / DESIGN-001 evidence ---"
CANDIDATE_COMMITS=("Formal Main|$EXP_MAIN" "Core FIX05|$EXP_FIX05" "Core REVIEW-004|$EXP_REVIEW004" \
                   "Bridge Independent AGY-003|$EXP_AGY003" "G0-004-P2 DESIGN-001|$EXP_DESIGN001")
declare -A TREE_CACHE=()
for cc in "${CANDIDATE_COMMITS[@]}"; do
  csha="${cc##*|}"
  git -C "$V" ls-tree -r --name-only "$csha" >"$WORK/tree-${csha}.txt"
  TREE_CACHE["$csha"]="$WORK/tree-${csha}.txt"
done

REQ_RAW="$WORK/req-raw.txt"
: >"$REQ_RAW"
REQ_FAIL=0
for item in "${REQ_ITEMS[@]}"; do
  label="${item%%|*}"; rx="${item#*|}"
  found=0
  for cc in "${CANDIDATE_COMMITS[@]}"; do
    clabel="${cc%%|*}"; csha="${cc##*|}"
    while read -r p; do
      [ -n "$p" ] || continue
      found=1
      blob="$(git -C "$V" rev-parse "${csha}:${p}" 2>/dev/null || echo ERR)"
      size="$(git -C "$V" cat-file -s "$blob" 2>/dev/null || echo 0)"
      if [ "$blob" = "ERR" ] || [ "$size" = "0" ]; then
        say "  UNREADABLE $label  $clabel:$p"
        REQ_FAIL=1
        continue
      fi
      content_sha="$(git -C "$V" cat-file blob "$blob" | sha256_of /dev/stdin)"
      printf '%s|%s|%s|%s|%s|%s|%s\n' "$label" "$p" "$blob" "$size" "$content_sha" "$clabel" "$csha" \
        >>"$REQ_RAW"
    done < <(grep -E "$rx" "${TREE_CACHE[$csha]}" || true)
  done
  if [ "$found" = "0" ]; then
    say "  MISSING   $label"
    REQ_FAIL=1
  fi
done
[ "$REQ_FAIL" = "0" ] || die 8 "Required Reading missing or unreadable"

# Group by (label, path, blob, size, content sha256). A label is only AMBIGUOUS when
# it resolves to more than one distinct PATH; identical path+blob across several
# commits is normal and must not be reported as ambiguity. Same path with differing
# blobs across refs is reported as CONTENT_DIVERGES, which is a real finding.
REQ_REPORT="$(awk -F'|' '
{
  key=$1"|"$2"|"$3"|"$4"|"$5;
  if(!(key in seen)){ seen[key]=1; order[++n]=key; }
  commits[key]=commits[key]", "$6"@"$7;
}
END{
  for(k in seen){
    split(k,f,"|"); L=f[1]; P=f[2]; B=f[3];
    if(!((L SUBSEP P) in lp)){ lp[L SUBSEP P]=1; npath[L]++; }
    if(!((L SUBSEP B) in lb)){ lb[L SUBSEP B]=1; nblob[L]++; }
  }
  for(i=1;i<=n;i++){
    split(order[i],f,"|"); L=f[1]; P=f[2]; B=f[3]; S=f[4]; H=f[5];
    st="OK";
    if(npath[L]>1) st="AMBIGUOUS_PATHS(" npath[L] " distinct paths)";
    else if(nblob[L]>1) st="CONTENT_DIVERGES(" nblob[L] " distinct blobs)";
    c=substr(commits[order[i]],3);
    print L"|"P"|"B"|"S"|"st"|sha256="H"|commits="c;
  }
}' "$REQ_RAW")"

REQ_ROW_COUNT="$(printf '%s\n' "$REQ_REPORT" | grep -c . || true)"
say "  required-reading entries (distinct label/path/blob): $REQ_ROW_COUNT"
printf '%s\n' "$REQ_REPORT" | awk -F'|' '{ print "    " $1 "  " $2 "  blob=" $3 "  size=" $4 "  " $5 }' \
  | tee -a "$RAW_LOG" >/dev/null
printf '%s\n' "$REQ_REPORT" | awk -F'|' '$5!="OK"{ print "  NOTE  " $1 "  " $2 "  -> " $5 }' \
  | tee -a "$RAW_LOG" || true

say ""
say "  FIX05 source / DESIGN-001 evidence completeness:"
EV_REPORT=""
EV_FAIL=0
FIX05_PROTO_COUNT="$(git -C "$V" ls-tree -r --name-only "$EXP_FIX05" \
  | grep -c '^prototypes/g0-003-atomic-state-mock/' || true)"
say "    FIX05 prototypes/g0-003-atomic-state-mock/ files: $FIX05_PROTO_COUNT"
[ "$FIX05_PROTO_COUNT" -gt 0 ] || { EV_FAIL=1; say "    FAIL: FIX05 mock prototype directory missing"; }
EV_REPORT+="FIX05 prototype files|$FIX05_PROTO_COUNT"$'\n'

DESIGN_EV_COUNT="$(git -C "$V" ls-tree -r --name-only "$EXP_DESIGN001" \
  | grep -c '^evidence/wf5-joint/g0-004-p2-design-001/' || true)"
say "    DESIGN-001 evidence/wf5-joint/g0-004-p2-design-001/ files: $DESIGN_EV_COUNT"
[ "$DESIGN_EV_COUNT" -gt 0 ] || { EV_FAIL=1; say "    FAIL: DESIGN-001 evidence directory missing"; }
EV_REPORT+="DESIGN-001 evidence files|$DESIGN_EV_COUNT"$'\n'

git -C "$V" ls-tree -r --name-only "$EXP_FIX05" \
  | grep '^prototypes/g0-003-atomic-state-mock/' | sed 's/^/      /' >>"$RAW_LOG" || true
git -C "$V" ls-tree -r --name-only "$EXP_DESIGN001" \
  | grep '^evidence/wf5-joint/g0-004-p2-design-001/' | sed 's/^/      /' >>"$RAW_LOG" || true
[ "$EV_FAIL" = "0" ] || die 8 "FIX05 source or DESIGN-001 evidence incomplete"

say ""
say "  REVIEW-005 status (report only; NOT exported; baseline unchanged):"
REVIEW005_REFS="$(git -C "$REPO" for-each-ref --format='%(refname) %(objectname)' \
  | grep -i 'review-005' || true)"
if [ -n "$REVIEW005_REFS" ]; then
  say "    refs matching review-005:"
  printf '%s\n' "$REVIEW005_REFS" | sed 's/^/      /' | tee -a "$RAW_LOG" >/dev/null
else
  say "    no local ref matching review-005"
fi

# ============================================== STEP 7: manifest + status ===
say ""
say "--- STEP 7: manifest ---"
MANIFEST="$OUTDIR/$MANIFEST_NAME"
END_UTC="$(date -u +%Y-%m-%dT%H:%M:%SZ)"
{
  echo "=============================================================================="
  echo "$TASK_ID — MANIFEST"
  echo "Purpose        : MiniMax Engineering Input Transfer"
  echo "Target task    : $TARGET_TASK"
  echo "Generated (UTC): $END_UTC"
  echo "Start (UTC)    : $START_UTC"
  echo "Source repo    : $ORIGIN_URL"
  echo "Object format  : $OBJ_FORMAT"
  echo "git version    : $(git --version)"
  if [ "$SELFTEST" = "1" ] || [ "$OVERRIDDEN" = "1" ]; then
    echo ""
    echo "*** SELFTEST / NOT A VALID TRANSFER ARTIFACT ***"
    echo "*** baseline SHAs were overridden via WF5_EXPECT_* ***"
  fi
  echo "=============================================================================="
  echo ""
  echo "## 1. Bundle"
  echo "file   : $BUNDLE_NAME"
  echo "sha256 : $BUNDLE_SHA256"
  echo "bytes  : $BUNDLE_BYTES"
  echo "refs   : $BUNDLE_REF_COUNT (selected refs only; no tags, no unrelated branches)"
  echo ""
  echo "## 2. Exported refs (ref -> commit)"
  while IFS=' ' read -r sha ref; do
    [ -n "${sha:-}" ] || continue
    echo "$ref -> $sha"
  done <"$WORK/bundle-heads.txt"
  echo ""
  echo "## 3. Fixed objects (label | sha | actual type | expected type)"
  printf '%s' "$OBJTYPE_REPORT"
  echo ""
  echo "## 4. Tree / blob binding"
  echo "Core FIX05 Tree expected : $EXP_FIX05_TREE"
  echo "Core FIX05 Tree actual   : $TREE_FIX05_ACTUAL"
  echo "Design Tree expected     : $EXP_DESIGN_TREE"
  echo "Design Tree actual       : $TREE_DESIGN_ACTUAL"
  echo "Shared Contract blob     : $EXP_CONTRACT_BLOB"
  echo "Shared Contract path     : $CONTRACT_PATH (at Formal Main $EXP_MAIN)"
  echo ""
  echo "## 5. Parent relationships (label | sha | parents)"
  printf '%s' "$PARENT_REPORT"
  echo ""
  echo "## 6. Reachability of non-branch fixed commits (label | sha | reachable from)"
  printf '%s' "$REACH_REPORT"
  echo ""
  echo "## 7. Ancestry matrix (rows/cols: Main, FIX04, REVIEW-004, FIX05, BridgeFIX02, AGY-003, DESIGN-001)"
  printf '%s' "$ANCESTRY_REPORT"
  echo ""
  echo "## 8. Required Reading (label | path | blob | size | status | content sha256 | commits containing it)"
  printf '%s' "$REQ_REPORT"
  echo ""
  echo "## 9. FIX05 source / DESIGN-001 evidence completeness"
  printf '%s' "$EV_REPORT"
  echo ""
  echo "## 10. git bundle verify (actual)"
  echo "exit code: $BUNDLE_VERIFY_RC"
  cat "$BUNDLE_VERIFY_OUT"
  echo ""
  echo "## 11. git fsck --full (actual)"
  echo "exit code: $FSCK_RC"
  cat "$FSCK_OUT"
  echo ""
  echo "## 12. Offline restore result"
  echo "verification repo : fresh git init, no remotes, GIT_CONFIG_NOSYSTEM=1, GIT_ALLOW_PROTOCOL=file"
  echo "restored refs     : all $BUNDLE_REF_COUNT selected refs restored at expected SHAs"
  echo "restore namespace : refs/wf5-verify/<original ref>"
  echo ""
  echo "## 13. Secret / data-eligibility scan"
  echo "blobs scanned          : $SCANNED"
  echo "blobs skipped (>5 MiB) : $SKIPPED_BIG"
  echo "non-blob objects       : $SKIPPED_NONBLOB"
  echo "suspected secret hits  : $HITS"
  echo "scan method            : pattern-based grep over every reachable blob of the selected refs"
  echo "patterns               : $CS_COUNT case-sensitive + $CI_COUNT case-insensitive, each self-checked"
  echo "pattern files          : raw/work/secret-patterns-cs.txt, raw/work/secret-patterns-ci.txt"
  echo "grep error policy      : grep exit >= 2 is a hard STOP, never 'no secret found'"
  echo "history modified       : NO"
  echo ""
  echo "## 14. REVIEW-005 current actual status"
  echo "task-book stated status : AUTHORIZED / RESULT NOT YET VERIFIED"
  if [ -n "$REVIEW005_REFS" ]; then
    echo "local refs matching review-005 (reported only, NOT exported, baseline unchanged):"
    printf '%s\n' "$REVIEW005_REFS" | sed 's/^/  /'
  else
    echo "local refs matching review-005: none found"
  fi
  echo ""
  echo "## 15. Data disclosure scope"
  echo "INCLUDED : full reachable history of the five selected refs only"
  echo "           (main, fix/wf5-core-g0-003-a-fix05, review/wf5-core-g0-003-a-review-004,"
  echo "            review/wf5-bridge-b2-integration-agy-003, research/wf5-g0-004-p2-design-001)"
  echo "EXCLUDED : all other branches, all tags, uncommitted worktree, local git config,"
  echo "           credentials/PAT, environment variables, hooks, session logs,"
  echo "           other tasks' private run state, any REVIEW-005 artifact"
  echo ""
  echo "## 16. Residual limitations"
  echo "1. Secret scan is pattern-based and best-effort; blobs larger than $MAX_SCAN_BYTES bytes"
  echo "   were not scanned ($SKIPPED_BIG blob(s))."
  echo "2. Full reachable history of 'main' is included by design (no shallow clone), so"
  echo "   historical files unrelated to WF5 are present in the bundle."
  echo "3. 'FIX05 D02 evidence-disposition design' is matched by filename pattern. A label"
  echo "   resolving to more than one distinct path is marked AMBIGUOUS_PATHS and needs"
  echo "   Human confirmation; identical path+blob across several refs is not ambiguity."
  echo "   Same path with differing blobs across refs is marked CONTENT_DIVERGES."
  echo "4. Required Reading paths for D03/D05/D07/D09/D10 and the FIX05 D02 design were"
  echo "   resolved by pattern, not from an authoritative path list in the task book."
  echo "5. REVIEW-005 result remains unverified; this input baseline does not cover it."
  echo "6. This snapshot grants NO engineering implementation permission to MiniMax."
  echo ""
  echo "## 17. Stop point"
  if [ "$SELFTEST" = "1" ] || [ "$OVERRIDDEN" = "1" ]; then
    echo "SELFTEST COMPLETE — NOT A TRANSFER ARTIFACT"
  else
    echo "INPUT SNAPSHOT READY FOR HUMAN TRANSFER"
  fi
  echo ""
  echo "## 18. Raw machine evidence"
  echo "raw log       : raw/wf5-input-001-raw.log"
  echo "bundle heads  : raw/work/bundle-heads.txt"
  echo "bundle verify : raw/work/bundle-verify.txt"
  echo "fsck output   : raw/work/fsck.txt"
  echo "secret scan   : raw/work/secret-hits.txt"
} >"$MANIFEST"

say ""
say "manifest : $MANIFEST"
say "bundle   : $BUNDLE"
say "raw log  : $RAW_LOG"
say ""
if [ "$SELFTEST" = "1" ] || [ "$OVERRIDDEN" = "1" ]; then
  say "SELFTEST COMPLETE — NOT A TRANSFER ARTIFACT"
else
  say "INPUT SNAPSHOT READY FOR HUMAN TRANSFER"
fi
say "NOTE: this snapshot grants NO engineering implementation permission to MiniMax."
rm -rf "$VROOT" 2>/dev/null || true
exit 0
