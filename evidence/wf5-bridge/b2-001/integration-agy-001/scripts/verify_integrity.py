#!/usr/bin/env python3
"""Independent integrity and patch verification for WF5-BR-B2-INTEGRATION-AGY-001."""

from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
OUT_DIR = Path(__file__).resolve().parents[1]
SCRATCH_REBUILD = Path(
    "/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/"
    "429ce236-15c8-455f-8326-07a8309c726a/scratch/wf5-br-b2-integration-agy-001/integrity-rebuild"
)

EXPECTED_COMMITS = {
    "formal_main": ("ed637c00109c206803b13dba512c190bf22c820f", None),
    "original_b2": ("c5ba2401d38fa6d07d80ed595b6de22bb701c595", "ed637c00109c206803b13dba512c190bf22c820f"),
    "bridge_fix01": ("06eb9ce04e0aac9499aee8243e4235a40f9ec87d", "c5ba2401d38fa6d07d80ed595b6de22bb701c595"),
    "agy_002": ("eac9b7de9497e35da0b24c8c9f00693256d4e5cc", "06eb9ce04e0aac9499aee8243e4235a40f9ec87d"),
    "m02_accepted": ("2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030", "eac9b7de9497e35da0b24c8c9f00693256d4e5cc"),
    "m03_accepted": ("4b8b92226e727385abc288f994b86e51ee0e4cef", "2c1e7afdf07b4e4ee84b3a652c3f18281a8fc030"),
    "integration_candidate": ("7dee54ff4b84439b08dc3c89699f862cef24a15c", "4b8b92226e727385abc288f994b86e51ee0e4cef"),
    "core_independent_review": ("04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a", None),
}

EXPECTED_CANDIDATE_TREE = "b6cf82d1af4c678e3115e4a3e5ac6f281429363d"
EXPECTED_SOURCE_PATCH_SHA256 = "582b596b206f053206adba2c783a30bce50c3940f8f9467266c0d61124de9c82"
EXPECTED_SHA256SUMS_SHA256 = "6f404de08fc41be75d25f4e6c329ab91d2a93f2844444839a4868c794fa2e3b0"

SCHEMAS = [
    "experiments/wf5-bridge-b2/interfaces/native-capability-descriptor.schema.json",
    "experiments/wf5-bridge-b2/interfaces/native-event-envelope.schema.json",
    "experiments/wf5-bridge-b2/interfaces/native-adapter-fixture.schema.json",
]

SEVEN_NEW_SOURCE_FILES = [
    "experiments/wf5-bridge-b2/src/dsh/capabilities.ts",
    "experiments/wf5-bridge-b2/src/dsh/capability-mapping.json",
    "experiments/wf5-bridge-b2/src/dsh/events.ts",
    "experiments/wf5-bridge-b2/test/dsh.integration.test.ts",
    "experiments/wf5-bridge-b2/test/dsh/fixtures.ts",
    "experiments/wf5-bridge-b2/test/dsh/generate.ts",
    "experiments/wf5-bridge-b2/test/dsh/inputs.json",
]


def git_bytes(*args: str) -> bytes:
    return subprocess.check_output(["git", "-C", str(REPO), *args])


def git_text(*args: str) -> str:
    return git_bytes(*args).decode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def parse_ls_tree(commit: str) -> dict[str, tuple[str, str]]:
    out = git_text("ls-tree", "-r", "--full-tree", "-z", commit)
    entries: dict[str, tuple[str, str]] = {}
    for item in out.split("\0"):
        if not item:
            continue
        meta, path = item.split("\t", 1)
        mode, obj_type, blob_sha = meta.split(" ")
        assert obj_type == "blob"
        entries[path] = (mode, blob_sha)
    return entries


