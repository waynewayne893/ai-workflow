"""Independent C6 instance measurement, two-round comparator, and protected 68-test checker for FIX05 (EXECUTOR SELF-TEST)."""

from collections import Counter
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

    gate = Lock()
    summary = {}
    touched = set()
    constructed = set()
    counts = Counter()
    peak = Counter()

    orig_construct = FakeStarter.__init__
    orig_submit = FakeStarter.submit
    orig_start = FakeStarter._start
    orig_finish = FakeStarter.finish

    def created_fake(self, *args, **kwargs):
        orig_construct(self, *args, **kwargs)
        with gate:
            constructed.add(id(self))

    def submit_count(self, *args, **kwargs):
        with gate:
            counts["submit"] += 1
            touched.add(id(self))
        return orig_submit(self, *args, **kwargs)

    def sample(fake, point):
        # Caller holds fake._lock. Active includes unresolved descendants.
        active = Counter(
            r.request.grant.intent.task
            for r in fake._runs
            if not (r.parent_stopped and r.children_stopped)
        )
        with gate:
            counts[point] += 1
            total = sum(active.values())
            peak["per_fake"] = max(peak["per_fake"], total)
            for n in active.values():
                peak["per_task_per_fake"] = max(peak["per_task_per_fake"], n)

    def start_count(self, *args, **kwargs):
        run = orig_start(self, *args, **kwargs)
        with gate:
            counts["created"] += 1
            touched.add(id(self))
        sample(self, "creation_samples")
        return run

    def finish_sample(self, *args, **kwargs):
        res = orig_finish(self, *args, **kwargs)
        with self._lock:
            sample(self, "finish_samples")
        return res

    class Result(unittest.TextTestResult):
        def startTest(self, test):
            with gate:
                touched.clear()
                constructed.clear()
                counts.clear()
                peak.clear()
            super().startTest(test)

        def stopTest(self, test):
            super().stopTest(test)
            with gate:
                summary[test.id()] = {
                    "submit": counts.get("submit", 0),
                    "created": counts.get("created", 0),
                    "creation_samples": counts.get("creation_samples", 0),
                    "finish_samples": counts.get("finish_samples", 0),
                    "fake_instances_touched": len(touched),
                    "fake_constructed": len(constructed),
                    "max_active_per_fake": peak.get("per_fake", 0),
                    "max_active_per_task_per_fake": peak.get("per_task_per_fake", 0),
                }

    with patch.object(FakeStarter, "__init__", created_fake), \
         patch.object(FakeStarter, "submit", submit_count), \
         patch.object(FakeStarter, "_start", start_count), \
         patch.object(FakeStarter, "finish", finish_sample):
        suite = unittest.defaultTestLoader.discover(".")
        result = unittest.TextTestRunner(resultclass=Result, verbosity=2).run(suite)

    totals = {
        k: sum(x.get(k, 0) for x in summary.values())
        for k in (
            "submit",
            "created",
            "fake_instances_touched",
            "fake_constructed",
            "creation_samples",
            "finish_samples",
        )
    }
    controlled = [v for name, v in summary.items() if ".test_N0" not in name]
    neg_n02 = summary.get(
        "test_atomic_state.AtomicMockTests.test_N02_split_check_and_unconditional_admission_double_starts", {}
    )
    controlled_maxima = {
        k: max((v[k] for v in controlled), default=0)
        for k in ("max_active_per_fake", "max_active_per_task_per_fake")
    }
    neg_maxima = {
        "max_active_per_fake": neg_n02.get("max_active_per_fake", 0),
        "max_active_per_task_per_fake": neg_n02.get("max_active_per_task_per_fake", 0),
    }

    payload = {
        "scope": "single process; nested fixtures; actual create and finish samples; partitioned by Fake and Task",
        "self_test": "EXECUTOR_SELF_TEST",
        "tests": result.testsRun,
        "successful": result.wasSuccessful(),
        "totals": totals,
        "controlled_maxima": controlled_maxima,
        "negative_control_n02_maxima": neg_maxima,
        "cases": summary,
    }
    out_path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    sys.exit(0 if result.wasSuccessful() else 1)


