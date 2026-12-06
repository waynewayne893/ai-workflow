#!/usr/bin/env python3
"""Independent verification of original 67 tests (42 B2 + 25 FIX01) & 21 INT-A..U tests."""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
OUT_DIR = Path(__file__).resolve().parents[1]

FIX01_COMMIT = "06eb9ce04e0aac9499aee8243e4235a40f9ec87d"
AGY002_COMMIT = "eac9b7de9497e35da0b24c8c9f00693256d4e5cc"
CANDIDATE_COMMIT = "7dee54ff4b84439b08dc3c89699f862cef24a15c"

TEST_FILES_VS_FIX01 = [
    "experiments/wf5-bridge-b2/test/b2.test.ts",
    "experiments/wf5-bridge-b2/test/fix01.test.ts",
    "experiments/wf5-bridge-b2/test/fixtures.ts",
    "experiments/wf5-bridge-b2/test/restart-child.ts",
]

SRC_FILES_VS_FIX01 = [
    "experiments/wf5-bridge-b2/src/bridge.ts",
    "experiments/wf5-bridge-b2/src/capabilities.ts",
    "experiments/wf5-bridge-b2/src/checkpoint.ts",
    "experiments/wf5-bridge-b2/src/core.ts",
    "experiments/wf5-bridge-b2/src/events.ts",
    "experiments/wf5-bridge-b2/src/interfaces.ts",
    "experiments/wf5-bridge-b2/src/model.ts",
    "experiments/wf5-bridge-b2/src/receipt.ts",
    "experiments/wf5-bridge-b2/src/runtime.ts",
    "experiments/wf5-bridge-b2/src/store.ts",
]


def git_bytes(commit: str, path: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(REPO), "show", f"{commit}:{path}"])


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def semantic_hash(value: object) -> str:
    s = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def parse_tap(tap_text: str) -> tuple[list[tuple[str, int, str]], dict[str, int], dict[str, dict]]:
    directives = [
        (status, int(idx), name)
        for status, idx, name in re.findall(r"^(ok|not ok) (\d+) - (.+)$", tap_text, re.M)
    ]
    summaries = {
        k: int(v)
        for k, v in re.findall(r"^# (tests|suites|pass|fail|cancelled|skipped|todo) (\d+)$", tap_text, re.M)
    }
    cases: dict[str, dict] = {}
    for line in tap_text.splitlines():
        m = re.match(r"^# (B2_RESULT|FIX01_RESULT) (.*)$", line)
        if m:
            obj = json.loads(re.sub(r"\\([\\#])", r"\1", m.group(2)))
            assert obj["name"] not in cases, f"Duplicate case: {obj['name']}"
            cases[obj["name"]] = obj
    return directives, summaries, cases


