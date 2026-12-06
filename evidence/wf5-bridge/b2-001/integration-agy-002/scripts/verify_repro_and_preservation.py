#!/usr/bin/env python3
"""Independent verification of two-round 102-test repro, 67/88 preservation, INT-L/Q audit, and AGY-001 12 probes."""

import hashlib
import json
from pathlib import Path
import re
import subprocess

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-br-b2-int-agy-002"
REPO_RO = WORK / "repo-ro"
EV = WORK / "repo-delivery/evidence/wf5-bridge/b2-001/integration-agy-002"


def semantic_hash(value: object) -> str:
    s = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def parse_tap(tap_text: str):
    directives = [
        {"status": st, "index": int(idx), "name": name}
        for st, idx, name in re.findall(r"^(ok|not ok) (\d+) - (.+)$", tap_text, re.M)
    ]
    summaries = {
        k: int(v)
        for k, v in re.findall(r"^# (tests|suites|pass|fail|cancelled|skipped|todo) (\d+)$", tap_text, re.M)
    }
    cases_67 = {}
    ifix_notes = []
    for line in tap_text.splitlines():
        m = re.match(r"^# (B2_RESULT|FIX01_RESULT|IFIX_EVIDENCE) (.*)$", line)
        if not m:
            continue
        obj = json.loads(re.sub(r"\\([\\#])", r"\1", m.group(2)))
        if m.group(1) == "IFIX_EVIDENCE":
            ifix_notes.append(obj)
        else:
            assert obj["name"] not in cases_67, f"Duplicate case: {obj['name']}"
            cases_67[obj["name"]] = obj
    return directives, summaries, cases_67, ifix_notes


def compute_totals_67(cases_67: dict) -> dict:
    # Exact aggregation matching integration-agy-001 D04-original-67-preservation
    start_req = 0
    created_inst = 0
    side_effect = 0
    blocked_op = 0
    recovery = 0
    max_conc = 0
    for row in cases_67.values():
        c = row["counters"]
        start_req += c.get("start_request_count", 0)
        created_inst += c.get("created_instance_count", 0)
        side_effect += c.get("side_effect_count", 0)
        blocked_op += c.get("blocked_operation_count", 0)
        recovery += c.get("journal_recovery_count", 0)
        max_conc = max(max_conc, c.get("max_concurrent_instances", 0))
    return {
        "start_request_count": start_req,
        "created_instance_count": created_inst,
        "side_effect_count": side_effect,
        "blocked_operation_count": blocked_op,
        "journal_recovery_count": recovery,
        "max_concurrent_instances": max_conc,
    }


