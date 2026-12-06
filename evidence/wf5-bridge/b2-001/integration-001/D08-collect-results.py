import hashlib
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parent
history = root.parent
repo = root.parents[3]
experiment = Path("experiments/wf5-bridge-b2")

def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write_json(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

def semantic_hash(value):
    representation = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(representation.encode("utf-8")).hexdigest()

def parse_tap(path):
    tap = path.read_text(encoding="utf-8")
    directives = re.findall(r"^(ok|not ok) (\d+) - (.+)$", tap, re.M)
    summaries = {key: int(value) for key, value in re.findall(
        r"^# (tests|suites|pass|fail|cancelled|skipped|todo) (\d+)$", tap, re.M)}
    assert len(directives) == summaries["tests"]
    assert len({name for _, _, name in directives}) == len(directives)
    assert [int(index) for _, index, _ in directives] == list(range(1, len(directives) + 1))
    cases = []
    for line in tap.splitlines():
        m = re.match(r"^# (B2_RESULT|FIX01_RESULT) (.*)$", line)
        if m:
            cases.append(json.loads(re.sub(r"\\([\\#])", r"\1", m[2])))
    assert len(cases) == len({row["name"] for row in cases})
    return directives, summaries, {row["name"]: row for row in cases}

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

fixed = read_json(history / "fix01/test-results.json")
agy = read_json(history / "agy-002/D04-independent-test-results.json")
baseline = {row["name"]: row for row in fixed["rounds"][0]["cases"]}
assert baseline == {row["name"]: row for row in fixed["rounds"][1]["cases"]}
for prior in agy["rounds"]:
    comparable = {row["name"]: {k: row[k] for k in ("name", "counters", "details", "decisions", "entries", "events") if k in row}
                  for row in prior["cases"]}
    assert comparable == baseline
old = read_json(history / "agy-002/D04-original-42-preservation.json")
assert old["total_original_cases"] == 42
_, original_summary, original_rows = parse_tap(history / "fix01/original-42.tap")
assert original_summary["tests"] == 42 and original_summary["pass"] == 42
assert set(original_rows) == {name for name in baseline if name.startswith("B2-")}
for name, row in original_rows.items():
    assert row["counters"] == baseline[name]["counters"]
    assert row.get("details") == baseline[name].get("details")
source_hashes = {}
for file in ("test/b2.test.ts", "test/fix01.test.ts", "test/fixtures.ts", "test/restart-child.ts"):
    path = experiment / file
    previous = subprocess.check_output(["git", "-C", str(repo), "show",
        "06eb9ce04e0aac9499aee8243e4235a40f9ec87d:" + path.as_posix()])
    assert (repo / path).read_bytes() == previous
    source_hashes[path.as_posix()] = sha(repo / path)
fixture_hash = sha(root / "D04-fixtures.json")
rounds = []
for number in (1, 2):
    directory = root / "D07-runs" / f"round-{number}"
    directive, summary, recorded = parse_tap(directory / "suite.tap")
    assert recorded == baseline
    assert summary == {"tests": 88, "suites": 0, "pass": 88, "fail": 0,
                                       "cancelled": 0, "skipped": 0, "todo": 0}
    assert (directory / "fixture.sha256").read_text().strip() == fixture_hash
    assert not any((directory / f).stat().st_size for f in ("schema.stderr", "suite.stderr", "generation.stderr"))
    exits = read_json(directory / "exits.json")
    assert exits == {"generation": 0, "schema": 0, "suite": 0}
    rows = []
    for status, index, name in directive:
        group = ("B2-ORIGINAL" if name.startswith("B2-") else
                 "FIX01-ADDITION" if name.startswith("FIX01-") else "INTEGRATION")
        assert status == "ok"
        row = {"index": int(index), "name": name, "group": group, "status": "PASS"}
        if group == "INTEGRATION":
            assert re.match(r"^INT-[A-U] ", name)
            row["coverage_id"] = name[4]
        else:
            assert name in baseline
            row["historical_semantic_sha256"] = semantic_hash(recorded[name])
            row["counters"] = recorded[name]["counters"]
        rows.append(row)
    assert sum(row["group"] == "B2-ORIGINAL" for row in rows) == 42
    assert sum(row["group"] == "FIX01-ADDITION" for row in rows) == 25
    assert sorted(row["coverage_id"] for row in rows if row["group"] == "INTEGRATION") == list("ABCDEFGHIJKLMNOPQRSTU")
    rounds.append({"round": number, "exits": exits, "summary": summary,
                   "schema": read_json(directory / "schema.stdout.json"),
                   "tap_sha256": sha(directory / "suite.tap"), "cases": rows})
assert rounds[0]["cases"] == rounds[1]["cases"]

write_json(root / "D06-preservation.json", {
    "fix01_commit": "06eb9ce04e0aac9499aee8243e4235a40f9ec87d",
    "agy002_commit": "eac9b7de9497e35da0b24c8c9f00693256d4e5cc",
    "comparison_fields": ["name", "counters", "details", "decisions", "entries", "events"],
    "source_files_unchanged": source_hashes,
    "original_pre_fix01_names_counters_details_unchanged": True,
    "original_b2": 42, "fix01_additions": 25,
    "compared_per_round": 67, "mismatches": 0,
    "historical_result_hashes": {name: semantic_hash(result) for name, result in baseline.items()},
    "historical_aggregate": fixed["per_round_totals"],
})
write_json(root / "D08-results.json", {
    "fixed_parent": "4b8b92226e727385abc288f994b86e51ee0e4cef",
    "fixture_sha256_both_rounds": fixture_hash,
    "round_test_rows_equal": True,
    "tsc_status": "UNVERIFIED",
    "rounds": rounds,
})