def main() -> None:
    # 1. Byte-level preservation of FIX01 test & src files
    preserved_files = {}
    for rel in TEST_FILES_VS_FIX01 + SRC_FILES_VS_FIX01:
        b_fix01 = git_bytes(FIX01_COMMIT, rel)
        b_cand = git_bytes(CANDIDATE_COMMIT, rel)
        assert b_fix01 == b_cand, f"Modified vs FIX01: {rel}"
        preserved_files[rel] = {
            "sha256": sha256_bytes(b_cand),
            "size_bytes": len(b_cand),
            "byte_identical_to_fix01": True,
        }

    # 2. Load historical baselines
    fix01_json = json.loads((REPO / "evidence/wf5-bridge/b2-001/fix01/test-results.json").read_text(encoding="utf-8"))
    agy002_json = json.loads(
        (REPO / "evidence/wf5-bridge/b2-001/agy-002/D04-independent-test-results.json").read_text(encoding="utf-8")
    )
    orig42_tap = (REPO / "evidence/wf5-bridge/b2-001/fix01/original-42.tap").read_text(encoding="utf-8")
    orig42_dir, orig42_sum, orig42_cases = parse_tap(orig42_tap)
    assert orig42_sum["tests"] == 42 and orig42_sum["pass"] == 42
    assert len(orig42_cases) == 42

    fix01_r0 = {row["name"]: row for row in fix01_json["rounds"][0]["cases"]}
    fix01_r1 = {row["name"]: row for row in fix01_json["rounds"][1]["cases"]}
    assert fix01_r0 == fix01_r1 and len(fix01_r0) == 67

    agy_r0 = {
        row["name"]: {k: row[k] for k in ("name", "counters", "details", "decisions", "entries", "events") if k in row}
        for row in agy002_json["rounds"][0]["cases"]
    }
    agy_r1 = {
        row["name"]: {k: row[k] for k in ("name", "counters", "details", "decisions", "entries", "events") if k in row}
        for row in agy002_json["rounds"][1]["cases"]
    }
    assert agy_r0 == agy_r1 == fix01_r0

    # 3. Parse both our reproduction TAPs and Codex D08/D07 TAPs
    our_rounds = []
    for r in (1, 2):
        rdir = OUT_DIR / "D03-reproduction" / f"round-{r}"
        tap_text = (rdir / "suite.tap").read_text(encoding="utf-8")
        directives, summaries, cases = parse_tap(tap_text)
        assert summaries == {
            "tests": 88,
            "suites": 0,
            "pass": 88,
            "fail": 0,
            "cancelled": 0,
            "skipped": 0,
            "todo": 0,
        }
        assert len(directives) == 88
        assert all(status == "ok" for status, _, _ in directives)
        assert [idx for _, idx, _ in directives] == list(range(1, 89))

        b2_names = [name for _, _, name in directives if name.startswith("B2-")]
        fix01_names = [name for _, _, name in directives if name.startswith("FIX01-")]
        int_names = [name for _, _, name in directives if name.startswith("INT-")]
        assert len(b2_names) == 42
        assert len(fix01_names) == 25
        assert len(int_names) == 21
        assert sorted(name[4] for name in int_names) == list("ABCDEFGHIJKLMNOPQRSTU")

        # Strict equality on all 67 structured case records
        assert set(cases.keys()) == set(fix01_r0.keys())
        mismatches_vs_fix01 = []
        mismatches_vs_agy002 = []
        for name, row in cases.items():
            if row != fix01_r0[name]:
                mismatches_vs_fix01.append(name)
            if row != agy_r0[name]:
                mismatches_vs_agy002.append(name)
        assert not mismatches_vs_fix01 and not mismatches_vs_agy002

        # Strict equality of original 42 pre-FIX01 names, counters, and details
        orig42_mismatches = []
        for name, orig_row in orig42_cases.items():
            cur = cases[name]
            if cur["counters"] != orig_row["counters"] or cur.get("details") != orig_row.get("details"):
                orig42_mismatches.append(name)
        assert not orig42_mismatches

        # Aggregate totals over all 67 cases
        agg_67 = {
            "start_request_count": sum(c["counters"]["start_request_count"] for c in cases.values()),
            "created_instance_count": sum(c["counters"]["created_instance_count"] for c in cases.values()),
            "side_effect_count": sum(c["counters"]["side_effect_count"] for c in cases.values()),
            "blocked_operation_count": sum(c["counters"]["blocked_operation_count"] for c in cases.values()),
            "journal_recovery_count": sum(c["counters"]["journal_recovery_count"] for c in cases.values()),
            "max_concurrent_instances": max(c["counters"]["max_concurrent_instances"] for c in cases.values()),
        }
        assert agg_67 == fix01_json["per_round_totals"]

        # Compare against Codex candidate TAP (integration-001/D07-runs/round-{r}/suite.tap)
        codex_tap = (REPO / f"evidence/wf5-bridge/b2-001/integration-001/D07-runs/round-{r}/suite.tap").read_text(
            encoding="utf-8"
        )
        codex_dir, codex_sum, codex_cases = parse_tap(codex_tap)
        assert codex_sum == summaries
        assert [(s, i, n) for s, i, n in codex_dir] == [(s, i, n) for s, i, n in directives]
        assert codex_cases == cases

        our_rounds.append({
            "round": r,
            "summary": summaries,
            "b2_count": len(b2_names),
            "fix01_count": len(fix01_names),
            "integration_count": len(int_names),
            "aggregate_67_totals": agg_67,
            "mismatches_vs_fix01": 0,
            "mismatches_vs_agy002": 0,
            "mismatches_vs_original_42_counters_details": 0,
            "mismatches_vs_codex_tap_directives_and_cases": 0,
            "cases_67_semantic_hashes": {name: semantic_hash(cases[name]) for name in sorted(cases)},
            "integration_21_names": int_names,
        })

    assert our_rounds[0]["cases_67_semantic_hashes"] == our_rounds[1]["cases_67_semantic_hashes"]
    assert our_rounds[0]["integration_21_names"] == our_rounds[1]["integration_21_names"]

    out = {
        "task_id": "waynewayne893/ai-workflow#5",
        "review_id": "WF5-BR-B2-INTEGRATION-AGY-001",
        "status": "PASS",
        "fix01_commit": FIX01_COMMIT,
        "agy002_commit": AGY002_COMMIT,
        "candidate_commit": CANDIDATE_COMMIT,
        "preserved_files_vs_fix01": preserved_files,
        "original_b2_count": 42,
        "fix01_addition_count": 25,
        "total_preserved_count": 67,
        "integration_addition_count": 21,
        "total_tests_per_round": 88,
        "expected_aggregate_67": fix01_json["per_round_totals"],
        "rounds": our_rounds,
    }
    (OUT_DIR / "D04-original-67-preservation.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("PRESERVATION_67_PASS totals=" + json.dumps(fix01_json["per_round_totals"]))


if __name__ == "__main__":
    main()
