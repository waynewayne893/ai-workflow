"""Check the fixed baseline and the two patch-rebuilt rounds."""
import copy
import hashlib
import json
from pathlib import Path
import re
import sys

root = Path(__file__).resolve().parent
runs = Path(sys.argv[1]).resolve() if len(sys.argv) == 2 else root / "runs"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def tap(path):
    raw = path.read_text(encoding="utf-8")
    names = re.findall(r"^ok \d+ - (.+)$", raw, re.M)
    assert not re.search(r"^(?:not ok \d|# (?:fail|cancelled|skipped|todo) [1-9])", raw, re.M)
    marks = {"historical": [], "ifix": [], "fix02": []}
    categories = {
        "B2_RESULT": "historical", "FIX01_RESULT": "historical",
        "IFIX_EVIDENCE": "ifix", "FIX02_EVIDENCE": "fix02",
    }
    for line in raw.splitlines():
        m = re.match(r"^# (B2_RESULT|FIX01_RESULT|IFIX_EVIDENCE|FIX02_EVIDENCE) (.*)$", line)
        if m:
            marks[categories[m[1]]].append(json.loads(re.sub(r"\\([\\#])", r"\1", m[2])))
    return names, marks


baseline, original_marks = tap(root / "before/original.tap")
assert len(baseline) == len(set(baseline)) == 102
assert len(original_marks["historical"]) == 67
assert len(original_marks["ifix"]) == 31
assert sum(name.startswith("INT-") for name in baseline) == 21
assert sum(name.startswith("IFIX-") for name in baseline) == 14
_, before = tap(root / "before/independent.tap")
assert not any(before.values())
assert len(tap(root / "before/independent.tap")[0]) == 10
assert read(root / "before/exits.json") == {"independent": 0, "original": 0}
review = read(root / "before/independent-results.json")["suites"]
assert len(review) == 10
assert [review[key]["finding_id"] for key in ("R03", "R04", "R08", "R10")] == [
    "INT-FIX01-F01", "INT-FIX01-F02", "INT-FIX01-F03", "INT-FIX01-F04"]
fixed_manifest = root.parent / "integration-agy-002/D11-SHA256SUMS"
assert digest(fixed_manifest) == "f608cde814cf6ebc231daab84788818f2f26bd91f511e9f78fa4eaa837a8f767"
verified_entries = (root / "before/review-manifest.txt").read_text().splitlines()
assert len(verified_entries) == 55 and all(line.endswith(": OK") for line in verified_entries)
impact = {
    "B2-T11 late Attempt, version, epoch, instance and uncertain correlation stay in history": "Adds a post-release audit for an authenticated predecessor contradiction. Control result and runtime counts are unchanged.",
    "FIX01-B02": "Adds the authenticated source and post-release audit to a stale predecessor event. Successor isolation remains asserted.",
    "IFIX-E": "After revocation expiry admission display remains ALLOWED while effective eligibility stays false.",
    "IFIX-G": "START and REPLAY use the pinned authority. Replay recovery explicitly obtains a newer signed Mock authorization.",
    "IFIX-H": "RESUME receives a newer signed Mock authorization. Checkpoint and START prerequisites stay asserted.",
    "IFIX-J": "Wire response pairing uses the startup-pinned Transport. Copies and mutations remain uncorrelated.",
    "IFIX-N": "The lost-response fixture forwards the new conditional Intake callback. Assertions stay unchanged.",
}


def compare_historical(actual, expected):
    assert len(actual) == len(expected)
    changes = []
    for observed, original in zip(actual, expected):
        assert observed["name"] == original["name"]
        name = observed["name"].split()[0]
        if observed["name"].startswith("B2-T11 late Attempt,") or name == "FIX01-B02":
            observed = copy.deepcopy(observed)
            audit = observed["decisions" if name == "B2-T11" else "entries"].pop()
            assert audit["type"] == "POST_RELEASE_CONTRADICTION"
            assert audit["detail"] == {
                "event_id": "native-event-1", "source_ref": "fixture:event-ingress", "evidence_refs": ["fixture:event"]}
            if name == "FIX01-B02":
                assert len(observed["events"]) == 1
                assert observed["events"][0]["source_ref"] == audit["detail"]["source_ref"]
                observed["events"][0]["source_ref"] = None
            changes.append(name)
        assert observed == original
    assert changes == ["B2-T11", "FIX01-B02"]
    return changes


