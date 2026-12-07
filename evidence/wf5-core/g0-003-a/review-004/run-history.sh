set -euo pipefail
root=$1
out="$root/checkout/evidence/wf5-core/g0-003-a/review-004"
src=prototypes/g0-003-atomic-state-mock
p="$root/fixed/$src"
mkdir -p "$root/history-state" "$root/history"
export TMPDIR="$root/history-state"
logrun() {
    key=$1
    shift
    printf '%q ' "$@" > "$out/$key.command"
    printf '\n' >> "$out/$key.command"
    local code=0
    timeout 30s "$@" > "$out/$key.stdout" 2> "$out/$key.stderr" || code=$?
    printf '%s\n' "$code" > "$out/$key.exit"
}
historical="$root/reviews/review003/verify_same_core.py"
sha256sum "$historical" | sed 's|.*/reviews/review003/|review003/|' > "$out/review003-source-identity.txt"
PYTHONPATH="$root/old-prototype/$src" logrun review003-on-fix03 python3 -B "$historical"
PYTHONPATH="$p" logrun review003-on-fix04 python3 -B "$historical"
logrun agy001-on-fix04 python3 -B "$out/replay-fixed-source.py" agy001 "$root/reviews/agy001/D04-D07-counterexamples/independent_counterexamples.py" "$p" "$root/history/agy001"
logrun agy002-d05-on-fix04 python3 -B "$out/replay-fixed-source.py" agy002-d05 "$root/reviews/agy002/D05-D07-regression-suite/verify_d05_d07.py" "$p" "$root/history/agy002-d05"
logrun agy002-p03-on-fix04 python3 -B "$out/replay-fixed-source.py" agy002-p03 "$root/reviews/agy002/D09-boundary-characterization/test_agy2_p03_p05.py" "$p" "$root/history/agy002-p03"
cp "$root/history/agy001/D04-D07-counterexamples/counterexamples-results.json" "$out/agy001-replay.json"
cp "$root/history/agy002-d05/d05_d07_results.json" "$out/agy002-d05-replay.json"
cp "$root/history/agy002-p03/p03_p05_results.json" "$out/agy002-p03-replay.json"
for path in "$out"/{review003-on-*,agy00*-on-*}.exit; do printf '%s ' "$(basename "$path")"; cat "$path"; done
