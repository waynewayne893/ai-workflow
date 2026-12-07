"""Run unmodified REVIEW-004, REVIEW-003, AGY-001, and AGY-002 historical compatibility replays against isolated FIX05 (EXECUTOR SELF-TEST)."""

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys


REPO_ROOT = Path(__file__).resolve().parents[5]
EVIDENCE_DIR = Path(__file__).resolve().parents[1]
REPLAYS_DIR = EVIDENCE_DIR / "historical-replays"
BASE_COMMIT = "87b94eff015c24b626a8ef51102901607fc1d9a2"
SCRATCH_ROOT = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-core-g0-003-a-fix05/historical-replay-work"
)

SOURCES = {
    "agy001": (
        "04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a",
        "evidence/wf5-core/g0-003-a/agy-001/D04-D07-counterexamples/independent_counterexamples.py",
    ),
    "agy002_d05_d07": (
        "2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e",
        "evidence/wf5-core/g0-003-a/agy-002/D05-D07-regression-suite/verify_d05_d07.py",
    ),
    "agy002_p03_p05": (
        "2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e",
        "evidence/wf5-core/g0-003-a/agy-002/D09-boundary-characterization/test_agy2_p03_p05.py",
    ),
    "review003_same_core": (
        "6f96981429eccca6649f08ba0abd6b36a9530f78",
        "evidence/wf5-core/g0-003-a/review-003/verify_same_core.py",
    ),
    "review004_lifecycle": (
        "5d8500a846a11ff5f0f14341078f20de12b35a59",
        "evidence/wf5-core/g0-003-a/review-004/verify-lifecycle.py",
    ),
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def scrub(obj):
    if isinstance(obj, dict):
        return {
            k: scrub(v)
            for k, v in obj.items()
            if k not in {"epoch", "elapsed_seconds", "runtime_epoch", "sender", "admission_id", "observed_at"}
        }
    if isinstance(obj, list):
        return [scrub(v) for v in obj]
    if isinstance(obj, str):
        return re.sub(r"\b[a-f0-9]{32}\b", "<synthetic-id>", obj)
    return obj


def prepare_isolated_target():
    if SCRATCH_ROOT.exists():
        shutil.rmtree(SCRATCH_ROOT)
    SCRATCH_ROOT.mkdir(parents=True)

    repo_copy = SCRATCH_ROOT / "repo"
    repo_copy.mkdir()
    tar_bytes = subprocess.check_output(["git", "archive", BASE_COMMIT], cwd=REPO_ROOT)
    subprocess.run(["tar", "-xf", "-"], cwd=repo_copy, input=tar_bytes, check=True)
    subprocess.run(["git", "apply", "--whitespace=error", str(EVIDENCE_DIR / "FIX05.patch")], cwd=repo_copy, check=True)
    proto_dir = repo_copy / "prototypes/g0-003-atomic-state-mock"
    subprocess.run(["sha256sum", "-c", "SHA256SUMS"], cwd=proto_dir, check=True, stdout=subprocess.DEVNULL)

    scripts_dir = SCRATCH_ROOT / "scripts"
    scripts_dir.mkdir()
    script_paths = {}
    script_hashes = {}
    for key, (commit, rel_path) in SOURCES.items():
        raw = subprocess.check_output(["git", "show", f"{commit}:{rel_path}"], cwd=REPO_ROOT)
        dest = scripts_dir / Path(rel_path).name
        dest.write_bytes(raw)
        script_paths[key] = dest
        script_hashes[key] = hashlib.sha256(raw).hexdigest()

    return proto_dir, script_paths, script_hashes


def run_relocated_main(source_script: Path, proto_dir: Path, out_dir: Path, globals_patch: dict):
    harness = """
import json, runpy, sys
from pathlib import Path

source = Path(sys.argv[1]).resolve()
proto = Path(sys.argv[2]).resolve()
out_dir = Path(sys.argv[3]).resolve()
patches = json.loads(sys.argv[4])

sys.path.insert(0, str(proto))
ns = runpy.run_path(str(source))
main = ns["main"]
import atomic_state, mock
assert Path(atomic_state.__file__).resolve().parent == proto, atomic_state.__file__
assert Path(mock.__file__).resolve().parent == proto, mock.__file__
for k, v in patches.items():
    main.__globals__[k] = Path(v)
out_dir.mkdir(parents=True, exist_ok=True)
main()
"""
    return subprocess.run(
        [sys.executable, "-B", "-c", harness, str(source_script), str(proto_dir), str(out_dir), json.dumps(globals_patch)],
        cwd=proto_dir,
        text=True,
        capture_output=True,
    )


def main():
    REPLAYS_DIR.mkdir(parents=True, exist_ok=True)
    proto_dir, script_paths, script_hashes = prepare_isolated_target()
    target_before = {
        fn: sha256_file(proto_dir / fn)
        for fn in ("atomic_state.py", "mock.py", "test_atomic_state.py", "test_fix02.py", "test_fix03.py", "test_fix04.py", "test_fix05.py")
    }

    # 1. Unmodified REVIEW-004 verify-lifecycle.py run TWICE
    lc_rounds = []
    for n in (1, 2):
        pr_lc = subprocess.run(
            [sys.executable, "-B", str(script_paths["review004_lifecycle"])],
            cwd=proto_dir,
            env={**os.environ, "PYTHONPATH": str(proto_dir)},
            text=True,
            capture_output=True,
        )
        (REPLAYS_DIR / f"after-verify-lifecycle-{n}.json").write_text(pr_lc.stdout, encoding="utf-8")
        (REPLAYS_DIR / f"after-verify-lifecycle-{n}.stderr").write_text(pr_lc.stderr, encoding="utf-8")
        (REPLAYS_DIR / f"after-verify-lifecycle-{n}.exit").write_text(f"{pr_lc.returncode}\n", encoding="utf-8")
        assert pr_lc.returncode == 0, f"verify-lifecycle round {n} failed: {pr_lc.stderr}"
        rows = {row["id"]: row for row in json.loads(pr_lc.stdout)}
        assert len(rows) == 9
        for entry in ("reconcile", "cancel", "event"):
            r = rows[f"C04-after-admission-{entry}"]
            assert r["bounded_safety"] == "HELD", (n, entry, r)
            assert r["release"]["status"] == "Denied" and "needs reconciliation" in r["release"]["detail"], (n, entry, r)
            assert r["successor"] is None and r["fake_final"] == [1, 1], (n, entry, r)
            assert r["after_interruption"]["unconfirmed"] == 1 and r["after_interruption"]["active"] == 0, (n, entry, r)
        assert rows["C04-before-acquisition-control"]["final"]["ownership"] == "RELEASED"
        assert rows["C01-acquired-before-persistence"]["release"]["status"] == "Denied"
        lc_rounds.append(scrub(rows))
    assert lc_rounds[0] == lc_rounds[1], "verify-lifecycle rounds differed"

    # 2. Unmodified REVIEW-003 verify_same_core.py raw run + companion semantic script
    pr_r3_raw = subprocess.run(
        [sys.executable, "-B", str(script_paths["review003_same_core"])],
        cwd=proto_dir,
        env={**os.environ, "PYTHONPATH": str(proto_dir)},
        text=True,
        capture_output=True,
    )
    (REPLAYS_DIR / "after-review003-raw.stdout").write_text(pr_r3_raw.stdout, encoding="utf-8")
    (REPLAYS_DIR / "after-review003-raw.stderr").write_text(pr_r3_raw.stderr, encoding="utf-8")
    (REPLAYS_DIR / "after-review003-raw.exit").write_text(f"{pr_r3_raw.returncode}\n", encoding="utf-8")
    # Expect old NONSTORAGE-EXCEPTION line `assert evidence["status"] == "ValueError" and after["unconfirmed"] == 0`
    # to fail because FIX05 preserves post-admission ValueError evidence in _unconfirmed_evidence!
    assert pr_r3_raw.returncode != 0
    assert "nonstorage_exception" in pr_r3_raw.stderr

    pr_r3_sem = subprocess.run(
        [
            sys.executable,
            "-B",
            str(EVIDENCE_DIR / "scripts/verify_review003_semantics_on_fix05.py"),
            str(script_paths["review003_same_core"]),
            str(proto_dir),
        ],
        cwd=proto_dir,
        text=True,
        capture_output=True,
    )
    (REPLAYS_DIR / "after-review003-semantics.json").write_text(pr_r3_sem.stdout, encoding="utf-8")
    (REPLAYS_DIR / "after-review003-semantics.stderr").write_text(pr_r3_sem.stderr, encoding="utf-8")
    (REPLAYS_DIR / "after-review003-semantics.exit").write_text(f"{pr_r3_sem.returncode}\n", encoding="utf-8")
    assert pr_r3_sem.returncode == 0, f"verify_review003_semantics failed: {pr_r3_sem.stderr}"
    sem_rows = {row["id"]: row for row in json.loads(pr_r3_sem.stdout)}
    assert sem_rows["R03-T06-ACQUIRED"]["bounded_safety_assertion"] == "NOT_REPRODUCED"
    assert sem_rows["CONTROL-RELEASE-FIRST"]["release"]["status"] == "RETURNED" and sem_rows["CONTROL-RELEASE-FIRST"]["observe_calls"] == 0
    assert sem_rows["NONSTORAGE-EXCEPTION-POST-ADMISSION-FIX05"]["final"]["blocked"] == 1
    assert sem_rows["NONSTORAGE-EXCEPTION-BEFORE-ACQUISITION-FIX05"]["final"]["owner"] == "RELEASED"

    # 3. Unmodified AGY-001 28 scenarios
    agy001_out = SCRATCH_ROOT / "out-agy001"
    (agy001_out / "D04-D07-counterexamples").mkdir(parents=True)
    p1 = run_relocated_main(
        script_paths["agy001"],
        proto_dir,
        agy001_out,
        {"CE_TARGET": str(proto_dir), "OUT": str(agy001_out)},
    )
    (REPLAYS_DIR / "replay-agy001-28.stdout").write_text(p1.stdout, encoding="utf-8")
    (REPLAYS_DIR / "replay-agy001-28.stderr").write_text(p1.stderr, encoding="utf-8")
    (REPLAYS_DIR / "replay-agy001-28.exit").write_text(f"{p1.returncode}\n", encoding="utf-8")
    assert p1.returncode == 0, f"AGY-001 failed: {p1.stderr}"
    agy001_data = json.loads((agy001_out / "D04-D07-counterexamples/counterexamples-results.json").read_text(encoding="utf-8"))
    (REPLAYS_DIR / "replay-agy001-28.results.json").write_text(
        json.dumps(agy001_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    fix02_agy = json.loads(
        subprocess.check_output(
            ["git", "show", "a51aa63165a86c26e1b4c079e9cc9647b130c199:evidence/wf5-core/g0-003-a/fix02/agy-after.json"],
            cwd=REPO_ROOT,
        )
    )
    ref_map = {x["id"]: x for x in fix02_agy["scenarios"]}
    got_map = {x["id"]: x for x in agy001_data["scenarios"]}
    assert len(ref_map) == len(got_map) == 28 and list(ref_map) == list(got_map)
    comparison = []
    for k in ref_map:
        ref_s = scrub(ref_map[k]["summary"])
        got_s = scrub(got_map[k]["summary"])
        assert ref_s == got_s, f"AGY-001 mismatch {k}: {got_s} != {ref_s}"
        comparison.append({"id": k, "summary_matches": True, "summary": got_s})
    for k in ("D05-02", "D05-03", "D05-04"):
        st = got_map[k]["state"]
        assert (st["fake_intake_calls"], st["created_synthetic_instances"]) == (1, 1)
        snap = st["snapshots"]["project:task"]
        assert snap["owner"]["state"] == "RELEASE_PENDING" and snap["owner"]["dispatch_id"] == "dispatch-1"
        assert snap["intent"]["blocked"] == 1
    assert all(not row["release_ok"] for row in got_map["D06-C2"]["summary"].values())
    (REPLAYS_DIR / "replay-agy001-28.comparison.json").write_text(
        json.dumps({"scenarios_total": 28, "summary_matches": 28, "cases": comparison}, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    # 4. Unmodified AGY-002 D05-D07 deep suite (16 cases)
    d05_out = SCRATCH_ROOT / "out-d05"
    p2 = run_relocated_main(
        script_paths["agy002_d05_d07"],
        proto_dir,
        d05_out,
        {"TARGET_DIR": str(proto_dir), "SUITE_OUT": str(d05_out)},
    )
    (REPLAYS_DIR / "replay-agy002-d05-d07.stdout").write_text(p2.stdout, encoding="utf-8")
    (REPLAYS_DIR / "replay-agy002-d05-d07.stderr").write_text(p2.stderr, encoding="utf-8")
    (REPLAYS_DIR / "replay-agy002-d05-d07.exit").write_text(f"{p2.returncode}\n", encoding="utf-8")
    assert p2.returncode == 0, f"AGY-002 d05_d07 failed: {p2.stderr}"
    d05_data = json.loads((d05_out / "d05_d07_results.json").read_text(encoding="utf-8"))
    assert d05_data["case_count"] == 16
    (REPLAYS_DIR / "replay-agy002-d05-d07.results.json").write_text(
        json.dumps(d05_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (REPLAYS_DIR / "replay-agy002-d05-d07.meta.json").write_text(
        json.dumps(
            {
                "replay": "agy002-d05-d07",
                "source_commit": SOURCES["agy002_d05_d07"][0],
                "script": SOURCES["agy002_d05_d07"][1],
                "script_sha256": script_hashes["agy002_d05_d07"],
                "exit_code": p2.returncode,
                "case_count": d05_data["case_count"],
                "target_hashes": d05_data["hashes"],
                "self_test": "EXECUTOR_SELF_TEST",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    # 5. Unmodified AGY-002 P03-P05 boundary characterization (3 scenarios)
    p03_out = SCRATCH_ROOT / "out-p03"
    p3 = run_relocated_main(
        script_paths["agy002_p03_p05"],
        proto_dir,
        p03_out,
        {"TARGET_DIR": str(proto_dir), "D09_OUT": str(p03_out)},
    )
    (REPLAYS_DIR / "replay-agy002-p03-p05.stdout").write_text(p3.stdout, encoding="utf-8")
    (REPLAYS_DIR / "replay-agy002-p03-p05.stderr").write_text(p3.stderr, encoding="utf-8")
    (REPLAYS_DIR / "replay-agy002-p03-p05.exit").write_text(f"{p3.returncode}\n", encoding="utf-8")
    assert p3.returncode == 0, f"AGY-002 p03_p05 failed: {p3.stderr}"
    p03_data = json.loads((p03_out / "p03_p05_results.json").read_text(encoding="utf-8"))
    assert set(p03_data["scenarios"].keys()) == {"AGY2-P03", "AGY2-P04", "AGY2-P05"}
    (REPLAYS_DIR / "replay-agy002-p03-p05.results.json").write_text(
        json.dumps(p03_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (REPLAYS_DIR / "replay-agy002-p03-p05.meta.json").write_text(
        json.dumps(
            {
                "replay": "agy002-p03-p05",
                "source_commit": SOURCES["agy002_p03_p05"][0],
                "script": SOURCES["agy002_p03_p05"][1],
                "script_sha256": script_hashes["agy002_p03_p05"],
                "exit_code": p3.returncode,
                "scenarios": sorted(p03_data["scenarios"].keys()),
                "target_hashes": p03_data["hashes"],
                "self_test": "EXECUTOR_SELF_TEST",
            },
            indent=2,
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )

    target_after = {fn: sha256_file(proto_dir / fn) for fn in target_before}
    assert target_before == target_after
    print("FIX05_HISTORICAL_REPLAYS_OK lifecycle_x2=9/9_HELD rev003_sem=7/7 agy001=28/28 agy002_d05_d07=16 agy002_p03_p05=3")


if __name__ == "__main__":
    main()