rounds = []
reference = digest(root.parent / "integration-fix01/D06-normalized-fixtures.json")
downstream = None
for i in (1, 2):
    folder = runs / f"round-{i}"
    names, marks = tap(folder / "suite.tap")
    orig = [name for name in names if not name.startswith("I2-")]
    new = [name for name in names if name.startswith("I2-")]
    assert len(names) == len(set(names)) == 115 and len(new) == 13
    assert set(orig) == set(baseline)
    audit_changes = compare_historical(marks["historical"], original_marks["historical"])
    assert marks["ifix"] == original_marks["ifix"]
    assert len(marks["fix02"]) == 17
    if downstream is not None:
        assert (new, marks["fix02"]) == downstream
    downstream = (new, marks["fix02"])
    schema = read(folder / "schema.stdout.json")
    count = len(schema["m02_example_ids"]) + schema["m03_observations"] + schema["additional_m02_observations"]
    assert schema["status"] == "PASS" and len(schema["original_m03_fixture_ids"]) == 16 and count == 34
    assert (folder / "generated.sha256").read_text().strip() == reference
    descriptor = read(folder / "descriptor.stdout.json")
    assert descriptor["status"] == "PASS" and descriptor["draft"] == "2020-12"
    exits = read(folder / "exits.json")
    assert all(exits[k] == 0 for k in ("generation", "schema", "descriptor_generation", "descriptor", "suite"))
    assert all(f.stat().st_size == 0 for f in folder.glob("*.stderr") if f.name != "typecheck.stderr")
    rounds.append({
        "round": i, "checks": len(names), "baseline_names_matched": len(orig), "new_regressions": new,
        "historical_compared_semantics": len(marks["historical"]),
        "historical_exact_records": len(marks["historical"]) - len(audit_changes),
        "historical_audit_only_changes": audit_changes,
        "ifix_exact_metrics": len(marks["ifix"]), "raw_tap_sha256": digest(folder / "suite.tap"),
        "original_fixtures": len(schema["original_m03_fixture_ids"]), "envelopes": count,
        "descriptor": descriptor,
        "typecheck": {None: "UNVERIFIED", 0: "PASS"}.get(exits["typecheck"], "FAIL"),
    })
assert rounds[0]["descriptor"] == rounds[1]["descriptor"]
result = {
    "schema_version": 1,
    "preflight": {
        "parent": read(root / "fixed-inputs.json")["parent"], "review_manifest_entries": 55,
        "baseline_tests": 102, "review_tests": 10, "meaning_of_review_pass": "FIX01 defect predicates reproduced",
        "finding_ids": {key: review[key]["finding_id"] for key in ("R03", "R04", "R08", "R10")},
        "original_review_probes_preserved": {"AGY-001": 12, "AGY-002": 10},
    },
    "coverage": [{"name": name, "preserved_in_both_rounds": True,
                  "fixture_or_assertion_impact": impact.get(name, impact.get(name.split()[0]))} for name in baseline],
    "historical_fixture_output_sha256": reference,
    "rounds": rounds,
    "repair_observations_identical_both_rounds": downstream[1],
    "joint": {
        "input": ["WF5-JOINT-G0-021", "WF5-JOINT-G0-022", "WF5-JOINT-G0-024", "WF5-JOINT-G0-025"],
        "next_research_candidate": "G0-004-P2", "shared_contract": "0.3.0-draft / NOT FROZEN",
        "candidate_ids": ["J01–J05", "AT-01–AT-06", "JT01–JT20"],
        "core_fix03": "5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842",
        "core_review003": "6f96981429eccca6649f08ba0abd6b36a9530f78",
        "core_rev3_f01_r03_t06": "OPEN",
        "global_claim_and_release_authority": "Core",
        "M01-D03": "PARTIAL", "G0-018": "PARTIAL", "historical_cost_and_call_telemetry": "UNKNOWN",
    },
}
print(json.dumps(result, indent=2, ensure_ascii=False))