def main():
    agy1_d04 = json.loads(
        (REPO_RO / "evidence/wf5-bridge/b2-001/integration-agy-001/D04-original-67-preservation.json").read_text(encoding="utf-8")
    )
    fix01_d09 = json.loads(
        (REPO_RO / "evidence/wf5-bridge/b2-001/integration-fix01/D09-results.json").read_text(encoding="utf-8")
    )
    expected_67_hashes = agy1_d04["rounds"][0]["cases_67_semantic_hashes"]
    expected_67_totals = agy1_d04["expected_aggregate_67"]
    expected_int_21 = agy1_d04["rounds"][0]["integration_21_names"] if "integration_21_names" in agy1_d04["rounds"][0] else agy1_d04["integration_21_names"]

    repro_dir = EV / "D03-reproduction"
    rounds_out = []
    parsed_rounds = []

    for r in (1, 2):
        rdir = repro_dir / f"round-{r}"
        tap_text = (rdir / "suite.tap").read_text(encoding="utf-8")
        stderr_text = (rdir / "suite.stderr").read_text(encoding="utf-8")
        exits = json.loads((rdir / "exits.json").read_text(encoding="utf-8"))
        meta = json.loads((rdir / "meta.json").read_text(encoding="utf-8"))
        assert exits == {"generation": 0, "schema": 0, "suite": 0}
        assert stderr_text == ""
        assert not (rdir / "generation.stderr").read_text(encoding="utf-8")
        assert not (rdir / "schema.stderr").read_text(encoding="utf-8")

        directives, summaries, cases_67, ifix_notes = parse_tap(tap_text)
        assert summaries == {
            "tests": 102, "suites": 0, "pass": 102, "fail": 0,
            "cancelled": 0, "skipped": 0, "todo": 0,
        }, summaries
        assert len(directives) == 102 and all(d["status"] == "ok" for d in directives)
        assert len(cases_67) == 67, len(cases_67)

        b2_names = [d["name"] for d in directives if d["name"].startswith("B2-T")]
        f1_names = [d["name"] for d in directives if d["name"].startswith("FIX01-")]
        int_names = [d["name"] for d in directives if d["name"].startswith("INT-")]
        ifix_names = [d["name"] for d in directives if d["name"].startswith("IFIX-")]
        assert len(b2_names) == 42
        assert len(f1_names) == 25
        assert len(int_names) == 21
        assert len(ifix_names) == 14
        assert int_names == expected_int_21

        actual_hashes = {k: semantic_hash(v) for k, v in cases_67.items()}
        assert actual_hashes == expected_67_hashes, "67-test semantic hash drift!"
        actual_totals = compute_totals_67(cases_67)
        assert actual_totals == expected_67_totals, f"Totals drift: {actual_totals}"

        schema_out = json.loads((rdir / "schema.stdout.json").read_text(encoding="utf-8"))
        assert schema_out["status"] == "PASS"

        rounds_out.append({
            "round": r,
            "exits": exits,
            "meta": meta,
            "summary": summaries,
            "counts_by_suite": {
                "b2_original": len(b2_names),
                "b2_fix01": len(f1_names),
                "integration_original": len(int_names),
                "integration_fix01": len(ifix_names),
            },
            "aggregate_67_totals": actual_totals,
            "ifix_evidence_count": len(ifix_notes),
            "tap_sha256": hashlib.sha256(tap_text.encode("utf-8")).hexdigest(),
            "tap_directives": directives,
            "ifix_notes": ifix_notes,
        })
        parsed_rounds.append({"directives": directives, "hashes": actual_hashes, "ifix_notes": ifix_notes})

    assert parsed_rounds[0] == parsed_rounds[1], "Round 1 and Round 2 mismatch!"

    # Historical AGY-001 12 probes: old candidate vs new FIX01 candidate
    old_tap = (repro_dir / "historical-agy001-baseline/boundary.tap").read_text(encoding="utf-8")
    old_dir, old_sum, _, _ = parse_tap(old_tap)
    old_exit = int((repro_dir / "historical-agy001-baseline/boundary.exit").read_text().strip())
    assert old_exit == 0 and old_sum["tests"] == 12 and old_sum["pass"] == 12

    new_tap = (repro_dir / "historical-agy001-on-fix01/boundary.tap").read_text(encoding="utf-8")
    new_dir, new_sum, _, _ = parse_tap(new_tap)
    new_exit = int((repro_dir / "historical-agy001-on-fix01/boundary.exit").read_text().strip())

    # Compare 102 test names against FIX01 D09-results.json
    fix01_r1_names = [t["name"] for t in fix01_d09["rounds"][0]["tests"]]
    assert [d["name"] for d in rounds_out[0]["tap_directives"]] == fix01_r1_names

    d03 = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-002",
        "total_tests_per_round": 102,
        "rounds_match_exactly": True,
        "matches_fix01_test_list": True,
        "tsc_status": "UNVERIFIED (not available in environment)",
        "historical_agy001_12_probes_on_old_7dee54ff": {
            "exit_code": old_exit,
            "summary": old_sum,
            "meaning": "Old AGY-001 counterexample assertions PASS on 7dee54ff because DEFECT-1..4 are reproduced (NOT fix verification).",
            "probes": old_dir,
        },
        "diagnostic_agy001_12_probes_on_fix01_e9bd2a40": {
            "exit_code": new_exit,
            "summary": new_sum,
            "note": "Running old defect-reproducing probes on fixed e9bd2a40 (expected failure of defect-reproduction assertions where defects closed).",
            "probes": new_dir,
        },
        "rounds": [{k: v for k, v in r.items() if k != "ifix_notes"} for r in rounds_out],
    }
    (repro_dir / "D03-machine-results.json").write_text(json.dumps(d03, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Audit INT-L & INT-Q diff specifically
    int_diff = subprocess.check_output(
        [
            "git", "-C", str(REPO_RO), "diff",
            "9d0535e02da38b436109c93222adc375872ecf20",
            "e9bd2a408e50850526bd40f9fda924367ecb44b4",
            "--", "experiments/wf5-bridge-b2/test/dsh.integration.test.ts",
            "experiments/wf5-bridge-b2/test/dsh/inputs.json",
        ],
        text=True,
    )
    d04 = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-002",
        "original_67_semantic_match": True,
        "original_67_hashes_count": len(expected_67_hashes),
        "original_67_aggregate_totals": expected_67_totals,
        "original_88_executed_count": 88,
        "original_88_passed_count": 88,
        "modified_original_tests": ["INT-L", "INT-Q"],
        "int_l_review": {
            "semantic_verdict": "VALID_PREMISE_CORRECTION",
            "reason": "Matches M03 source fixtures (D04-stop-downstream-fixtures.json): fx06 obs-2 reports UNKNOWN on the unobserved second scope without inheriting obs-1 STOPPED/ACTIVE on the first scope; all 6-scope and stop-blocking assertions preserved.",
        },
        "int_q_review": {
            "semantic_verdict": "VALID_WITH_EXPIRY_RESIDUAL_NOTE",
            "reason": "Adds registered DshCapabilitySources handles (closing unattested payload bypass) and decouples observed_at <= valid_from per WF5-JOINT-G0-021/022; still enforces future-issue, premature-use, expiry, and scope rejection.",
        },
        "git_diff_excerpt": int_diff,
    }
    (EV / "D04-original-67-88-preservation.json").write_text(json.dumps(d04, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "repro_rounds": 2,
        "tests_per_round": 102,
        "original_67_semantic_match": True,
        "original_67_totals": expected_67_totals,
        "old_12_probes_on_7dee54ff": old_sum,
        "old_12_probes_on_e9bd2a40": new_sum,
    }, indent=2))


if __name__ == "__main__":
    main()
