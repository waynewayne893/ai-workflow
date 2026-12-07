#!/usr/bin/env python3
"""Independent D02 integrity, fixed-input, schema-preservation, and patch-rebuild verification for FIX02."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import shutil
import subprocess

EV_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EV_DIR.parents[3]
SCRATCH = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "623f9c5d-5c7a-49f5-876a-89fdd0cc6052/scratch/wf5-br-b2-int-agy-003"
)
REMOTE_URL = "https://github.com/waynewayne893/ai-workflow.git"

EXP = {
    "formal_main": "ed637c00109c206803b13dba512c190bf22c820f",
    "orig_integration": "7dee54ff4b84439b08dc3c89699f862cef24a15c",
    "integration_agy001": "9d0535e02da38b436109c93222adc375872ecf20",
    "integration_fix01": "e9bd2a408e50850526bd40f9fda924367ecb44b4",
    "parent_agy002": "a5f7b3d25480e2979d16d7b9171f6ec89f57faf7",
    "candidate_fix02": "b8dbdf258557c71550dcb134600471b98c91dd7a",
    "candidate_tree": "7e7fc157649d33cf230bd6c8ca48234a69401634",
    "candidate_branch": "fix/wf5-bridge-b2-integration-fix02",
    "patch_sha256": "04951b6d3ed61c0780307c5564cab283e818b6d740b4e1a8b1dffb23851dcc90",
    "manifest_sha256": "e90c5cb633076755523d3696480d12530464fb61a1edfd75884964e04a1a8481",
    "shared_contract_blob": "7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8",
    "dsh_upstream": "9c2670d3bce5275e0d1610272958121af87787bb",
    "core_fix03": "5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842",
    "core_review003": "6f96981429eccca6649f08ba0abd6b36a9530f78",
}


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    return sha256_bytes(path.read_bytes())


def git_out(*args: str) -> str:
    return subprocess.check_output(["git", "-C", str(REPO_ROOT), *args], text=True).strip()


def git_bytes(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(REPO_ROOT), *args])


def main() -> None:
    # 1. Fixed commit / parent / tree / historical chain verification
    assert git_out("rev-parse", "HEAD") == EXP["candidate_fix02"]
    assert git_out("rev-parse", f"{EXP['candidate_fix02']}^") == EXP["parent_agy002"]
    assert git_out("rev-parse", f"{EXP['candidate_fix02']}^{{tree}}") == EXP["candidate_tree"]
    assert git_out("rev-parse", f"{EXP['parent_agy002']}^") == EXP["integration_fix01"]
    assert git_out("rev-parse", f"{EXP['integration_fix01']}^") == EXP["integration_agy001"]
    assert git_out("rev-parse", f"{EXP['integration_agy001']}^") == EXP["orig_integration"]
    assert git_out("rev-parse", f"{EXP['candidate_fix02']}:docs/v5/shared-contract.md") == EXP["shared_contract_blob"]
    assert git_out("rev-parse", f"{EXP['formal_main']}:docs/v5/shared-contract.md") == EXP["shared_contract_blob"]

    # Verify DSH upstream reference in capability-mapping.json
    cap_map = json.loads(
        git_out("show", f"{EXP['candidate_fix02']}:experiments/wf5-bridge-b2/src/dsh/capability-mapping.json")
    )
    assert cap_map["upstream"]["commit"] == EXP["dsh_upstream"]

    # Verify Core coordination commits exist and review-003 parents fix03
    assert git_out("rev-parse", f"{EXP['core_review003']}^") == EXP["core_fix03"]

    # 2. Remote refs check via git ls-remote
    ls_remote = subprocess.check_output(["git", "ls-remote", "--heads", REMOTE_URL], text=True)
    refs: dict[str, str] = {}
    for line in ls_remote.splitlines():
        sha, ref = line.split("\t", 1)
        refs[ref] = sha
    assert refs.get("refs/heads/main") == EXP["formal_main"]
    assert refs.get("refs/heads/experiment/wf5-bridge-b2-integration-001") == EXP["orig_integration"]
    assert refs.get("refs/heads/review/wf5-bridge-b2-integration-agy-001") == EXP["integration_agy001"]
    assert refs.get("refs/heads/fix/wf5-bridge-b2-integration-fix01") == EXP["integration_fix01"]
    assert refs.get("refs/heads/review/wf5-bridge-b2-integration-agy-002") == EXP["parent_agy002"]
    assert refs.get("refs/heads/fix/wf5-bridge-b2-integration-fix02") == EXP["candidate_fix02"]
    assert refs.get("refs/heads/fix/wf5-core-g0-003-a-fix03") == EXP["core_fix03"]
    assert refs.get("refs/heads/review/wf5-core-g0-003-a-review-003") == EXP["core_review003"]
    assert "refs/heads/review/wf5-bridge-b2-integration-agy-003" not in refs

    # 3. Verify 58 changed files between a5f7b3d2 and b8dbdf25
    diff_lines = git_out("diff", "--name-status", EXP["parent_agy002"], EXP["candidate_fix02"]).splitlines()
    changed = []
    for line in diff_lines:
        st, fn = line.split("\t", 1)
        changed.append({"status": st, "filename": fn})
    assert len(changed) == 58, f"Expected 58 changes, got {len(changed)}"

    src_changed = [c for c in changed if c["filename"].startswith("experiments/wf5-bridge-b2/")]
    ev_added = [
        c for c in changed
        if c["filename"].startswith("evidence/wf5-bridge/b2-001/integration-fix02/") and c["status"] == "A"
    ]
    assert len(src_changed) == 9, src_changed
    assert len(ev_added) == 49, len(ev_added)
    assert len(src_changed) + len(ev_added) == 58

    expected_src = {
        "experiments/wf5-bridge-b2/src/bridge.ts": "M",
        "experiments/wf5-bridge-b2/src/core.ts": "M",
        "experiments/wf5-bridge-b2/src/dsh/capabilities.ts": "M",
        "experiments/wf5-bridge-b2/src/dsh/events.ts": "M",
        "experiments/wf5-bridge-b2/src/runtime.ts": "M",
        "experiments/wf5-bridge-b2/src/store.ts": "M",
        "experiments/wf5-bridge-b2/test/dsh.integration-fix01.test.ts": "M",
        "experiments/wf5-bridge-b2/test/dsh.integration-fix02.test.ts": "A",
        "experiments/wf5-bridge-b2/test/fixtures.ts": "M",
    }
    assert {c["filename"]: c["status"] for c in src_changed} == expected_src

    # Verify D12-changed-files.json matches actual git diff
    changed_json = json.loads(
        git_out("show", f"{EXP['candidate_fix02']}:evidence/wf5-bridge/b2-001/integration-fix02/D12-changed-files.json")
    )
    assert changed_json["parent"] == EXP["parent_agy002"]
    assert changed_json["branch"] == EXP["candidate_branch"]
    assert {x["path"]: x["change"] for x in changed_json["source"]} == expected_src
    for item in changed_json["source"]:
        blob_bytes = git_bytes("show", f"{EXP['candidate_fix02']}:{item['path']}")
        assert sha256_bytes(blob_bytes) == item["sha256"], f"D12-changed-files sha mismatch: {item['path']}"
    assert sorted(changed_json["evidence_added"]) == sorted(c["filename"] for c in ev_added)

    # 4. Verify protected historical artifacts, research, contracts, and 3 schemas untouched
    protected_prefixes = [
        "docs/",
        "README.md",
        "HANDOFF.md",
        "experiments/wf5-bridge-b2/interfaces/",
        "experiments/wf5-bridge-b2/test/b2.test.ts",
        "experiments/wf5-bridge-b2/test/fix01.test.ts",
        "experiments/wf5-bridge-b2/test/dsh.integration.test.ts",
        "evidence/wf5-bridge/b2-001/m01",
        "evidence/wf5-bridge/b2-001/m02",
        "evidence/wf5-bridge/b2-001/m03",
        "evidence/wf5-bridge/b2-001/integration-001/",
        "evidence/wf5-bridge/b2-001/integration-agy-001/",
        "evidence/wf5-bridge/b2-001/integration-fix01/",
        "evidence/wf5-bridge/b2-001/integration-agy-002/",
    ]
    touched_protected = [
        c for c in changed if any(c["filename"].startswith(p) or c["filename"] == p for p in protected_prefixes)
    ]
    assert touched_protected == [], f"Protected files touched: {touched_protected}"

    schema_blobs = {
        fn: git_out("rev-parse", f"{EXP['candidate_fix02']}:{fn}")
        for fn in [
            "experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json",
            "experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json",
            "experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json",
        ]
    }
    parent_schema_blobs = {fn: git_out("rev-parse", f"{EXP['parent_agy002']}:{fn}") for fn in schema_blobs}
    orig_schema_blobs = {fn: git_out("rev-parse", f"{EXP['orig_integration']}:{fn}") for fn in schema_blobs}
    assert schema_blobs == parent_schema_blobs == orig_schema_blobs

    # 5. Recompute 57 items in SHA256SUMS, manifest self-hash, and D12-source.patch from fixed commit
    patch_bytes = git_bytes("show", f"{EXP['candidate_fix02']}:evidence/wf5-bridge/b2-001/integration-fix02/D12-source.patch")
    sums_bytes = git_bytes("show", f"{EXP['candidate_fix02']}:evidence/wf5-bridge/b2-001/integration-fix02/SHA256SUMS")
    patch_sha = sha256_bytes(patch_bytes)
    sums_sha = sha256_bytes(sums_bytes)
    assert patch_sha == EXP["patch_sha256"]
    assert sums_sha == EXP["manifest_sha256"]

    manifest_rows = [line for line in sums_bytes.decode("utf-8").splitlines() if line.strip()]
    assert len(manifest_rows) == 57, len(manifest_rows)
    manifest_checks = []
    for line in manifest_rows:
        digest, rel = line.split("  ", 1)
        actual = sha256_bytes(git_bytes("show", f"{EXP['candidate_fix02']}:{rel}"))
        assert actual == digest, f"Manifest mismatch for {rel}: {actual} != {digest}"
        manifest_checks.append({"path": rel, "sha256": actual, "ok": True})

    # Verify exact git diff over experiments/wf5-bridge-b2 equals D12-source.patch byte-for-byte
    actual_src_diff = git_bytes(
        "diff", EXP["parent_agy002"], EXP["candidate_fix02"], "--", "experiments/wf5-bridge-b2"
    )
    assert actual_src_diff == patch_bytes, "D12-source.patch does not match git diff byte-for-byte!"

    # 6. Isolated rebuild from a5f7b3d2 + D12-source.patch and byte-for-byte comparison against b8dbdf25
    rebuild_work = SCRATCH / "rebuild-integrity"
    if rebuild_work.exists():
        shutil.rmtree(rebuild_work)
    rebuild_repo = rebuild_work / "repo"
    cand_repo = rebuild_work / "cand"
    rebuild_repo.mkdir(parents=True)
    cand_repo.mkdir(parents=True)

    patch_tmp = rebuild_work / "D12-source.patch"
    patch_tmp.write_bytes(patch_bytes)

    arch_parent = subprocess.Popen(
        ["git", "-C", str(REPO_ROOT), "archive", EXP["parent_agy002"]], stdout=subprocess.PIPE
    )
    subprocess.check_call(["tar", "-x", "-C", str(rebuild_repo)], stdin=arch_parent.stdout)
    assert arch_parent.wait() == 0

    arch_cand = subprocess.Popen(
        ["git", "-C", str(REPO_ROOT), "archive", EXP["candidate_fix02"], "experiments/wf5-bridge-b2"],
        stdout=subprocess.PIPE,
    )
    subprocess.check_call(["tar", "-x", "-C", str(cand_repo)], stdin=arch_cand.stdout)
    assert arch_cand.wait() == 0

    subprocess.check_call(["git", "-C", str(rebuild_repo), "apply", "--check", str(patch_tmp)])
    subprocess.check_call(["git", "-C", str(rebuild_repo), "apply", str(patch_tmp)])

    cand_files = sorted(
        p.relative_to(cand_repo).as_posix() for p in (cand_repo / "experiments/wf5-bridge-b2").rglob("*") if p.is_file()
    )
    rebuilt_files = sorted(
        p.relative_to(rebuild_repo).as_posix()
        for p in (rebuild_repo / "experiments/wf5-bridge-b2").rglob("*")
        if p.is_file()
    )
    assert cand_files == rebuilt_files
    file_comparisons = []
    for rel in cand_files:
        c_sha = sha256_file(cand_repo / rel)
        r_sha = sha256_file(rebuild_repo / rel)
        assert c_sha == r_sha, f"Rebuilt mismatch: {rel}"
        file_comparisons.append({"path": rel, "sha256": c_sha, "equal": True})

    # Verify AGY-002 D11-SHA256SUMS (55 items) still holds on b8dbdf25
    agy2_sums = git_bytes("show", f"{EXP['candidate_fix02']}:evidence/wf5-bridge/b2-001/integration-agy-002/D11-SHA256SUMS")
    agy2_rows = [line for line in agy2_sums.decode("utf-8").splitlines() if line.strip()]
    assert len(agy2_rows) == 55
    for line in agy2_rows:
        digest, rel = line.split("  ", 1)
        assert sha256_bytes(git_bytes("show", f"{EXP['candidate_fix02']}:{rel}")) == digest

    shutil.rmtree(rebuild_work)

    report = {
        "schema_version": 1,
        "task_id": "WF5-BR-B2-INTEGRATION-AGY-003",
        "fixed_inputs": EXP,
        "remote_refs_verified": {k: refs[k] for k in sorted(refs)},
        "changed_file_count": len(changed),
        "source_test_changed_count": len(src_changed),
        "source_test_changed": src_changed,
        "evidence_added_count": len(ev_added),
        "protected_files_touched": touched_protected,
        "schema_blobs_unchanged": schema_blobs,
        "shared_contract_blob": EXP["shared_contract_blob"],
        "d12_source_patch_sha256": patch_sha,
        "d12_source_patch_exact_git_diff_bytes": True,
        "fix02_sha256sums_sha256": sums_sha,
        "fix02_manifest_entries_checked": len(manifest_checks),
        "fix02_manifest_all_ok": True,
        "agy002_manifest_entries_verified_unchanged": len(agy2_rows),
        "isolated_patch_rebuild_file_count": len(file_comparisons),
        "isolated_patch_rebuild_all_byte_equal": True,
        "file_comparisons": file_comparisons,
    }
    (EV_DIR / "D02-integrity-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(
        json.dumps(
            {
                "changed_files": len(changed),
                "source_test_changed": len(src_changed),
                "evidence_added": len(ev_added),
                "fix02_manifest_ok": len(manifest_checks),
                "agy002_manifest_ok": len(agy2_rows),
                "rebuilt_equal": len(file_comparisons),
                "exact_patch_match": True,
                "protected_touched": len(touched_protected),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
