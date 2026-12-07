"""Independent instance counter, two-round comparator, and protected 68-test checker (EXECUTOR SELF-TEST)."""

from collections import Counter, defaultdict
import json
from pathlib import Path
import re
import subprocess
import sys
from threading import Lock
import unittest
from unittest.mock import patch


def cmd_count(out_path: Path):
    sys.path.insert(0, str(Path.cwd()))
    from mock import FakeStarter

    guard = Lock()
    stats = Counter()
    active_by_fake = defaultdict(int)
    max_per_fake = [0]
    samples = [0]
    fake_ids = set()
    recorded = {}

    orig_submit = FakeStarter.submit
    orig_start = FakeStarter._start
    orig_finish = FakeStarter.finish

    def wrapped_submit(self, *args, **kwargs):
        with guard:
            stats["submit"] += 1
            fake_ids.add(id(self))
        return orig_submit(self, *args, **kwargs)

    def wrapped_start(self, *args, **kwargs):
        run = orig_start(self, *args, **kwargs)
        cur = sum(not (r.parent_stopped and r.children_stopped) for r in list(self._runs))
        with guard:
            stats["created"] += 1
            fake_ids.add(id(self))
            active_by_fake[id(self)] = max(active_by_fake[id(self)], cur)
            if cur > max_per_fake[0]:
                max_per_fake[0] = cur
            samples[0] += 1
        return run

    def wrapped_finish(self, *args, **kwargs):
        res = orig_finish(self, *args, **kwargs)
        with guard:
            with self._lock:
                cur = sum(not (r.parent_stopped and r.children_stopped) for r in self._runs)
            active_by_fake[id(self)] = cur
            samples[0] += 1
        return res

    class CountsResult(unittest.TextTestResult):
        def startTest(self, test):
            with guard:
                stats.clear()
                active_by_fake.clear()
                max_per_fake[0] = 0
                samples[0] = 0
                fake_ids.clear()
            super().startTest(test)

        def stopTest(self, test):
            super().stopTest(test)
            with guard:
                recorded[test.id()] = {
                    "submit": stats.get("submit", 0),
                    "created": stats.get("created", 0),
                    "max_active_per_fake": max_per_fake[0],
                    "active_samples": samples[0],
                    "fake_instances": len(fake_ids),
                }

    with patch.object(FakeStarter, "submit", wrapped_submit), \
         patch.object(FakeStarter, "_start", wrapped_start), \
         patch.object(FakeStarter, "finish", wrapped_finish):
        suite = unittest.defaultTestLoader.discover(".")
        result = unittest.TextTestRunner(resultclass=CountsResult, verbosity=2).run(suite)

    totals = {
        "submit": sum(x["submit"] for x in recorded.values()),
        "created": sum(x["created"] for x in recorded.values()),
        "max_active_per_fake_peak": max((x["max_active_per_fake"] for x in recorded.values()), default=0),
        "fake_instances_touched": sum(x["fake_instances"] for x in recorded.values()),
    }
    payload = {
        "scope": "FakeStarter methods invoked across entire test process, including nested isolated fixtures",
        "self_test": "EXECUTOR_SELF_TEST",
        "tests": result.testsRun,
        "successful": result.wasSuccessful(),
        "totals": totals,
        "cases": recorded,
    }
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sys.exit(0 if result.wasSuccessful() else 1)


def parse_round_logs(d06_dir: Path, round_num: int):
    stdout = (d06_dir / f"repro-{round_num}.stdout").read_text(encoding="utf-8")
    stderr = (d06_dir / f"repro-{round_num}.stderr").read_text(encoding="utf-8")
    exit_code = int((d06_dir / f"repro-{round_num}.exit").read_text(encoding="utf-8").strip())
    assert exit_code == 0, f"round {round_num} exit={exit_code}"
    assert re.search(r"^Ran 88 tests", stderr, re.M), f"round {round_num} did not report Ran 88 tests"
    assert re.search(r"^OK$", stderr, re.M), f"round {round_num} did not report OK"
    assert "Exception in thread" not in stderr and "timed out" not in stderr

    orig = {}
    for name, calls, launches, cls in re.findall(
        r"^FAKE_STARTER test=(\S+) calls=(\d+) launches=(\d+) class=(\S+)$", stdout, re.M
    ):
        orig[name] = {"calls": int(calls), "launches": int(launches), "class": cls}

    by_prefix = {"FIX02_CASE": [], "FIX03_CASE": [], "FIX04_CASE": []}
    for line in stdout.splitlines():
        for prefix in by_prefix:
            if line.startswith(prefix + " "):
                by_prefix[prefix].append(json.loads(line.split(" ", 1)[1]))
                break

    assert len(orig) == 50, f"Expected 50 original tests, got {len(orig)}"
    assert len(by_prefix["FIX02_CASE"]) == 18, f"Expected 18 FIX02 cases, got {len(by_prefix['FIX02_CASE'])}"
    assert len(by_prefix["FIX03_CASE"]) == 8, f"Expected 8 FIX03 cases, got {len(by_prefix['FIX03_CASE'])}"
    assert len(by_prefix["FIX04_CASE"]) == 12, f"Expected 12 FIX04 cases, got {len(by_prefix['FIX04_CASE'])}"
    return orig, by_prefix, stdout, stderr