def verify_manifest(commit: str, manifest_path: str, base_dir: str, strip_bom: bool = False) -> dict:
    raw = git_bytes("show", f"{commit}:{manifest_path}")
    has_bom = raw.startswith(b"\xef\xbb\xbf")
    text = (raw[3:] if (strip_bom and has_bom) else raw).decode("utf-8")
    lines = [line for line in text.splitlines() if line.strip()]
    results = []
    mismatches = 0
    for line in lines:
        expected_hash, rel_path = line.split("  ", 1)
        repo_path = f"{base_dir}/{rel_path}" if base_dir else rel_path
        actual_bytes = git_bytes("show", f"{commit}:{repo_path}")
        actual_hash = sha256_bytes(actual_bytes)
        ok = actual_hash == expected_hash
        if not ok:
            mismatches += 1
        results.append({
            "path": repo_path,
            "expected_sha256": expected_hash,
            "actual_sha256": actual_hash,
            "size_bytes": len(actual_bytes),
            "match": ok,
        })
    return {
        "manifest_path": manifest_path,
        "manifest_sha256": sha256_bytes(raw),
        "utf8_bom": has_bom,
        "entry_count": len(results),
        "mismatches": mismatches,
        "all_match": mismatches == 0,
        "entries": results,
    }


def main() -> None:
    parent = EXPECTED_COMMITS["m03_accepted"][0]
    candidate = EXPECTED_COMMITS["integration_candidate"][0]
    fix01 = EXPECTED_COMMITS["bridge_fix01"][0]
    formal_main = EXPECTED_COMMITS["formal_main"][0]
    m02 = EXPECTED_COMMITS["m02_accepted"][0]
    core_rev = EXPECTED_COMMITS["core_independent_review"][0]

    # 1. Commit ancestry and remote branch
    commits_check = {}
    for label, (sha, expected_parent) in EXPECTED_COMMITS.items():
        actual_sha = git_text("rev-parse", f"{sha}^{{commit}}").strip()
        tree_sha = git_text("rev-parse", f"{sha}^{{tree}}").strip()
        parents = git_text("rev-list", "--parents", "-n", "1", sha).strip().split()[1:]
        parent_ok = True if expected_parent is None else (parents == [expected_parent])
        commits_check[label] = {
            "expected_sha": sha,
            "actual_sha": actual_sha,
            "tree_sha": tree_sha,
            "parents": parents,
            "expected_parent": expected_parent,
            "sha_match": actual_sha == sha,
            "parent_match": parent_ok,
        }
        assert actual_sha == sha and parent_ok

    candidate_tree_match = commits_check["integration_candidate"]["tree_sha"] == EXPECTED_CANDIDATE_TREE
    assert candidate_tree_match

    ls_remote_out = git_text("ls-remote", "origin", "refs/heads/experiment/wf5-bridge-b2-integration-001").strip()
    remote_candidate_sha = ls_remote_out.split()[0] if ls_remote_out else None
    assert remote_candidate_sha == candidate

    core_d09 = git_text("show", f"{core_rev}:evidence/wf5-core/g0-003-a/agy-001/D09-independent-review-decision.md")
    core_review_has_request_changes = "REQUEST CHANGES" in core_d09
    assert core_review_has_request_changes

    # 2. Diff M03..Candidate (51 added files, 0 modified/deleted) & 140 historical files unchanged
    diff_lines = [
        line for line in git_text("diff", "--name-status", parent, candidate).splitlines() if line.strip()
    ]
    diff_entries = [tuple(line.split("\t", 1)) for line in diff_lines]
    added_files = [path for status, path in diff_entries if status == "A"]
    non_added_files = [(status, path) for status, path in diff_entries if status != "A"]
    assert len(diff_entries) == 51 and len(added_files) == 51 and len(non_added_files) == 0

    parent_tree = parse_ls_tree(parent)
    candidate_tree = parse_ls_tree(candidate)
    assert len(parent_tree) == 140
    assert len(candidate_tree) == 191
    historical_unchanged = all(candidate_tree.get(p) == meta for p, meta in parent_tree.items())
    assert historical_unchanged

    # Verify schemas, shared contract, and inherited experiments/wf5-bridge-b2 files unchanged
    schema_checks = {}
    for s in SCHEMAS:
        b_main = git_bytes("show", f"{formal_main}:{s}") if s in parse_ls_tree(formal_main) else None
        b_fix01 = git_bytes("show", f"{fix01}:{s}")
        b_parent = git_bytes("show", f"{parent}:{s}")
        b_cand = git_bytes("show", f"{candidate}:{s}")
        assert b_fix01 == b_parent == b_cand
        schema_checks[s] = {
            "sha256": sha256_bytes(b_cand),
            "unchanged_vs_fix01": b_cand == b_fix01,
            "unchanged_vs_m03": b_cand == b_parent,
            "in_formal_main": b_main is not None,
        }

    sc_path = "docs/v5/shared-contract.md"
    sc_main = git_bytes("show", f"{formal_main}:{sc_path}")
    sc_parent = git_bytes("show", f"{parent}:{sc_path}")
    sc_cand = git_bytes("show", f"{candidate}:{sc_path}")
    assert sc_main == sc_parent == sc_cand
    sc_text = sc_cand.decode("utf-8")
    shared_contract_check = {
        "path": sc_path,
        "sha256": sha256_bytes(sc_cand),
        "git_blob_sha": candidate_tree[sc_path][1],
        "unchanged_vs_formal_main": sc_cand == sc_main,
        "unchanged_vs_m03": sc_cand == sc_parent,
        "contains_0_3_0_draft": "0.3.0-draft" in sc_text,
        "contains_unfrozen_zh": "接口未冻结" in sc_text,
    }
    assert shared_contract_check["contains_0_3_0_draft"]

    # Inherited non-dsh files under experiments/wf5-bridge-b2 vs fix01
    fix01_b2_tree = {p: m for p, m in parse_ls_tree(fix01).items() if p.startswith("experiments/wf5-bridge-b2/")}
    cand_b2_inherited = {
        p: m for p, m in candidate_tree.items()
        if p.startswith("experiments/wf5-bridge-b2/") and p not in SEVEN_NEW_SOURCE_FILES
    }
    assert fix01_b2_tree == cand_b2_inherited

    # 3. Manifest & patch hashes
    patch_path = "evidence/wf5-bridge/b2-001/integration-001/D12-source.patch"
    patch_bytes = git_bytes("show", f"{candidate}:{patch_path}")
    patch_sha = sha256_bytes(patch_bytes)
    assert patch_sha == EXPECTED_SOURCE_PATCH_SHA256

    sums_path = "evidence/wf5-bridge/b2-001/integration-001/SHA256SUMS"
    candidate_manifest = verify_manifest(candidate, sums_path, "", strip_bom=False)
    assert candidate_manifest["manifest_sha256"] == EXPECTED_SHA256SUMS_SHA256
    assert not candidate_manifest["utf8_bom"]
    assert candidate_manifest["entry_count"] == 50
    assert candidate_manifest["all_match"]
    manifest_paths = {e["path"] for e in candidate_manifest["entries"]}
    assert set(added_files) - manifest_paths == {sums_path}
    assert manifest_paths - set(added_files) == set()

    # M02 and M03 historical manifest verification (BOM vs normalized)
    m02_raw_bom_check = verify_manifest(
        m02, "evidence/wf5-bridge/b2-001/m02-001/D11-SHA256SUMS", "evidence/wf5-bridge/b2-001/m02-001", strip_bom=True
    )
    m02_norm_check = verify_manifest(
        candidate,
        "evidence/wf5-bridge/b2-001/integration-001/D10-normalized/m02-original-byte-SHA256SUMS",
        "evidence/wf5-bridge/b2-001/m02-001",
        strip_bom=False,
    )
    m03_raw_bom_check = verify_manifest(
        parent, "evidence/wf5-bridge/b2-001/m03-001/D11-SHA256SUMS", "evidence/wf5-bridge/b2-001/m03-001", strip_bom=True
    )
    m03_norm_check = verify_manifest(
        candidate,
        "evidence/wf5-bridge/b2-001/integration-001/D10-normalized/m03-original-byte-SHA256SUMS",
        "evidence/wf5-bridge/b2-001/m03-001",
        strip_bom=False,
    )
    assert m02_raw_bom_check["utf8_bom"] and m02_raw_bom_check["all_match"] and m02_raw_bom_check["entry_count"] == 10
    assert not m02_norm_check["utf8_bom"] and m02_norm_check["all_match"] and m02_norm_check["entry_count"] == 10
    assert m03_raw_bom_check["utf8_bom"] and m03_raw_bom_check["all_match"] and m03_raw_bom_check["entry_count"] == 10
    assert not m03_norm_check["utf8_bom"] and m03_norm_check["all_match"] and m03_norm_check["entry_count"] == 10

    # 4. Isolated rebuild from M03 parent + apply D12-source.patch + byte-by-byte check of 7 files
    if SCRATCH_REBUILD.exists():
        shutil.rmtree(SCRATCH_REBUILD)
    SCRATCH_REBUILD.mkdir(parents=True)
    archive_tar = SCRATCH_REBUILD / "m03.tar"
    patch_file = SCRATCH_REBUILD / "D12-source.patch"
    repo_copy = SCRATCH_REBUILD / "repo"
    repo_copy.mkdir()
    archive_tar.write_bytes(git_bytes("archive", parent))
    patch_file.write_bytes(patch_bytes)
    subprocess.check_call(["tar", "-xf", str(archive_tar), "-C", str(repo_copy)])
    subprocess.check_call(["git", "apply", "--check", str(patch_file)], cwd=str(repo_copy))
    subprocess.check_call(["git", "apply", str(patch_file)], cwd=str(repo_copy))

    rebuilt_files = sorted(
        p.relative_to(repo_copy).as_posix() for p in repo_copy.rglob("*") if p.is_file()
    )
    expected_rebuilt_files = sorted(set(parent_tree.keys()) | set(SEVEN_NEW_SOURCE_FILES))
    assert rebuilt_files == expected_rebuilt_files

    seven_file_comparisons = []
    for rel in SEVEN_NEW_SOURCE_FILES:
        rebuilt_bytes = (repo_copy / rel).read_bytes()
        cand_bytes = git_bytes("show", f"{candidate}:{rel}")
        assert rebuilt_bytes == cand_bytes
        seven_file_comparisons.append({
            "path": rel,
            "size_bytes": len(rebuilt_bytes),
            "rebuilt_sha256": sha256_bytes(rebuilt_bytes),
            "candidate_sha256": sha256_bytes(cand_bytes),
            "byte_identical": rebuilt_bytes == cand_bytes,
        })

    # Verify all 140 historical files in rebuilt directory match candidate
    for rel in parent_tree:
        assert (repo_copy / rel).read_bytes() == git_bytes("show", f"{candidate}:{rel}")

    report = {
        "task_id": "waynewayne893/ai-workflow#5",
        "review_id": "WF5-BR-B2-INTEGRATION-AGY-001",
        "authorization_ref": "WF5-BR-B2-INTEGRATION-AGY-HAR-001",
        "status": "PASS",
        "commits": commits_check,
        "remote_candidate_branch": {
            "branch": "experiment/wf5-bridge-b2-integration-001",
            "ls_remote_sha": remote_candidate_sha,
            "matches_fixed_candidate": remote_candidate_sha == candidate,
        },
        "candidate_tree_match": candidate_tree_match,
        "core_independent_review_request_changes": core_review_has_request_changes,
        "diff_summary": {
            "parent": parent,
            "candidate": candidate,
            "total_changed": len(diff_entries),
            "added_count": len(added_files),
            "modified_or_deleted_count": len(non_added_files),
            "added_files": sorted(added_files),
            "historical_parent_files": len(parent_tree),
            "historical_files_all_unchanged": historical_unchanged,
        },
        "protected_files": {
            "experimental3_schemas": schema_checks,
            "shared_contract": shared_contract_check,
            "inherited_fix01_bridge_files_count": len(fix01_b2_tree),
            "inherited_fix01_bridge_files_all_unchanged": fix01_b2_tree == cand_b2_inherited,
        },
        "source_patch": {
            "path": patch_path,
            "expected_sha256": EXPECTED_SOURCE_PATCH_SHA256,
            "actual_sha256": patch_sha,
            "match": patch_sha == EXPECTED_SOURCE_PATCH_SHA256,
            "size_bytes": len(patch_bytes),
        },
        "candidate_manifest": candidate_manifest,
        "historical_manifests": {
            "m02_original_d11": m02_raw_bom_check,
            "m02_normalized": m02_norm_check,
            "m03_original_d11": m03_raw_bom_check,
            "m03_normalized": m03_norm_check,
        },
        "isolated_patch_rebuild": {
            "scratch_dir": str(repo_copy),
            "rebuilt_file_count": len(rebuilt_files),
            "expected_file_count": len(expected_rebuilt_files),
            "seven_new_files_all_byte_identical": all(x["byte_identical"] for x in seven_file_comparisons),
            "seven_new_files": seven_file_comparisons,
        },
    }

    out_file = OUT_DIR / "D02-integrity-results.json"
    out_file.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"INTEGRITY_PASS entries={candidate_manifest['entry_count']} diff={len(added_files)} rebuild7=7/7")


if __name__ == "__main__":
    main()