def parse_round(d06_dir: Path, n: int):
    stdout = (d06_dir / f"repro-{n}.stdout").read_text(encoding="utf-8")
    stderr = (d06_dir / f"repro-{n}.stderr").read_text(encoding="utf-8")
    rc = int((d06_dir / f"repro-{n}.exit").read_text(encoding="utf-8").strip())
    assert rc == 0, f"round {n} exit {rc}"
    assert re.search(r"^Ran 102 tests", stderr, re.M), f"round {n} missing Ran 102 tests"
    assert re.search(r"^OK$", stderr, re.M), f"round {n} missing OK"
    assert "Exception in thread" not in stderr and "timed out" not in stderr

    orig = {
        name: {"calls": int(calls), "launches": int(launches), "class": cls}
        for name, calls, launches, cls in re.findall(
            r"^FAKE_STARTER test=(\S+) calls=(\d+) launches=(\d+) class=(\S+)$", stdout, re.M
        )
    }
    by_prefix = {"FIX02_CASE": [], "FIX03_CASE": [], "FIX04_CASE": [], "FIX05_CASE": []}
    for line in stdout.splitlines():
        for prefix in by_prefix:
            if line.startswith(prefix + " "):
                by_prefix[prefix].append(json.loads(line.split(" ", 1)[1]))
                break

    assert len(orig) == 50, len(orig)
    assert len(by_prefix["FIX02_CASE"]) == 18, len(by_prefix["FIX02_CASE"])
    assert len(by_prefix["FIX03_CASE"]) == 8, len(by_prefix["FIX03_CASE"])
    assert len(by_prefix["FIX04_CASE"]) == 12, len(by_prefix["FIX04_CASE"])
    assert len(by_prefix["FIX05_CASE"]) == 14, len(by_prefix["FIX05_CASE"])
    return orig, by_prefix