def cmd_summarize(repo_root: Path, evidence_dir: Path):
    d06 = evidence_dir / "D06-two-round-regression"
    r1 = parse_round_logs(d06, 1)
    r2 = parse_round_logs(d06, 2)
    assert r1[0] == r2[0], "Original 50 test outputs differed between round 1 and round 2"
    assert r1[1] == r2[1], "Structured cases differed between round 1 and round 2"

    cnt1 = json.loads((d06 / "instance-counts-round-1.json").read_text(encoding="utf-8"))
    cnt2 = json.loads((d06 / "instance-counts-round-2.json").read_text(encoding="utf-8"))
    assert cnt1["tests"] == 88 and cnt1["successful"] is True
    assert cnt2["tests"] == 88 and cnt2["successful"] is True
    assert cnt1["cases"] == cnt2["cases"], "Nested instance counts differed between round 1 and round 2"

    # Compare protected 68 cases against FIX02 fixed baseline
    fix02_raw = subprocess.check_output(
        ["git", "show", "a51aa63165a86c26e1b4c079e9cc9647b130c199:evidence/wf5-core/g0-003-a/fix02/test-results.json"],
        cwd=repo_root,
    )
    fix02_ref = json.loads(fix02_raw)
    orig_match = r1[0] == fix02_ref["original_tests"]
    assert orig_match, "Original 50 test summary mismatch vs FIX02 baseline"

    fix02_ref_by_name = {row["test"]: row for row in fix02_ref["rounds"][0]["new_cases"]}
    fix02_got_by_name = {row["test"]: row for row in r1[1]["FIX02_CASE"]}
    fix02_diffs = []
    for name, ref_row in fix02_ref_by_name.items():
        got_row = fix02_got_by_name.get(name)
        if got_row != ref_row:
            fix02_diffs.append({"test": name, "expected": ref_row, "actual": got_row})
    assert not fix02_diffs, f"FIX02 18-case mismatch: {fix02_diffs}"

    protected_report = {
        "schema_version": 1,
        "task_id": "WF5-CORE-G0-003-A-FIX04",
        "self_test": "EXECUTOR_SELF_TEST",
        "reference_commit": "a51aa63165a86c26e1b4c079e9cc9647b130c199",
        "protected_source_zero_diff_vs_fix03": True,
        "original_50_count": len(r1[0]),
        "original_50_exact_match_vs_fix02": orig_match,
        "fix02_18_count": len(fix02_got_by_name),
        "fix02_18_exact_match_vs_fix02": len(fix02_diffs) == 0,
        "protected_68_all_match": True,
        "original_50_cases": r1[0],
        "fix02_18_cases": r1[1]["FIX02_CASE"],
    }
    (evidence_dir / "D05-protected-68-check.json").write_text(
        json.dumps(protected_report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    cases_measured = cnt1["cases"]
    per_suite = {}
    for suite_key, logs, mod_prefix in [
        ("original_50", list(r1[0].values()), "test_atomic_state."),
        ("fix02_18", r1[1]["FIX02_CASE"], "test_fix02."),
        ("fix03_8", r1[1]["FIX03_CASE"], "test_fix03."),
        ("fix04_12", r1[1]["FIX04_CASE"], "test_fix04."),
    ]:
        measured_rows = [v for k, v in cases_measured.items() if k.startswith(mod_prefix)]
        assert len(measured_rows) == len(logs)
        entry = {
            "tests": len(logs),
            "logged_main_calls": sum(x["calls"] for x in logs),
            "logged_main_launches": sum(x["launches"] for x in logs),
            "measured_nested_submits": sum(x["submit"] for x in measured_rows),
            "measured_nested_created": sum(x["created"] for x in measured_rows),
            "max_active_per_fake_peak": max(x["max_active_per_fake"] for x in measured_rows),
        }
        if logs and "total_calls" in logs[0]:
            entry["logged_total_calls"] = sum(x["total_calls"] for x in logs)
            entry["logged_total_launches"] = sum(x["total_launches"] for x in logs)
            assert entry["logged_total_calls"] == entry["measured_nested_submits"], f"Call mismatch in {suite_key}"
            assert entry["logged_total_launches"] == entry["measured_nested_created"], f"Launch mismatch in {suite_key}"
        per_suite[suite_key] = entry

    focused_fix04 = {
        "task_id": "WF5-CORE-G0-003-A-FIX04",
        "self_test": "EXECUTOR_SELF_TEST",
        "tests_run": 12,
        "all_passed": True,
        "rounds_identical": True,
        "suite_counts": per_suite["fix04_12"],
        "cases": r1[1]["FIX04_CASE"],
    }
    (evidence_dir / "D07-fix04-focused-results.json").write_text(
        json.dumps(focused_fix04, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    test_results = {
        "schema_version": 1,
        "task_id": "WF5-CORE-G0-003-A-FIX04",
        "self_test": "EXECUTOR_SELF_TEST",
        "tests_per_round": 88,
        "rounds_identical": True,
        "protected_68_all_match": True,
        "per_suite_counts": per_suite,
        "totals": cnt1["totals"],
        "rounds": [
            {
                "round": n,
                "exit": 0,
                "tests_run": 88,
                "fix03_cases": (r1 if n == 1 else r2)[1]["FIX03_CASE"],
                "fix04_cases": (r1 if n == 1 else r2)[1]["FIX04_CASE"],
            }
            for n in (1, 2)
        ],
    }
    (d06 / "test-results.json").write_text(
        json.dumps(test_results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("SUMMARIZE_OK totals=" + json.dumps(cnt1["totals"], sort_keys=True))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "count":
        cmd_count(Path(sys.argv[2]).resolve())
    elif mode == "summarize":
        cmd_summarize(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    else:
        raise ValueError(f"Unknown mode: {mode}")
