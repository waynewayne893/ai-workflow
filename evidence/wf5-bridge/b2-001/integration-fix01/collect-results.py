"""Independently compare the fixed 88-test baseline and both repaired runs."""
import hashlib
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent

def basic(path):
    raw = path.read_text(encoding="utf-8")
    cases = re.findall(r"^(ok|not ok) \d+ - (.*)$", raw, re.M)
    old = []
    notes = []
    for line in raw.splitlines():
        m = re.match(r"^# (B2_RESULT|FIX01_RESULT|IFIX_EVIDENCE) (.*)$", line)
        if m:
            row = json.loads(re.sub(r"\\([\\#])", r"\1", m[2]))
            (notes if m[1] == "IFIX_EVIDENCE" else old).append(row)
    return cases, old, notes

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

boundary = read(root / "before/boundary-results.json")["cases"]
assert len(boundary) == 12
assert {v for case in boundary.values() for v in (
    case.get("defect_ids") or ([case["defect_id"]] if case.get("defect_id") else []))
    if v.startswith("DEFECT-")} == {"DEFECT-1", "DEFECT-2", "DEFECT-3", "DEFECT-4"}
good, old, _ = basic(root / "before/original-88.tap")
assert len(good) == 88 and len(old) == 67
old_names = {name for status, name in good if status == "ok"}
assert len(old_names) == 88
changes = {"INT-L": "Corrected FX06 obs-2 checks unknown for facts only asserted by obs-1.",
           "INT-Q": "Registered role-bound sources and now accepts a currently effective pre-issued record."}
impact = {}
rounds = []
fixture_hash = sha(root / "D06-normalized-fixtures.json")
for i in (1,2):
    folder = root / "runs" / f"round-{i}"
    rows, candidate, notes = basic(folder / "suite.tap")
    assert len(rows) == 102 and all(status == "ok" for status, _ in rows)
    assert candidate == old
    assert {name for _, name in rows if not name.startswith("IFIX-")} == old_names
    assert len(notes) == 31
    assert sum(r["caseId"] == "IFIX-A" for r in notes) == 18
    assert sum(r["caseId"] == "IFIX-C" for r in notes) == 12
    assert all(r["ownership"] == "HELD" and r["conflict"] is True
               and r["start_request_count"] == r["created_instance_count"] == 1
               for r in notes if r["caseId"] in {"IFIX-A","IFIX-C"})
    schema = read(folder / "schema.stdout.json")
    count = len(schema["m02_example_ids"]) + schema["m03_observations"] + schema["additional_m02_observations"]
    assert schema["status"] == "PASS" and count == 34 and len(schema["original_m03_fixture_ids"]) == 16
    assert fixture_hash == (folder / "generated.sha256").read_text().strip()
    assert read(folder / "exits.json") == {"generation":0,"schema":0,"suite":0}
    assert not any((folder / x).stat().st_size for x in ("generation.stderr","schema.stderr","suite.stderr"))
    runs = [{"name":name,"status":"PASS"} for status,name in rows]
    rounds.append({"round":i,"tests":runs,"scope_assertions":notes,"schema":schema,
                   "tap_sha256":sha(folder / "suite.tap"),"envelopes_validated":count})
    for _, name in good:
        relevant = next((rule for prefix, rule in changes.items() if name.startswith(prefix+" ")),None)
        impact[name] = {"baseline":"PASS","post_fix":"PASS","assertion_change":relevant,
                        "original_semantic_record_equal":True if not name.startswith("INT-") else None}
assert rounds[0]["tests"] == rounds[1]["tests"]
assert rounds[0]["scope_assertions"] == rounds[1]["scope_assertions"]
write(root / "D07-original-88-impact.json", {"cases":impact,"historical_semantic_records_equal":67})
write(root / "D09-results.json", {
    "pre_fix_probe":{"original_tests":88,"review_probe_tests":12,"meaning":"baseline defects reproduced",
                     "observed_defect_ids":["DEFECT-1","DEFECT-2","DEFECT-3","DEFECT-4"]},
    "new_tests_per_round":14,"historical_semantics_matched_per_round":67,
    "deterministic_fixture_sha256":fixture_hash,"static_typecheck":"UNVERIFIED",
    "rounds":rounds,
})
print("102/102 twice, 67 exact historical semantic results, 88 original names, 16 original fixtures and 34 envelopes")
