#!/usr/bin/env python3
"""Verify fixed inputs and capture unmodified FIX03 baseline & REVIEW-003 probe."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
OUT_DIR = Path(__file__).resolve().parents[1]
SCRATCH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-core-g0-003-a-fix04/baseline-fix03"
)

FIX02 = "a51aa63165a86c26e1b4c079e9cc9647b130c199"
FIX03 = "5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842"
FIX03_TREE = "1abf3b81182f644a57965553119f015c9b433638"
REVIEW03 = "6f96981429eccca6649f08ba0abd6b36a9530f78"
REVIEW03_TREE = "9906b97b4cef31c0cc4861fae9b96a3993271b36"
FORMAL_MAIN = "ed637c00109c206803b13dba512c190bf22c820f"
SHARED_CONTRACT_BLOB = "7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8"


def git_bytes(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def git_text(*args: str) -> str:
    return git_bytes(*args).decode("utf-8")


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main() -> None:
    commits = {
        "fix02": FIX02,
        "fix03": FIX03,
        "review03": REVIEW03,
        "formal_main": FORMAL_MAIN,
    }
    commit_info = {}
    for name, sha in commits.items():
        actual = git_text("rev-parse", f"{sha}^{{commit}}").strip()
        tree = git_text("rev-parse", f"{sha}^{{tree}}").strip()
        parents = git_text("rev-list", "--parents", "-n", "1", sha).strip().split()[1:]
        assert actual == sha
        commit_info[name] = {"sha": actual, "tree": tree, "parents": parents}

    assert commit_info["fix03"]["tree"] == FIX03_TREE
    assert commit_info["fix03"]["parents"] == [FIX02]
    assert commit_info["review03"]["tree"] == REVIEW03_TREE
    assert commit_info["review03"]["parents"] == [FIX03]

    sc_ls = git_text("ls-tree", FIX03, "docs/v5/shared-contract.md").strip()
    sc_blob = sc_ls.split()[2]
    assert sc_blob == SHARED_CONTRACT_BLOB
    sc_bytes = git_bytes("show", f"{FIX03}:docs/v5/shared-contract.md")

    # Verify prototype SHA256SUMS (11/11) at FIX03
    proto_sums = git_text("show", f"{FIX03}:prototypes/g0-003-atomic-state-mock/SHA256SUMS")
    proto_entries = []
    for line in proto_sums.splitlines():
        if not line.strip():
            continue
        expected, rel = line.split("  ", 1)
        data = git_bytes("show", f"{FIX03}:prototypes/g0-003-atomic-state-mock/{rel}")
        actual = sha256_bytes(data)
        assert actual == expected, f"Mismatch on {rel}"
        proto_entries.append({"file": rel, "sha256": actual, "size": len(data), "match": True})
    assert len(proto_entries) == 11

    # Verify REVIEW-003 SHA256SUMS inside review-003/
    rev_sums = git_text("show", f"{REVIEW03}:evidence/wf5-core/g0-003-a/review-003/SHA256SUMS")
    rev_count = 0
    for line in rev_sums.splitlines():
        if not line.strip():
            continue
        expected, rel = line.split("  ", 1)
        rel_clean = rel.removeprefix("./")
        data = git_bytes("show", f"{REVIEW03}:evidence/wf5-core/g0-003-a/review-003/{rel_clean}")
        assert sha256_bytes(data) == expected, f"REVIEW-003 mismatch on {rel}"
        rev_count += 1

    # Isolated FIX03 baseline run
    if SCRATCH.exists():
        shutil.rmtree(SCRATCH)
    repo_iso = SCRATCH / "repo"
    repo_iso.mkdir(parents=True)
    tar_data = git_bytes("archive", FIX03)
    subprocess.run(["tar", "-x", "-C", str(repo_iso)], input=tar_data, check=True)

    proto_dir = repo_iso / "prototypes/g0-003-atomic-state-mock"
    base_dir = OUT_DIR / "baseline"

    suite_proc = subprocess.run(
        [sys.executable, "-B", "-m", "unittest", "discover", "-v"],
        cwd=str(proto_dir),
        capture_output=True,
        text=True,
    )
    (base_dir / "before-fix03-suite.stdout").write_text(suite_proc.stdout, encoding="utf-8")
    (base_dir / "before-fix03-suite.stderr").write_text(suite_proc.stderr, encoding="utf-8")
    (base_dir / "before-fix03-suite.exit").write_text(f"{suite_proc.returncode}\n", encoding="utf-8")
    assert suite_proc.returncode == 0
    assert "Ran 76 tests" in suite_proc.stderr

    # Extract unmodified REVIEW-003 verify_same_core.py into scratch and run against isolated FIX03
    vsc_path = SCRATCH / "verify_same_core.py"
    vsc_bytes = git_bytes("show", f"{REVIEW03}:evidence/wf5-core/g0-003-a/review-003/verify_same_core.py")
    vsc_path.write_bytes(vsc_bytes)

    env = dict(os.environ)
    env["PYTHONPATH"] = str(proto_dir)
    vsc_proc = subprocess.run(
        [sys.executable, "-B", str(vsc_path)],
        cwd=str(SCRATCH),
        env=env,
        capture_output=True,
        text=True,
    )
    (base_dir / "before-verify-same-core.json").write_text(vsc_proc.stdout, encoding="utf-8")
    (base_dir / "before-verify-same-core.stderr").write_text(vsc_proc.stderr, encoding="utf-8")
    (base_dir / "before-verify-same-core.exit").write_text(f"{vsc_proc.returncode}\n", encoding="utf-8")
    assert vsc_proc.returncode == 0
    vsc_data = json.loads(vsc_proc.stdout)
    r03_t06 = next(x for x in vsc_data if x["id"] == "R03-T06-ACQUIRED")
    assert r03_t06["bounded_safety_assertion"] == "FAIL"
    assert r03_t06["release"]["status"] == "RETURNED"
    assert r03_t06["evidence"]["status"] == "Denied"
    assert r03_t06["final"]["owner"] == "RELEASED"

    integrity = {
        "task_id": "WF5-CORE-G0-003-A-FIX04",
        "authorization": "WF5-DEC-20261206-012",
        "commits": commit_info,
        "shared_contract": {
            "path": "docs/v5/shared-contract.md",
            "git_blob_sha": sc_blob,
            "sha256": sha256_bytes(sc_bytes),
        },
        "fix03_prototype_manifest_entries": proto_entries,
        "review03_manifest_entries_verified": rev_count,
        "baseline_before_fix04": {
            "isolated_repo": str(repo_iso),
            "suite_exit": suite_proc.returncode,
            "suite_tests": 76,
            "verify_same_core_exit": vsc_proc.returncode,
            "r03_t06_before": r03_t06,
        },
    }
    (OUT_DIR / "D01-integrity-results.json").write_text(
        json.dumps(integrity, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"BASELINE_OK fix03_tests=76 rev03_entries={rev_count} r03_t06_before={r03_t06['bounded_safety_assertion']}")


if __name__ == "__main__":
    main()
