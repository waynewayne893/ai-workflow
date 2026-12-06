"""Collect observed counts, assert expected safety outcomes and retain raw evidence separately."""
import json
from pathlib import Path
import re

root = Path(__file__).resolve().parent
def text(name): return (root / name).read_text()
def write(name, data): (root / name).write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")

def parse(name):
    output = text(name)
    old = re.findall(r"^FAKE_STARTER test=(\S+) calls=(\d+) launches=(\d+) class=(\S+)$", output, re.M)
    new = [json.loads(line.removeprefix("FIX02_CASE ")) for line in output.splitlines() if line.startswith("FIX02_CASE ")]
    return ({k: {"calls": int(c), "launches": int(l), "class": cl} for k,c,l,cl in old}, new)

orig, extra = parse("baseline.stdout")
assert len(orig) == 50 and not extra
assert "Ran 50 tests" in text("baseline.stderr") and "OK" in text("baseline.stderr")
runs = []
for n in (1,2):
    name = f"repro-{n}"
    old, new = parse(name + ".stdout")
    assert old == orig and len(new) == 18 and len({row["test"] for row in new}) == 18
    assert text(name + ".exit").strip() == "0"
    assert "Ran 68 tests" in text(name + ".stderr") and "OK" in text(name + ".stderr")
    assert all(row["max_active_at_observed_boundaries"] <= 1 for row in new)
    runs.append({"stdout": name+".stdout", "stderr":name+".stderr","exit":0,"new_cases":new})
assert runs[0]["new_cases"] == runs[1]["new_cases"]
orig_counts = {k:sum(row[k] for row in orig.values()) for k in ("calls","launches")}
new_counts = {k:sum(row[k] for row in runs[0]["new_cases"]) for k in ("calls","launches")}
write("test-results.json", {"original_tests": orig, "original_counts":orig_counts,
      "new_counts_per_round":new_counts,"original_test_source_unchanged":True,"per_case_match":True,"rounds":runs})

def scrub(x):
    if isinstance(x,dict): return {k:scrub(v) for k,v in x.items() if k not in {"epoch","elapsed_seconds"}}
    if isinstance(x,list): return [scrub(v) for v in x]
    return re.sub(r"\b[a-f0-9]{32}\b","<synthetic id>",x) if isinstance(x,str) else x

def index(name):
    data = json.loads(text(name))
    assert data["scenario_count"] == 28 and data["candidate_files_unchanged"]
    return {row["id"]:row for row in data["scenarios"]}
a,b = index("agy-before.json"),index("agy-after.json")
assert list(a) == list(b)
rows=[]
for key in a:
    before,after = a[key],b[key]
    if key in {"D05-02","D05-03","D05-04"}:
        for case,calls in [(before,2),(after,1)]:
            assert case["state"]["fake_intake_calls"] == calls
            assert case["state"]["created_synthetic_instances"] == calls
        snapshot=after["state"]["snapshots"]["project:task"]
        assert snapshot["owner"]["state"]=="RELEASE_PENDING" and snapshot["owner"]["dispatch_id"]=="dispatch-1"
        assert snapshot["intent"]["blocked"]==1 and snapshot["intent"]["execution"]=="RUNNING"
        assert any(j["kind"]=="CROSS_SOURCE_TERMINAL_CONFLICT" for j in after["state"]["journal_kinds"])
        assert not after["summary"]["release_result"]["ok"] and after["summary"]["successor_start"] is None
    bv,av = scrub(before["summary"]),scrub(after["summary"])
    rows.append({"id":key,"summary_changed":bv!=av,"before":bv,"after":av})
assert {r["id"] for r in rows if r["summary_changed"]} == {"D05-02","D05-03","D05-04","D06-C2"}
stop=b["D06-C2"]["summary"]
assert stop["sub1_running_stop_unknown"]["intent_after"]["blocked"]==1
assert stop["sub2_succeeded_stop_unknown"]["intent_after"]["blocked"]==0
assert all(not x["release_ok"] and x["ownership_final"]=="RELEASE_PENDING" for x in stop.values())
write("agy-comparison.json", {"scope":"full 28 scenario semantic summaries; transient UUID and timing omitted",
                             "before":"agy-before.json","after":"agy-after.json","comparison":rows})
print(orig_counts, new_counts)
