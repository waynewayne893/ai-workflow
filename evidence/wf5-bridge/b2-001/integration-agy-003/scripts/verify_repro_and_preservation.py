#!/usr/bin/env python3
"""Independent verification of two-round 115-test repro, 67/102 preservation, IFIX diffs, and AGY-001/002 historical counterexamples."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess

EV_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EV_DIR.parents[3]
PARENT = "a5f7b3d25480e2979d16d7b9171f6ec89f57faf7"
CANDIDATE = "b8dbdf258557c71550dcb134600471b98c91dd7a"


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
    fix02_notes = []
    for line in tap_text.splitlines():
        m = re.match(r"^# (B2_RESULT|FIX01_RESULT|IFIX_EVIDENCE|FIX02_EVIDENCE) (.*)$", line)
        if not m:
            continue
        obj = json.loads(re.sub(r"\\([\\#])", r"\1", m.group(2)))
        if m.group(1) == "IFIX_EVIDENCE":
            ifix_notes.append(obj)
        elif m.group(1) == "FIX02_EVIDENCE":
            fix02_notes.append(obj)
        else:
            assert obj["name"] not in cases_67, f"Duplicate case: {obj['name']}"
            cases_67[obj["name"]] = obj
    return directives, summaries, cases_67, ifix_notes, fix02_notes


def compute_totals_67(cases_67: dict) -> dict:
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


def compare_67_against_baseline(actual: dict, baseline: dict) -> tuple[list[str], list[str], dict]:
    assert list(actual.keys()) == list(baseline.keys())
    identical = []
    audit_only = []
    audit_deltas = {}
    for name in baseline:
        obs = copy.deepcopy(actual[name])
        exp = baseline[name]
        if obs == exp:
            identical.append(name)
            continue
        short = name.split()[0]
        assert short in ("B2-T11", "FIX01-B02"), f"Unexpected semantic delta in {name}"
        list_key = "decisions" if short == "B2-T11" else "entries"
        audit_entry = obs[list_key].pop()
        assert audit_entry["type"] == "POST_RELEASE_CONTRADICTION"
        assert audit_entry["detail"] == {
            "event_id": "native-event-1",
            "source_ref": "fixture:event-ingress",
            "evidence_refs": ["fixture:event"],
        }
        prior_event_source_before = None
        if short == "FIX01-B02":
            assert len(obs["events"]) == 1
            prior_event_source_before = exp["events"][0]["source_ref"]
            assert prior_event_source_before is None
            assert obs["events"][0]["source_ref"] == "fixture:event-ingress"
            obs["events"][0]["source_ref"] = None
        assert obs == exp, f"Non-audit delta remained after stripping audit increment in {name}"
        assert obs["counters"] == exp["counters"]
        audit_only.append(name)
        audit_deltas[name] = {
            "short_id": short,
            "audit_entry_added": audit_entry,
            "events_source_ref_change": (
                {"before": prior_event_source_before, "after": "fixture:event-ingress"}
                if short == "FIX01-B02"
                else None
            ),
            "counters_unchanged": obs["counters"],
            "stripped_matches_baseline_exact": True,
        }
    assert len(identical) == 65
    assert len(audit_only) == 2
    return identical, audit_only, audit_deltas


def main() -> None:
    repro_dir = EV_DIR / "D03-reproduction"

    # Load independent baseline run from a5f7b3d2
    base_tap = (repro_dir / "baseline-102-on-parent/original.tap").read_text(encoding="utf-8")
    base_dir, base_sum, base_67, base_ifix, base_fix02 = parse_tap(base_tap)
    base_exit = int((repro_dir / "baseline-102-on-parent/original.exit").read_text().strip())
    assert base_exit == 0 and base_sum["tests"] == 102 and base_sum["pass"] == 102
    assert len(base_67) == 67 and len(base_ifix) == 31 and len(base_fix02) == 0
    base_names = [d["name"] for d in base_dir]

    # Cross-check baseline against AGY-001's archived 67 hashes
    agy1_d04 = json.loads(
        subprocess.check_output(
            ["git", "-C", str(REPO_ROOT), "show", f"{CANDIDATE}:evidence/wf5-bridge/b2-001/integration-agy-001/D04-original-67-preservation.json"],
            text=True,
        )
    )
    expected_67_hashes = agy1_d04["rounds"][0]["cases_67_semantic_hashes"]
    expected_67_totals = agy1_d04["expected_aggregate_67"]
    assert {k: semantic_hash(v) for k, v in base_67.items()} == expected_67_hashes
    assert compute_totals_67(base_67) == expected_67_totals

    rounds_out = []
    parsed_rounds = []
    for r in (1, 2):
        rdir = repro_dir / f"round-{r}"
        tap_text = (rdir / "suite.tap").read_text(encoding="utf-8")
        exits = json.loads((rdir / "exits.json").read_text(encoding="utf-8"))
        meta = json.loads((rdir / "meta.json").read_text(encoding="utf-8"))
        assert exits["generation"] == 0 and exits["schema"] == 0
        assert exits["descriptor_generation"] == 0 and exits["descriptor"] == 0
        assert exits["suite"] == 0 and exits["typecheck"] is None
        for err_name in ("suite.stderr", "generation.stderr", "schema.stderr", "descriptor-generation.stderr", "descriptor.stderr"):
            assert (rdir / err_name).read_text(encoding="utf-8") == "", f"Non-empty stderr in {rdir/err_name}"

        directives, summaries, cases_67, ifix_notes, fix02_notes = parse_tap(tap_text)
        assert summaries == {
            "tests": 115, "suites": 0, "pass": 115, "fail": 0,
            "cancelled": 0, "skipped": 0, "todo": 0,
        }, summaries
        assert len(directives) == 115 and all(d["status"] == "ok" for d in directives)
        assert len(cases_67) == 67 and len(ifix_notes) == 31 and len(fix02_notes) == 17

        b2_names = [d["name"] for d in directives if d["name"].startswith("B2-T")]
        f1_names = [d["name"] for d in directives if d["name"].startswith("FIX01-")]
        int_names = [d["name"] for d in directives if d["name"].startswith("INT-")]
        ifix_names = [d["name"] for d in directives if d["name"].startswith("IFIX-")]
        i2_names = [d["name"] for d in directives if d["name"].startswith("I2-")]
        assert len(b2_names) == 42
        assert len(f1_names) == 25
        assert len(int_names) == 21
        assert len(ifix_names) == 14
        assert len(i2_names) == 13
        assert [d["name"] for d in directives if not d["name"].startswith("I2-")] == base_names

        identical, audit_only, audit_deltas = compare_67_against_baseline(cases_67, base_67)
        assert ifix_notes == base_ifix, "IFIX_EVIDENCE drifted!"
        actual_totals = compute_totals_67(cases_67)
        assert actual_totals == expected_67_totals

        schema_out = json.loads((rdir / "schema.stdout.json").read_text(encoding="utf-8"))
        desc_out = json.loads((rdir / "descriptor.stdout.json").read_text(encoding="utf-8"))
        assert schema_out["status"] == "PASS" and desc_out["status"] == "PASS"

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
                "integration_fix02": len(i2_names),
            },
            "original_65_identical": len(identical),
            "original_2_audit_only": audit_only,
            "audit_deltas": audit_deltas,
            "aggregate_67_totals": actual_totals,
            "ifix_evidence_count": len(ifix_notes),
            "fix02_evidence_count": len(fix02_notes),
            "tap_sha256": hashlib.sha256(tap_text.encode("utf-8")).hexdigest(),
            "tap_directives": directives,
            "fix02_notes": fix02_notes,
        })
        parsed_rounds.append({"directives": directives, "cases_67": cases_67, "ifix_notes": ifix_notes, "fix02_notes": fix02_notes})

    assert parsed_rounds[0] == parsed_rounds[1], "Round 1 and Round 2 semantic mismatch!"

    # Parse historical counterexamples
    agy1_tap = (repro_dir / "historical-agy001-on-original/boundary.tap").read_text(encoding="utf-8")
    agy1_dir, agy1_sum, _, _, _ = parse_tap(agy1_tap)
    agy1_exit = int((repro_dir / "historical-agy001-on-original/boundary.exit").read_text().strip())
    assert agy1_exit == 0 and agy1_sum["tests"] == 12 and agy1_sum["pass"] == 12

    agy2_tap = (repro_dir / "historical-agy002-on-fix01/independent.tap").read_text(encoding="utf-8")
    agy2_dir, agy2_sum, _, _, _ = parse_tap(agy2_tap)
    agy2_exit = int((repro_dir / "historical-agy002-on-fix01/independent.exit").read_text().strip())
    assert agy2_exit == 0 and agy2_sum["tests"] == 10 and agy2_sum["pass"] == 10

    agy2_raw_tap = (repro_dir / "historical-agy002-raw-on-fix02/independent.tap").read_text(encoding="utf-8")
    agy2_raw_dir, agy2_raw_sum, _, _, _ = parse_tap(agy2_raw_tap)
    agy2_raw_exit = int((repro_dir / "historical-agy002-raw-on-fix02/independent.exit").read_text().strip())

    # Extract exact IFIX test diff
    ifix_diff = subprocess.check_output(
        [
            "git", "-C", str(REPO_ROOT), "diff", PARENT, CANDIDATE,
            "--", "experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts",
        ],
        text=True,
    )

    d03 = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-003",
        "total_tests_per_round": 115,
        "rounds_match_exactly": True,
        "tsc_status": "UNVERIFIED (not available in environment)",
        "historical_agy001_12_probes_on_7dee54ff": {
            "exit_code": agy1_exit,
            "summary": agy1_sum,
            "meaning": "All 12 AGY-001 defect-reproducing probes pass on 7dee54ff (confirming DEFECT-1..4).",
            "probes": agy1_dir,
        },
        "historical_agy002_10_probes_on_e9bd2a40": {
            "exit_code": agy2_exit,
            "summary": agy2_sum,
            "meaning": "All 10 AGY-002 probes pass on e9bd2a40 (confirming INT-FIX01-F01..F04).",
            "probes": agy2_dir,
        },
        "diagnostic_raw_agy002_10_probes_on_fix02_b8dbdf25": {
            "exit_code": agy2_raw_exit,
            "summary": agy2_raw_sum,
            "meaning": "Diagnostic run of verbatim AGY-002 defect-reproducing assertions on FIX02 (expected failures where FIX02 closed old defects).",
            "probes": agy2_raw_dir,
        },
        "rounds": rounds_out,
    }
    (repro_dir / "D03-machine-results.json").write_text(
        json.dumps(d03, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    d04 = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-003",
        "baseline_tests_count": 102,
        "all_102_test_names_preserved_exact_order": True,
        "all_102_tests_passed_both_rounds": True,
        "original_67_count": 67,
        "original_65_exact_semantic_match": True,
        "original_2_audit_only_deltas": rounds_out[0]["audit_deltas"],
        "original_67_aggregate_totals": expected_67_totals,
        "ifix_31_machine_records_exact_match": True,
        "modified_ifix_tests_reviewed": {
            "IFIX-E": "Kept 104/105/109 admission check; adjusted t=110 effective eligibility assertion from true to false per FIX02 non-auto-resurrection rule.",
            "IFIX-G": "Uses pinned x.dshAuthority; REPLAY after clearing restriction re-issues newer observed_at=101 ALLOWED decision (validates non-resurrection under FIX02).",
            "IFIX-H": "Uses pinned x.dshAuthority; RESUME re-issues observed_at=101 ALLOWED decision for resume (consistent with non-resurrection).",
            "IFIX-J": "Uses startup-pinned x.dshTransport.convert(...) instead of standalone new DshRequestResponses() + convertDshObservation(..., registry).",
            "IFIX-N": "Forwards 4th authorize callback argument from runtime.start wrapper to preserve conditional Intake check.",
        },
        "ifix_test_git_diff": ifix_diff,
    }
    (EV_DIR / "D04-original-67-102-preservation.json").write_text(
        json.dumps(d04, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "rounds": 2,
        "tests_per_round": 115,
        "original_102_preserved": True,
        "original_65_identical": 65,
        "original_2_audit_only": ["B2-T11", "FIX01-B02"],
        "ifix_31_exact": True,
        "agy001_on_orig": agy1_sum,
        "agy002_on_fix01": agy2_sum,
        "agy002_raw_on_fix02": agy2_raw_sum,
    }, indent=2))


if __name__ == "__main__":
    main()
