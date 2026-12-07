import json
from pathlib import Path
import re
import sys

out=Path(__file__).resolve().parent
review,fix02=map(Path,sys.argv[1:])
def read(p): return json.loads(p.read_text())

def parsed(n):
    text=(out/f"round-{n}.stdout").read_text()
    errors=(out/f"round-{n}.stderr").read_text()
    assert (out/f"round-{n}.exit").read_text().strip()=="0"
    assert re.search(r"^Ran 88 tests",errors,re.M) and re.search(r"^OK$",errors,re.M)
    assert not re.search(r"Exception in thread|TimeoutError|\bskipped\b|^FAIL:",errors,re.M)
    old={a:{"calls":int(b),"launches":int(c),"class":d} for a,b,c,d in
         re.findall(r"^FAKE_STARTER test=(\S+) calls=(\d+) launches=(\d+) class=(\S+)$",text,re.M)}
    data={key:[json.loads(line.split(" ",1)[1]) for line in text.splitlines() if line.startswith(key+" ")]
          for key in ("FIX02_CASE","FIX03_CASE","FIX04_CASE")}
    return {"original":old,**data}

a,b=parsed(1),parsed(2)
assert a==b and [len(v) for v in a.values()]==[50,18,8,12]
historical=read(fix02/"test-results.json")
assert historical["original_tests"]==a["original"]
assert historical["rounds"][0]["new_cases"]==a["FIX02_CASE"]

def scrub(x):
    if isinstance(x,dict):
        return {k:scrub(v) for k,v in x.items() if k not in {"epoch","elapsed_seconds","runtime_epoch","sender","admission_id","observed_at"}}
    if isinstance(x,list): return [scrub(v) for v in x]
    return re.sub(r"\b[a-f0-9]{32}\b","<id>",x) if isinstance(x,str) else x

before,after=[{r["id"]:r for r in read(p)["scenarios"]} for p in
              (fix02/"agy-after.json",out/"agy001-replay.json")]
assert len(before)==len(after)==28 and list(before)==list(after)
agy001={k:scrub(v["summary"])==scrub(after[k]["summary"]) for k,v in before.items()}
assert all(agy001.values())
for key in ("D05-02","D05-03","D05-04"):
    s=after[key]["state"]
    owner=s["snapshots"]["project:task"]
    assert (s["fake_intake_calls"],s["created_synthetic_instances"])==(1,1)
    assert owner["owner"]["state"]=="RELEASE_PENDING" and owner["intent"]["blocked"]==1
assert all(not x["release_ok"] for x in after["D06-C2"]["summary"].values())

def cases(p): return {r["id"]:scrub(r["summary"]) for r in read(p)["cases"]}
old=cases(review/"agy002/D05-D07-regression-suite/d05_d07_results.json")
new=cases(out/"agy002-d05-replay.json")
assert len(old)==len(new)==16 and list(old)==list(new)
agy002={k:old[k]==new[k] for k in old}
oldp=read(review/"agy002/D09-boundary-characterization/p03_p05_results.json")["scenarios"]
newp=read(out/"agy002-p03-replay.json")["scenarios"]
assert set(oldp)==set(newp)=={"AGY2-P03","AGY2-P04","AGY2-P05"}
boundary={k:scrub(oldp[k])==scrub(newp[k]) for k in oldp}

pre,post=[read(out/f"review003-on-{rev}.stdout")[0] for rev in ("fix03","fix04")]
assert pre["bounded_safety_assertion"]=="FAIL" and pre["final"]["owner"]=="RELEASED"
assert post["release"]["status"]=="Denied" and post["evidence"]["status"]=="CONFLICT"
assert post["final"]["owner"]=="RELEASE_PENDING" and post["final"]["blocked"]==1
assert "ACTIVE_AFTER_STOP_CONFLICT" in post["final"]["kinds"]

focused={r["id"]:r for r in read(out/"lifecycle-final-1.json")}
assert scrub(list(focused.values()))==scrub(read(out/"lifecycle-final-2.json"))
for name in ("reconcile","cancel","event"):
    row=focused["C04-after-admission-"+name]
    assert row["bounded_safety"]=="FAIL" and row["successor"]=="run-2"
    assert row["after_interruption"]["unconfirmed"]==0 and row["after_interruption"]["active"]==0

def short(r):
    return {k:v for k,v in r.items() if k in ("id","bounded_safety","release","successor","fake_final")}
measured=read(out/"instance-measurement.json")
assert measured["tests"]==88 and (out/"measurement.exit").read_text().strip()=="0"
groups={}
for module in ("test_atomic_state","test_fix02","test_fix03","test_fix04"):
    selected=[row for name,row in measured["cases"].items() if name.startswith(module+".")]
    groups[module]={k:sum(r.get(k,0) for r in selected) for k in ("submit","created","fake_instances_touched","fake_constructed")}
assert measured["controlled_maxima"]=={"max_active_per_fake":1,"max_active_per_task_per_fake":1}
n02=next(x for k,x in measured["cases"].items() if "test_N02" in k)
assert n02["max_active_per_fake"]==2
report={"normal_suites":[{"round":n,"tests":88,"pass":88,"fail":0,"skip":0,"timeout":0,"exit":0} for n in (1,2)],
    "two_round_structured_rows_match":True,"protected_68_case_results_match":True,
    "AGY001_28_matches":agy001,"AGY002_16_matches":agy002,"AGY002_P03_P05_matches":boundary,
    "historical_mismatches":{"d05":[k for k,v in agy002.items() if not v],"boundary":[k for k,v in boundary.items() if not v]},
    "R03_T06":{"old":pre,"fixed":post},"focused_runs":[short(r) for r in focused.values()],
    "counts":measured["totals"],"group_counts":groups,"N02":n02}
(out/"review-comparison.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n")
print(json.dumps({k:report[k] for k in ("historical_mismatches","counts","group_counts")},indent=2))