def cmd_summarize(repo_root: Path, evidence_dir: Path):
    d06 = evidence_dir / "D06-two-round-regression"
    r1 = parse_round(d06, 1)
    r2 = parse_round(d06, 2)
    assert r1 == r2, "Round 1 and Round 2 test logs differed"

    cnt1 = json.loads((d06 / "instance-measurement-round-1.json").read_text(encoding="utf-8"))
    cnt2 = json.loads((d06 / "instance-measurement-round-2.json").read_text(encoding="utf-8"))
    assert cnt1["tests"] == 102 and cnt1["successful"] is True
    assert cnt2["tests"] == 102 and cnt2["successful"] is True
    assert cnt1["cases"] == cnt2["cases"], "Round 1 and Round 2 instance measurements differed"
    assert cnt1["controlled_maxima"] == {"max_active_per_fake": 1, "max_active_per_task_per_fake": 1}, cnt1["controlled_maxima"]
    assert cnt1["negative_control_n02_maxima"] == {"max_active_per_fake": 2, "max_active_per_task_per_fake": 2}, cnt1["negative_control_n02_maxima"]

    fix02_ref = json.loads(
        subprocess.check_output(
            ["git", "show", "a51aa63165a86c26e1b4c079e9cc9647b130c199:evidence/wf5-core/g0-003-a/fix02/test-results.json"],
            cwd=repo_root,
        )
    )
    assert r1[0] == fix02_ref["original_tests"], "Original 50 mismatch"
    ref18 = {row["test"]: row for row in fix02_ref["rounds"][0]["new_cases"]}
    got18 = {row["test"]: row for row in r1[1]["FIX02_CASE"]}
    diffs18 = [n for n, v in ref18.items() if got18.get(n) != v]
    assert not diffs18, f"FIX02 18 mismatch: {diffs18}"

    protected = {
        "schema_version": 1,
        "task_id": "WF5-CORE-G0-003-A-FIX05",
        "self_test": "EXECUTOR_SELF_TEST",
        "reference_commit": "a51aa63165a86c26e1b4c079e9cc9647b130c199",
        "original_50_count": 50,
        "original_50_exact_match_vs_fix02": True,
        "fix02_18_count": 18,
        "fix02_18_exact_match_vs_fix02": True,
        "protected_68_all_match": True,
        "original_50_cases": r1[0],
        "fix02_18_cases": r1[1]["FIX02_CASE"],
    }
    (evidence_dir / "D05-protected-68-check.json").write_text(
        json.dumps(protected, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    measured_cases = cnt1["cases"]
    per_suite = {}
    for key, logs, mod in [
        ("original_50", list(r1[0].values()), "test_atomic_state."),
        ("fix02_18", r1[1]["FIX02_CASE"], "test_fix02."),
        ("fix03_8", r1[1]["FIX03_CASE"], "test_fix03."),
        ("fix04_12", r1[1]["FIX04_CASE"], "test_fix04."),
        ("fix05_14", r1[1]["FIX05_CASE"], "test_fix05."),
    ]:
        rows = [v for k, v in measured_cases.items() if k.startswith(mod)]
        assert len(rows) == len(logs)
        entry = {
            "tests": len(logs),
            "logged_main_calls": sum(x["calls"] for x in logs),
            "logged_main_launches": sum(x["launches"] for x in logs),
            "measured_submit": sum(x["submit"] for x in rows),
            "measured_created": sum(x["created"] for x in rows),
            "fake_instances_touched": sum(x["fake_instances_touched"] for x in rows),
            "fake_constructed": sum(x["fake_constructed"] for x in rows),
            "creation_samples": sum(x["creation_samples"] for x in rows),
            "finish_samples": sum(x["finish_samples"] for x in rows),
            "max_active_per_fake_peak": max(x["max_active_per_fake"] for x in rows),
            "max_active_per_task_per_fake_peak": max(x["max_active_per_task_per_fake"] for x in rows),
        }
        if logs and "total_calls" in logs[0]:
            entry["logged_total_calls"] = sum(x["total_calls"] for x in logs)
            entry["logged_total_launches"] = sum(x["total_launches"] for x in logs)
            assert entry["logged_total_calls"] == entry["measured_submit"], (key, entry)
            assert entry["logged_total_launches"] == entry["measured_created"], (key, entry)
        per_suite[key] = entry

    (evidence_dir / "D07-fix05-focused-results.json").write_text(
        json.dumps(
            {
                "task_id": "WF5-CORE-G0-003-A-FIX05",
                "self_test": "EXECUTOR_SELF_TEST",
                "tests_run": 14,
                "all_passed": True,
                "rounds_identical": True,
                "suite_counts": per_suite["fix05_14"],
                "cases": r1[1]["FIX05_CASE"],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    (d06 / "test-results.json").write_text(
        json.dumps(
            {
                "schema_version": 1,
                "task_id": "WF5-CORE-G0-003-A-FIX05",
                "self_test": "EXECUTOR_SELF_TEST",
                "tests_per_round": 102,
                "rounds_identical": True,
                "protected_68_all_match": True,
                "totals": cnt1["totals"],
                "controlled_maxima": cnt1["controlled_maxima"],
                "negative_control_n02_maxima": cnt1["negative_control_n02_maxima"],
                "per_suite_counts": per_suite,
                "rounds": [
                    {
                        "round": n,
                        "exit": 0,
                        "tests_run": 102,
                        "fix03_cases": r1[1]["FIX03_CASE"],
                        "fix04_cases": r1[1]["FIX04_CASE"],
                        "fix05_cases": r1[1]["FIX05_CASE"],
                    }
                    for n in (1, 2)
                ],
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )
    print("FIX05_SUMMARIZE_OK totals=" + json.dumps(cnt1["totals"], sort_keys=True) + " controlled=" + json.dumps(cnt1["controlled_maxima"], sort_keys=True))


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "count":
        cmd_count(Path(sys.argv[2]).resolve())
    elif mode == "summarize":
        cmd_summarize(Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve())
    else:
        raise ValueError(f"Unknown mode: {mode}")
