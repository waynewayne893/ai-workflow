"""Verify fixed Git inputs, manifests, and reproduce REVIEW004-F01 baseline on unmodified FIX04 (EXECUTOR SELF-TEST)."""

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
BASELINE_DIR = EVIDENCE_DIR / "baseline"
SCRATCH_DIR = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-core-g0-003-a-fix05/baseline"
)

COMMITS = {
    "formal_main": ("ed637c00109c206803b13dba512c190bf22c820f", None),
    "fix02": ("a51aa63165a86c26e1b4c079e9cc9647b130c199", None),
    "fix03": ("5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842", None),
    "review003": ("6f96981429eccca6649f08ba0abd6b36a9530f78", None),
    "fix04": ("87b94eff015c24b626a8ef51102901607fc1d9a2", "6435c948ba0d40c9fe71ba23cc26cb3e9f6132a9"),
    "review004": ("5d8500a846a11ff5f0f14341078f20de12b35a59", "c80b0cd09924f7fa1c57fd6961078167f6ea0172"),
}

HISTORICAL_SCRIPTS = {
    "agy001": ("04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a", "evidence/wf5-core/g0-003-a/agy-001/D04-D07-counterexamples/independent_counterexamples.py"),
    "agy002_d05_d07": ("2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e", "evidence/wf5-core/g0-003-a/agy-002/D05-D07-regression-suite/verify_d05_d07.py"),
    "agy002_p03_p05": ("2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e", "evidence/wf5-core/g0-003-a/agy-002/D09-boundary-characterization/test_agy2_p03_p05.py"),
    "review003_same_core": ("6f96981429eccca6649f08ba0abd6b36a9530f78", "evidence/wf5-core/g0-003-a/review-003/verify_same_core.py"),
    "review004_lifecycle": ("5d8500a846a11ff5f0f14341078f20de12b35a59", "evidence/wf5-core/g0-003-a/review-004/verify-lifecycle.py"),
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def verify_sha256sums_file(sums_path: Path, base_dir: Path) -> int:
    subprocess.run(["sha256sum", "-c", str(sums_path)], cwd=base_dir, check=True, stdout=subprocess.DEVNULL)
    return len([line for line in sums_path.read_text(encoding="utf-8").splitlines() if line.strip()])


def main():
    BASELINE_DIR.mkdir(parents=True, exist_ok=True)
    if SCRATCH_DIR.exists():
        shutil.rmtree(SCRATCH_DIR)
    SCRATCH_DIR.mkdir(parents=True)

    commit_records = {}
    for name, (expected_sha, expected_tree) in COMMITS.items():
        got_sha = subprocess.check_output(["git", "rev-parse", "--verify", f"{expected_sha}^{{commit}}"], cwd=REPO_ROOT, text=True).strip()
        got_tree = subprocess.check_output(["git", "rev-parse", f"{expected_sha}^{{tree}}"], cwd=REPO_ROOT, text=True).strip()
        parents = subprocess.check_output(["git", "rev-list", "--parents", "-n", "1", expected_sha], cwd=REPO_ROOT, text=True).strip().split()[1:]
        assert got_sha == expected_sha
        if expected_tree is not None:
            assert got_tree == expected_tree
        commit_records[name] = {"sha": got_sha, "tree": got_tree, "parents": parents}

    shared_blob = subprocess.check_output(
        ["git", "rev-parse", "87b94eff015c24b626a8ef51102901607fc1d9a2:docs/v5/shared-contract.md"],
        cwd=REPO_ROOT,
        text=True,
    ).strip()
    assert shared_blob == "7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8"
    shared_sha256 = sha256_bytes(
        subprocess.check_output(["git", "cat-file", "-p", shared_blob], cwd=REPO_ROOT)
    )

    fix04_repo = SCRATCH_DIR / "fix04-repo"
    fix04_repo.mkdir()
    subprocess.run(
        ["tar", "-xf", "-"],
        cwd=fix04_repo,
        input=subprocess.check_output(["git", "archive", COMMITS["fix04"][0]], cwd=REPO_ROOT),
        check=True,
    )

    r4_repo = SCRATCH_DIR / "review004-repo"
    r4_repo.mkdir()
    subprocess.run(
        ["tar", "-xf", "-"],
        cwd=r4_repo,
        input=subprocess.check_output(["git", "archive", COMMITS["review004"][0]], cwd=REPO_ROOT),
        check=True,
    )

    proto_dir = fix04_repo / "prototypes/g0-003-atomic-state-mock"
    fix04_ev_dir = fix04_repo / "evidence/wf5-core/g0-003-a/fix04"
    r4_ev_dir = r4_repo / "evidence/wf5-core/g0-003-a/review-004"

    proto_entries = verify_sha256sums_file(proto_dir / "SHA256SUMS", proto_dir)
    fix04_ev_entries = verify_sha256sums_file(fix04_ev_dir / "SHA256SUMS", fix04_repo)
    r4_ev_entries = verify_sha256sums_file(r4_ev_dir / "SHA256SUMS", r4_ev_dir)
    fix04_patch_sha256 = sha256_bytes((fix04_ev_dir / "FIX04.patch").read_bytes())
    assert fix04_patch_sha256 == "da5900187186ea44c067bae64bc98499b509950124871ece91fa0d1e1662fe3e"

    script_hashes = {}
    for key, (commit, rel) in HISTORICAL_SCRIPTS.items():
        raw = subprocess.check_output(["git", "show", f"{commit}:{rel}"], cwd=REPO_ROOT)
        script_hashes[key] = {"commit": commit, "path": rel, "sha256": sha256_bytes(raw)}

    # 1. Run unmodified FIX04 unittest discover in isolated copy (88 tests)
    suite = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-v"],
        cwd=proto_dir,
        text=True,
        capture_output=True,
    )
    (BASELINE_DIR / "before-fix04-suite.stdout").write_text(suite.stdout, encoding="utf-8")
    (BASELINE_DIR / "before-fix04-suite.stderr").write_text(suite.stderr, encoding="utf-8")
    (BASELINE_DIR / "before-fix04-suite.exit").write_text(f"{suite.returncode}\n", encoding="utf-8")
    assert suite.returncode == 0
    m = re.search(r"^Ran (\d+) tests", suite.stderr, re.M)
    assert m and int(m.group(1)) == 88

    # 2. Run unmodified REVIEW-004 verify-lifecycle.py against isolated FIX04 copy
    lc = subprocess.run(
        [sys.executable, "-B", str(r4_ev_dir / "verify-lifecycle.py")],
        cwd=proto_dir,
        env={**os.environ, "PYTHONPATH": str(proto_dir)},
        text=True,
        capture_output=True,
    )
    (BASELINE_DIR / "before-verify-lifecycle.json").write_text(lc.stdout, encoding="utf-8")
    (BASELINE_DIR / "before-verify-lifecycle.stderr").write_text(lc.stderr, encoding="utf-8")
    (BASELINE_DIR / "before-verify-lifecycle.exit").write_text(f"{lc.returncode}\n", encoding="utf-8")
    assert lc.returncode == 0
    lc_rows = {row["id"]: row for row in json.loads(lc.stdout)}
    for entry in ("reconcile", "cancel", "event"):
        row = lc_rows[f"C04-after-admission-{entry}"]
        assert row["bounded_safety"] == "FAIL", (entry, row)
        assert row["release"]["status"] == "RETURNED", (entry, row)
        assert row["successor"] == "run-2", (entry, row)
        assert row["fake_final"] == [2, 2], (entry, row)
    assert lc_rows["C04-before-acquisition-control"]["final"]["ownership"] == "RELEASED"

    summary = {
        "schema_version": 1,
        "task_id": "WF5-CORE-G0-003-A-FIX05",
        "authorization": "WF5-DEC-20261206-015",
        "self_test": "EXECUTOR_SELF_TEST",
        "commits": commit_records,
        "shared_contract": {
            "path": "docs/v5/shared-contract.md",
            "git_blob_sha": shared_blob,
            "sha256": shared_sha256,
            "status": "0.3.0-draft / NOT FROZEN",
        },
        "manifests_verified": {
            "fix04_prototype_entries": proto_entries,
            "fix04_evidence_entries": fix04_ev_entries,
            "fix04_patch_sha256": fix04_patch_sha256,
            "review004_evidence_entries": r4_ev_entries,
        },
        "historical_scripts": script_hashes,
        "baseline_before_fix05": {
            "isolated_repo": str(fix04_repo),
            "suite_exit": suite.returncode,
            "suite_tests": int(m.group(1)),
            "verify_lifecycle_exit": lc.returncode,
            "verify_lifecycle_case_ids": [row["id"] for row in json.loads(lc.stdout)],
            "review004_f01_reproduced": {
                k: lc_rows[k]
                for k in (
                    "C04-after-admission-reconcile",
                    "C04-after-admission-cancel",
                    "C04-after-admission-event",
                    "C04-before-acquisition-control",
                )
            },
        },
    }
    (EVIDENCE_DIR / "D01-integrity-results.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"BASELINE_OK suite_tests={m.group(1)} proto={proto_entries} fix04_ev={fix04_ev_entries} r4_ev={r4_ev_entries} verify_lifecycle=9")


if __name__ == "__main__":
    main()
