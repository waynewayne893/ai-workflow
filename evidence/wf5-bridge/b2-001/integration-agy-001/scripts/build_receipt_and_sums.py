#!/usr/bin/env python3
"""Build D10-db02-review-receipt.json and D11-SHA256SUMS deterministically."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[5]
REL_BASE = "evidence/wf5-bridge/b2-001/integration-agy-001"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    receipt_path = OUT_DIR / "D10-db02-review-receipt.json"
    sums_path = OUT_DIR / "D11-SHA256SUMS"

    # Collect all artifacts excluding D10-db02-review-receipt.json itself and D11-SHA256SUMS
    artifact_files = sorted(
        p for p in OUT_DIR.rglob("*")
        if p.is_file() and p.name not in ("D10-db02-review-receipt.json", "D11-SHA256SUMS")
    )
    artifacts = [
        {
            "url": p.relative_to(OUT_DIR).as_posix(),
            "sha256": sha256_file(p),
        }
        for p in artifact_files
    ]

    receipt = {
        "schema_version": 1,
        "task_id": "waynewayne893/ai-workflow#5",
        "stage": "WF5-BR-B2-INTEGRATION-AGY-001",
        "attempt": 1,
        "input_commit_sha": "4b8b92226e727385abc288f994b86e51ee0e4cef",
        "candidate_commit_sha": "7dee54ff4b84439b08dc3c89699f862cef24a15c",
        "candidate_tree_sha": "b6cf82d1af4c678e3115e4a3e5ac6f281429363d",
        "candidate_branch": "experiment/wf5-bridge-b2-integration-001",
        "candidate_patch_sha256": "582b596b206f053206adba2c783a30bce50c3940f8f9467266c0d61124de9c82",
        "candidate_manifest_sha256": "6f404de08fc41be75d25f4e6c329ab91d2a93f2844444839a4868c794fa2e3b0",
        "run_inputs": {
            "scope": "R2 Independent Static Integration Review and Boundary Verification",
            "upstream_repo": "deepseek-ai/deepseek-harness",
            "upstream_commit": "9c2670d3bce5275e0d1610272958121af87787bb",
            "experimental_interface": "0.2.0-experimental.3",
            "shared_contract": "0.3.0-draft / NOT FROZEN",
            "core_independent_review": "04ec695fac31b7584fdd0bc3f40a3acfc8d9ce5a",
            "node_version": "v22.23.5",
            "python_version": "3.12.16",
            "schema_engine": "jsonschema 4.26.0 (Draft202012Validator)",
            "tsc_status": "UNVERIFIED",
            "repro_rounds": 2,
            "tests_per_round": 88,
            "boundary_tests": 12
        },
        "executor": "Antigravity Remote Agent",
        "authorization": {
            "level": "R2",
            "scope": "Isolated static integration review, two-round 88-test reproduction, universal Draft 2020-12 schema verification, 12 independent boundary tests, and limited delivery to review/wf5-bridge-b2-integration-agy-001 + single Issue #5 receipt comment",
            "ref": "WF5-BR-B2-INTEGRATION-AGY-HAR-001"
        },
        "criteria_ref": "https://github.com/waynewayne893/ai-workflow/issues/5",
        "runs": [
            {
                "provider": "antigravity-isolated-local-node",
                "id": "repro-round-1",
                "url": "D03-reproduction/round-1/suite.tap"
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "repro-round-2",
                "url": "D03-reproduction/round-2/suite.tap"
            },
            {
                "provider": "antigravity-isolated-python-jsonschema",
                "id": "schema-validation-draft-2020-12",
                "url": "D06-schema-verification.json"
            },
            {
                "provider": "antigravity-isolated-local-node",
                "id": "boundary-integration-tests-12",
                "url": "D07-boundary-tests/boundary.tap"
            }
        ],
        "artifacts": artifacts,
        "status": {
            "execution": "succeeded",
            "review": "failed",
            "acceptance": "pending"
        },
        "review_ref": "D01-independent-integration-review-report.md",
        "acceptance_ref": None,
        "failure": {
            "reason": "Reproduced 2 P0 core-invariant defects (DEFECT-1, DEFECT-2 violating WF5-INV-009 & WF5-INV-015: cross-source contradictory terminals allow erroneous RELEASED and unauthorized successor instance-2 launch) and 2 P1 integration defects (DEFECT-3 in src/dsh/capabilities.ts:46-50 dropping future-effective BLOCKED revocations & lacking source independence; DEFECT-4 in src/dsh/events.ts:240-241 letting sessionless wire messages satisfy expected_session_id).",
            "evidence_url": "D07-boundary-tests/boundary-results.json",
            "last_known_state": "Candidate 7dee54ff4b84439b08dc3c89699f862cef24a15c reviewed; formal verdict REQUEST CHANGES",
            "takeover_owner": "Human"
        },
        "judgments": {
            "integrity_and_patch": "PASS",
            "two_round_reproduction": "PASS WITH NOTES",
            "original_67_preservation": "PASS",
            "capability_and_event_mapping": "REQUEST CHANGES",
            "fixture_and_schema_verification": "PASS WITH NOTES",
            "independent_boundary_tests": "REQUEST CHANGES",
            "m01_m02_m03_remediation": "PARTIAL",
            "core_compatibility": "PARTIAL",
            "overall_decision": "REQUEST CHANGES"
        },
        "resource_compliance": {
            "billing": "UNKNOWN",
            "subscription_only": True,
            "additional_purchase": False,
            "dependencies_installed": 0,
            "credentials_added": 0,
            "real_runtime_executions": 0,
            "external_model_api_calls": 0,
            "subagents_launched": 0,
            "schedules_created": 0,
            "candidate_source_modified": False
        },
        "historical_gates": {
            "P1-DSH-APPROVAL": "OPEN",
            "WF5-BR-R09": "OPEN",
            "WF5-G0-001-R3-DEVIATION-001": "OPEN",
            "DSH Engineering Write / E05-D": "BLOCKED",
            "E04-C": "DEFERRED",
            "CAP-C04": "DEFERRED / NON-BLOCKING",
            "G0-003-B": "NOT AUTHORIZED",
            "Shared Contract": "0.3.0-draft / NOT FROZEN",
            "B3 Real Runtime / Production Deployment": "BLOCKED"
        },
        "stop_point": "READY FOR HUMAN INTEGRATION ACCEPTANCE REVIEW",
        "recorded_at_utc": datetime.now(timezone.utc).isoformat()
    }
    receipt_path.write_text(json.dumps(receipt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Now build D11-SHA256SUMS covering EVERY file in OUT_DIR except D11-SHA256SUMS itself
    all_files = sorted(
        p for p in OUT_DIR.rglob("*")
        if p.is_file() and p.name != "D11-SHA256SUMS"
    )
    lines = [
        f"{sha256_file(p)}  {REL_BASE}/{p.relative_to(OUT_DIR).as_posix()}"
        for p in all_files
    ]
    sums_bytes = ("\n".join(lines) + "\n").encode("utf-8")
    assert not sums_bytes.startswith(b"\xef\xbb\xbf")
    sums_path.write_bytes(sums_bytes)
    print(
        f"BUILT_RECEIPT_AND_SUMS entries={len(lines)} "
        f"receipt_sha={sha256_file(receipt_path)} "
        f"d11_self_sha={hashlib.sha256(sums_bytes).hexdigest()}"
    )


if __name__ == "__main__":
    main()
