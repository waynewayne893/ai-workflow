#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import os
import shutil
from pathlib import Path

EV_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EV_DIR.parents[3]
REL_PREFIX = EV_DIR.relative_to(REPO_ROOT).as_posix()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def clean_caches(root: Path) -> None:
    for p in list(root.rglob("__pycache__")):
        if p.is_dir():
            shutil.rmtree(p)
    for p in list(root.rglob("*.pyc")):
        if p.is_file():
            p.unlink()


def first_tap_rel(subdir: str) -> str:
    taps = sorted((EV_DIR / subdir).glob("*.tap"))
    if not taps:
        raise RuntimeError(f"No .tap found in {subdir}")
    return taps[0].relative_to(EV_DIR).as_posix()


def main() -> None:
    clean_caches(EV_DIR)

    all_files_for_receipt: list[Path] = []
    for p in EV_DIR.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(EV_DIR).as_posix()
        if rel in {"D10-db02-review-receipt.json", "D11-SHA256SUMS"}:
            continue
        if "__pycache__" in p.parts or rel.endswith(".pyc"):
            continue
        all_files_for_receipt.append(p)

    all_files_for_receipt.sort(key=lambda p: p.relative_to(EV_DIR).as_posix())
    artifacts = [
        {
            "url": p.relative_to(EV_DIR).as_posix(),
            "sha256": sha256_file(p),
        }
        for p in all_files_for_receipt
    ]

    receipt = {
        "schema_version": 1,
        "task_id": "waynewayne893/ai-workflow#5",
        "stage": "WF5-BR-B2-INTEGRATION-AGY-002",
        "attempt": 1,
        "input_commit_sha": "9d0535e02da38b436109c93222adc375872ecf20",
        "candidate_commit_sha": "e9bd2a408e50850526bd40f9fda924367ecb44b4",
        "candidate_tree_sha": "3451b6a4a931488673cd027208988e9a6b028bf3",
        "candidate_branch": "fix/wf5-bridge-b2-integration-fix01",
        "candidate_patch_sha256": "5ec4e819fab938ca597b6dfd1c7184bd0205256c827209147e4e5ed97f94bafb",
        "candidate_manifest_sha256": "e3ab58b6552aaf17bfb19e6b3b3cc9ffad5ec0ccf7a4e5a18e5417f15c49e4ea",
        "run_inputs": {
            "scope": "R2 Limited Independent Static and Mock Verification",
            "upstream_repo": "deepseek-ai/deepseek-harness",
            "upstream_commit": "9c2670d3bce5275e0d1610272958121af87787bb",
            "experimental_interface": "0.2.0-experimental.3",
            "shared_contract": "0.3.0-draft / NOT FROZEN",
            "shared_contract_blob": "7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8",
            "core_g0_021_inputs": [
                "a51aa63165a86c26e1b4c079e9cc9647b130c199",
                "2437fdaa0b2c3ce8c9c814761d7725a44ed36a2e",
            ],
            "node_version": "v22.23.5",
            "python_version": "3.12.16",
            "schema_engine": "jsonschema 4.26.0 (Draft202012Validator)",
            "tsc_status": "UNVERIFIED",
            "repro_rounds": 2,
            "tests_per_round": 102,
            "original_preserved_count": 67,
            "original_executed_count": 88,
            "independent_boundary_tests": 10,
        },
        "executor": "Antigravity Remote Agent",
        "authorization": {
            "level": "R2",
            "scope": (
                "Isolated FIX01 integrity audit, two-round 102-test reproduction, 67/88 preservation review, "
                "Draft 2020-12 schema/FX06 verification, 10 independent boundary/concurrency tests, and "
                "scoped delivery to review/wf5-bridge-b2-integration-agy-002 + single Issue #5 receipt comment"
            ),
            "ref": "WF5-BR-B2-INTEGRATION-AGY-HAR-002",
        },
        "criteria_ref": "https://github.com/waynewayne893/ai-workflow/issues/5",
        "runs": [
            {
                "provider": "antigravity-isolated-local-node",
                "id": "historical-agy001-12-probes-on-7dee54ff",
                "url": first_tap_rel("D03-reproduction/historical-agy001-baseline"),
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "diagnostic-agy001-12-probes-on-e9bd2a40",
                "url": first_tap_rel("D03-reproduction/historical-agy001-on-fix01"),
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "repro-round-1",
                "url": "D03-reproduction/round-1/suite.tap",
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "repro-round-2",
                "url": "D03-reproduction/round-2/suite.tap",
            },
            {
                "provider": "antigravity-isolated-python-jsonschema",
                "id": "schema-validation-draft-2020-12",
                "url": "D07-schema-and-fixture-results.json",
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "independent-boundary-tests-10",
                "url": "D08-boundary-tests/independent.tap",
            },
        ],
        "artifacts": artifacts,
        "status": {
            "execution": "succeeded",
            "review": "failed",
            "acceptance": "pending",
        },
        "verdict": "REQUEST CHANGES",
        "stop_point": "READY FOR HUMAN INTEGRATION FIX01 ACCEPTANCE REVIEW",
        "findings": [
            "INT-FIX01-F01",
            "INT-FIX01-F02",
            "INT-FIX01-F03",
            "INT-FIX01-F04",
        ],
        "review_ref": "D01-independent-fix01-review-decision.md",
        "acceptance_ref": None,
        "failure": None,
    }

    receipt_path = EV_DIR / "D10-db02-review-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Build D11-SHA256SUMS across ALL files under EV_DIR except D11-SHA256SUMS itself
    clean_caches(EV_DIR)
    all_files_for_sums: list[tuple[str, Path]] = []
    for p in EV_DIR.rglob("*"):
        if not p.is_file():
            continue
        rel_ev = p.relative_to(EV_DIR).as_posix()
        if rel_ev == "D11-SHA256SUMS":
            continue
        if "__pycache__" in p.parts or rel_ev.endswith(".pyc"):
            continue
        rel_repo = f"{REL_PREFIX}/{rel_ev}"
        all_files_for_sums.append((rel_repo, p))

    all_files_for_sums.sort(key=lambda item: item[0].encode("utf-8"))
    lines = [f"{sha256_file(p)}  {rel_repo}\n" for rel_repo, p in all_files_for_sums]
    sums_path = EV_DIR / "D11-SHA256SUMS"
    sums_path.write_text("".join(lines), encoding="utf-8")

    print(json.dumps({
        "receipt_artifacts_count": len(artifacts),
        "sums_entries_count": len(lines),
        "receipt_sha256": sha256_file(receipt_path),
        "sums_sha256": sha256_file(sums_path),
    }, indent=2))


if __name__ == "__main__":
    main()
