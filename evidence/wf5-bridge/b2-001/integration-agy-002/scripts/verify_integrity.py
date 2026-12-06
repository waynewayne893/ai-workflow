#!/usr/bin/env python3
"""Independent D02 integrity, fixed-input, schema-preservation, and patch-rebuild verification."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-br-b2-int-agy-002"
REPO_RO = WORK / "repo-ro"
EV = WORK / "repo-delivery/evidence/wf5-bridge/b2-001/integration-agy-002"
REMOTE_URL = "https://github.com/waynewayne893/ai-workflow.git"

EXP = {
    "formal_main": "ed637c00109c206803b13dba512c190bf22c820f",
    "bridge_fix01": "06eb9ce04e0aac9499aee8243e4235a40f9ec87d",
    "bridge_agy002": "eac9b7de9497e35da0b24c8c9f00693256d4e5cc",
    "m02_accepted": "2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030",
    "m03_accepted": "4b8b92226e727385abc288f994b86e51ee0e4cef",
    "orig_integration": "7dee54ff4b84439b08dc3c89699f862cef24a15c",
    "parent_agy001": "9d0535e02da38b436109c93222adc375872ecf20",
    "candidate_fix01": "e9bd2a408e50850526bd40f9fda924367ecb44b4",
    "candidate_tree": "3451b6a4a931488673cd027208988e9a6b028bf3",
    "patch_sha256": "5ec4e819fab938ca597b6dfd1c7184bd0205256c827209147e4e5ed97f94bafb",
    "manifest_sha256": "e3ab58b6552aaf17bfb19e6b3b3cc9ffad5ec0ccf7a4e5a18e5417f15c49e4ea",
    "shared_contract_blob": "7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8",
    "core_fix02": "a51aa63165a86c26e1b4c079e9cc9647b130c199",
    "core_agy002": "2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def git_out(repo: Path, *args: str) -> str:
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def main():
    assert git_out(REPO_RO, "rev-parse", "HEAD") == EXP["candidate_fix01"]
    assert git_out(REPO_RO, "rev-parse", "HEAD^") == EXP["parent_agy001"]
    assert git_out(REPO_RO, "rev-parse", "HEAD^{tree}") == EXP["candidate_tree"]
    assert git_out(REPO_RO, "rev-parse", f"{EXP['parent_agy001']}^") == EXP["orig_integration"]
    assert git_out(REPO_RO, "rev-parse", f"{EXP['orig_integration']}^") == EXP["m03_accepted"]
    assert git_out(REPO_RO, "rev-parse", "HEAD:docs/v5/shared-contract.md") == EXP["shared_contract_blob"]

    # Remote ref check (Core coordination refs + target branch absent)
    ls_remote = subprocess.check_output(["git", "ls-remote", "--heads", REMOTE_URL], text=True)
    refs = {}
    for line in ls_remote.splitlines():
        sha, ref = line.split("\t", 1)
        refs[ref] = sha
    assert refs.get("refs/heads/main") == EXP["formal_main"]
    assert refs.get("refs/heads/fix/wf5-bridge-b2-fix01") == EXP["bridge_fix01"]
    assert refs.get("refs/heads/review/wf5-bridge-b2-agy-002") == EXP["bridge_agy002"]
    assert refs.get("refs/heads/research/wf5-bridge-b2-m02-001") == EXP["m02_accepted"]
    assert refs.get("refs/heads/research/wf5-bridge-b2-m03-001") == EXP["m03_accepted"]
    assert refs.get("refs/heads/experiment/wf5-bridge-b2-integration-001") == EXP["orig_integration"]
    assert refs.get("refs/heads/review/wf5-bridge-b2-integration-agy-001") == EXP["parent_agy001"]
    assert refs.get("refs/heads/fix/wf5-bridge-b2-integration-fix01") == EXP["candidate_fix01"]
    assert refs.get("refs/heads/fix/wf5-core-g0-003-a-fix02") == EXP["core_fix02"]
    assert refs.get("refs/heads/review/wf5-core-g0-003-a-agy-002") == EXP["core_agy002"]
    assert "refs/heads/review/wf5-bridge-b2-integration-agy-002" not in refs

    # Verify 48 changed files between 9d0535e0 and e9bd2a40
    diff_lines = git_out(REPO_RO, "diff", "--name-status", EXP["parent_agy001"], EXP["candidate_fix01"]).splitlines()
    changed = []
    for line in diff_lines:
        st, fn = line.split("\t", 1)
        changed.append({"status": st, "filename": fn})
    assert len(changed) == 48, f"Expected 48 changes, got {len(changed)}"

    src_changed = [c for c in changed if c["filename"].startswith("experiments/wf5-bridge-b2/")]
    ev_added = [c for c in changed if c["filename"].startswith("evidence/wf5-bridge/b2-001/integration-fix01/") and c["status"] == "A"]
    assert len(src_changed) == 8, src_changed
    assert len(ev_added) == 40, len(ev_added)

    expected_src = {
        "experiments/wf5-bridge-b2/src/bridge.ts": "M",
        "experiments/wf5-bridge-b2/src/core.ts": "M",
        "experiments/wf5-bridge-b2/src/dsh/capabilities.ts": "M",
        "experiments/wf5-bridge-b2/src/dsh/events.ts": "M",
        "experiments/wf5-bridge-b2/src/runtime.ts": "M",
        "experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts": "A",
        "experiments/wf5-bridge-b2/test/dsh.integration.test.ts": "M",
        "experiments/wf5-bridge-b2/test/dsh/inputs.json": "M",
    }
    assert {c["filename"]: c["status"] for c in src_changed} == expected_src

    # Verify protected historical artifacts and schemas untouched
    protected_prefixes = [
        "docs/v5/shared-contract.md",
        "experiments/wf5-bridge-b2/interfaces/",
        "experiments/wf5-bridge-b2/test/b2.test.ts",
        "experiments/wf5-bridge-b2/test/fix01.test.ts",
        "evidence/wf5-bridge/b2-001/m01",
        "evidence/wf5-bridge/b2-001/m02",
        "evidence/wf5-bridge/b2-001/m03",
        "evidence/wf5-bridge/b2-001/integration-001/",
        "evidence/wf5-bridge/b2-001/integration-agy-001/",
    ]
    touched_protected = [c for c in changed if any(c["filename"].startswith(p) or c["filename"] == p for p in protected_prefixes)]
    assert touched_protected == [], f"Protected files touched: {touched_protected}"

    schema_blobs = {
        fn: git_out(REPO_RO, "rev-parse", f"HEAD:{fn}")
        for fn in [
            "experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json",
            "experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json",
            "experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json",
        ]
    }
    parent_schema_blobs = {
        fn: git_out(REPO_RO, "rev-parse", f"{EXP['parent_agy001']}:{fn}")
        for fn in schema_blobs
    }
    assert schema_blobs == parent_schema_blobs

    # Check raw patch and SHA256SUMS + all 47 manifest items
    ev_fix01 = REPO_RO / "evidence/wf5-bridge/b2-001/integration-fix01"
    patch_path = ev_fix01 / "D12-source.patch"
    sums_path = ev_fix01 / "SHA256SUMS"
    patch_sha = sha256_file(patch_path)
    sums_sha = sha256_file(sums_path)
    assert patch_sha == EXP["patch_sha256"]
    assert sums_sha == EXP["manifest_sha256"]

    manifest_rows = [line for line in sums_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(manifest_rows) == 47, len(manifest_rows)
    manifest_checks = []
    for line in manifest_rows:
        digest, rel = line.split("  ", 1)
        actual = sha256_file(REPO_RO / rel)
        assert actual == digest, f"Manifest mismatch for {rel}: {actual} != {digest}"
        manifest_checks.append({"path": rel, "sha256": actual, "ok": True})

    # Reconstruct parent in isolated directory, apply D12-source.patch, compare byte-for-byte against e9bd2a40
    rebuild = WORK / "patch-rebuild"
    if rebuild.exists():
        shutil.rmtree(rebuild)
    rebuild.mkdir(parents=True)
    arch = subprocess.Popen(["git", "-C", str(REPO_RO), "archive", EXP["parent_agy001"]], stdout=subprocess.PIPE)
    subprocess.check_call(["tar", "-x", "-C", str(rebuild)], stdin=arch.stdout)
    assert arch.wait() == 0
    subprocess.check_call(["git", "-C", str(rebuild), "apply", "--check", str(patch_path)])
    subprocess.check_call(["git", "-C", str(rebuild), "apply", str(patch_path)])

    candidate_files = sorted(
        p.relative_to(REPO_RO).as_posix()
        for p in (REPO_RO / "experiments/wf5-bridge-b2").rglob("*")
        if p.is_file()
    )
    rebuilt_files = sorted(
        p.relative_to(rebuild).as_posix()
        for p in (rebuild / "experiments/wf5-bridge-b2").rglob("*")
        if p.is_file()
    )
    assert candidate_files == rebuilt_files
    file_comparisons = []
    for rel in candidate_files:
        c_sha = sha256_file(REPO_RO / rel)
        r_sha = sha256_file(rebuild / rel)
        assert c_sha == r_sha, f"Rebuilt file mismatch: {rel}"
        file_comparisons.append({"path": rel, "sha256": c_sha, "equal": True})

    # Confirm actual candidate git diff equals D12-source.patch over experiments/wf5-bridge-b2
    actual_src_diff = subprocess.check_output(
        ["git", "-C", str(REPO_RO), "diff", EXP["parent_agy001"], EXP["candidate_fix01"], "--", "experiments/wf5-bridge-b2"]
    )
    patch_bytes = patch_path.read_bytes()
    assert actual_src_diff == patch_bytes, "D12-source.patch does not match git diff byte-for-byte!"

    report = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-002",
        "fixed_inputs": EXP,
        "remote_refs_verified": {k: refs[k] for k in sorted(refs)},
        "changed_file_count": len(changed),
        "source_test_changed": src_changed,
        "evidence_added_count": len(ev_added),
        "protected_files_touched": touched_protected,
        "schema_blobs": schema_blobs,
        "d12_source_patch_sha256": patch_sha,
        "d12_source_patch_exact_git_diff_bytes": True,
        "fix01_sha256sums_sha256": sums_sha,
        "fix01_manifest_entries_checked": len(manifest_checks),
        "fix01_manifest_all_ok": True,
        "isolated_patch_rebuild_file_count": len(file_comparisons),
        "isolated_patch_rebuild_all_byte_equal": True,
        "file_comparisons": file_comparisons,
    }
    (EV / "D02-integrity-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({
        "changed_files": len(changed),
        "source_test_changed": len(src_changed),
        "evidence_added": len(ev_added),
        "manifest_ok": len(manifest_checks),
        "rebuilt_equal": len(file_comparisons),
        "exact_patch_match": True,
    }, indent=2))


if __name__ == "__main__":
    main()
