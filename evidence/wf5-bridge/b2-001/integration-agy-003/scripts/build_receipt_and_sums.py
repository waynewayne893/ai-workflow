#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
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
        "stage": "WF5-BR-B2-INTEGRATION-AGY-003",
        "attempt": 1,
        "input_commit_sha": "a5f7b3d25480e2979d16d7b9171f6ec89f57faf7",
        "candidate_commit_sha": "b8dbdf258557c71550dcb134600471b98c91dd7a",
        "candidate_tree_sha": "7e7fc157649d33cf230bd6c8ca48234a69401634",
        "candidate_branch": "fix/wf5-bridge-b2-integration-fix02",
        "candidate_patch_sha256": "04951b6d3ed61c0780307c5564cab283e818b6d740b4e1a8b1dffb23851dcc90",
        "candidate_manifest_sha256": "e90c5cb633076755523d3696480d12530464fb61a1edfd75884964e04a1a8481",
        "run_inputs": {
            "scope": "R2 Limited Independent Static and Mock Verification",
            "upstream_repo": "deepseek-ai/deepseek-harness",
            "upstream_commit": "9c2670d3bce5275e0d1610272958121af87787bb",
            "experimental_interface": "0.2.0-experimental.3",
            "shared_contract": "0.3.0-draft / NOT FROZEN",
            "shared_contract_blob": "7a3d29c1fbaf6751e8706dd4fa0f8f3d167c8ff8",
            "core_coordination_fixed_inputs": {
                "fix03": "5b2ff1782a82f1dc4f0b0e5a60ba6e5bd1598842",
                "review_003": "6f96981429eccca6649f08ba0abd6b36a9530f78",
            },
            "node_version": "v22.23.5",
            "python_version": "3.12.16",
            "schema_engine": "jsonschema 4.26.0 (Draft202012Validator)",
            "tsc_status": "UNVERIFIED",
            "repro_rounds": 2,
            "tests_per_round": 115,
            "original_preserved_count": 102,
            "original_67_identical": 65,
            "original_67_audit_only": 2,
            "independent_boundary_tests": 8,
            "agy001_safety_scenarios": 12,
            "agy002_safety_scenarios": 10,
        },
        "executor": "Antigravity Remote Agent",
        "authorization": {
            "level": "R2",
            "scope": (
                "Isolated FIX02 integrity audit, two-round 115-test reproduction, 67/102 preservation audit, "
                "Draft 2020-12 schema/fixture verification, RV05-RV10 independent boundary tests, "
                "and scoped delivery to review/wf5-bridge-b2-integration-agy-003 + single Issue #5 receipt comment"
            ),
            "ref": "WF5-BR-B2-INTEGRATION-AGY-HAR-003",
        },
        "criteria_ref": "https://github.com/waynewayne893/ai-workflow/issues/5",
        "runs": [
            {
                "provider": "antigravity-isolated-local-node",
                "id": "historical-agy001-12-probes-on-7dee54ff",
                "url": "D03-reproduction/historical-agy001-on-original/boundary.tap",
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "historical-agy002-10-probes-on-e9bd2a40",
                "url": "D03-reproduction/historical-agy002-on-fix01/independent.tap",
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
                "url": "D09-schema-and-fixture-results.json",
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "independent-boundary-tests-rv05-rv10",
                "url": "D08-boundary-tests/independent.tap",
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "agy001-12-safety-on-fix02",
                "url": "D08-boundary-tests/agy001-safety.tap",
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "agy002-10-safety-on-fix02",
                "url": "D08-boundary-tests/agy002-safety.tap",
            },
        ],
        "artifacts": artifacts,
        "status": {
            "execution": "succeeded",
            "review": "failed",
            "acceptance": "pending",
        },
        "verdict": "REQUEST CHANGES",
        "stop_point": "READY FOR HUMAN INTEGRATION FIX02 ACCEPTANCE REVIEW",
        "findings": [
            "INT-FIX02-F01",
            "INT-FIX02-F02",
            "INT-FIX02-F03",
            "INT-FIX02-F04",
            "INT-FIX02-F05",
            "INT-FIX02-F06",
            "INT-FIX02-F07",
        ],
        "review_ref": "D01-independent-fix02-review-decision.md",
        "acceptance_ref": None,
        "failure": None,
        "resource": {
            "usage_and_cost": "UNKNOWN",
            "external_activity": "UNKNOWN",
            "real_runtime_executions": 0,
            "external_model_api_calls": 0,
            "additional_purchases": 0,
            "agents_started": 0,
            "dependencies_installed": 0,
            "auto_schedules_enabled": 0,
        },
    }

    receipt_path = EV_DIR / "D10-db02-review-receipt.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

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

    print(
        json.dumps(
            {
                "receipt_artifacts_count": len(artifacts),
                "sums_entries_count": len(lines),
                "receipt_sha256": sha256_file(receipt_path),
                "sums_sha256": sha256_file(sums_path),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
