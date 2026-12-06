#!/usr/bin/env python3
"""Independent verification of fixed upstream deepseek-ai/deepseek-harness protocol & sources."""

from __future__ import annotations

import base64
import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[5]
OUT_DIR = Path(__file__).resolve().parents[1]

UPSTREAM_REPO = "deepseek-ai/deepseek-harness"
UPSTREAM_COMMIT = "9c2670d3bce5275e0d1610272958121af87787bb"
EXPECTED_UPSTREAM_TREE = "6ec0fcdcaf38bdf8ffa6675e30b036dc104a1ece"


def gh_json(endpoint: str) -> dict:
    raw = subprocess.check_output(["gh", "api", endpoint])
    return json.loads(raw.decode("utf-8"))


def extract_interface_keys(ts_text: str, interface_name: str) -> list[str]:
    m = re.search(rf"export interface {re.escape(interface_name)}\s*\{{(.*?)\n\}}", ts_text, re.S)
    assert m, f"Interface not found: {interface_name}"
    body = m.group(1)
    return re.findall(r"^\s*'([^']+)'\s*:", body, re.M)


def main() -> None:
    commit_info = gh_json(f"repos/{UPSTREAM_REPO}/commits/{UPSTREAM_COMMIT}")
    assert commit_info["sha"] == UPSTREAM_COMMIT
    tree_sha = commit_info["commit"]["tree"]["sha"]
    assert tree_sha == EXPECTED_UPSTREAM_TREE

    codex_sources = json.loads(
        (REPO / "evidence/wf5-bridge/b2-001/integration-001/D03-protocol-sources.json").read_text(encoding="utf-8")
    )
    assert codex_sources["commit"] == UPSTREAM_COMMIT
    assert codex_sources["tree"] == EXPECTED_UPSTREAM_TREE

    file_checks = {}
    contents: dict[str, str] = {}
    for path, meta in codex_sources["source_files"].items():
        obj = gh_json(f"repos/{UPSTREAM_REPO}/contents/{path}?ref={UPSTREAM_COMMIT}")
        raw_bytes = base64.b64decode(obj["content"])
        actual_sha = hashlib.sha256(raw_bytes).hexdigest()
        ok = (
            obj["sha"] == meta["git_blob_sha"]
            and len(raw_bytes) == meta["size"]
            and actual_sha == meta["sha256"]
        )
        assert ok, f"Upstream mismatch for {path}"
        file_checks[path] = {
            "git_blob_sha": obj["sha"],
            "size_bytes": len(raw_bytes),
            "sha256": actual_sha,
            "matches_codex_record": ok,
        }
        contents[path] = raw_bytes.decode("utf-8")

    types_ts = contents["packages/sdk/protocol/src/types.ts"]
    req_keys = extract_interface_keys(types_ts, "HarnessSdkRequestMap")
    notif_keys = extract_interface_keys(types_ts, "HarnessSdkNotificationMap")
    host_req_keys = extract_interface_keys(types_ts, "HarnessSdkHostRequestMap")
    client_req_keys = extract_interface_keys(types_ts, "HarnessSdkClientRequestMap")

    assert req_keys == [
        "initialize",
        "session/prompt",
        "session/query",
        "session/resume",
        "session/wait",
        "session/working-directory/get",
        "session/working-directory/set",
        "shutdown",
    ]
    assert sorted(notif_keys) == sorted([
        "user-question.cancelled",
        "session.event",
        "session.status",
        "session.query.completed",
        "subagent.started",
        "subagent.finished",
    ])
    assert host_req_keys == ["user-question/ask"]
    assert client_req_keys == ["approval/request"]
    has_session_cancel = "cancel" in " ".join(req_keys)

    # Verify server.ts switch cases
    server_ts = contents["packages/sdk/server/src/server.ts"]
    server_cases = [
        m for m in req_keys if f"case '{m}':" in server_ts
    ]
    assert server_cases == req_keys

    # Verify dispose.ts teardown steps
    dispose_ts = contents["packages/sdk/client/src/dispose.ts"]
    dispose_checks = {
        "has_stdin_end": "child.stdin?.end()" in dispose_ts,
        "has_sigterm": "child.kill('SIGTERM')" in dispose_ts,
        "has_sigkill": "child.kill('SIGKILL')" in dispose_ts,
        "skips_sigterm_on_win32": "platform !== 'win32'" in dispose_ts,
    }
    assert all(dispose_checks.values())

    # Verify core/session/src/types.ts SessionEvent & step/start & turn/end
    session_types_ts = contents["packages/core/session/src/types.ts"]
    session_checks = {
        "has_step_start": "'step/start': { turn: number; step: number }" in session_types_ts,
        "has_turn_end": "'turn/end': { turn: number; reason: TurnEndReason }" in session_types_ts,
        "has_session_event_time": "time: number" in session_types_ts or "/** Unix epoch milliseconds. */" in session_types_ts,
        "has_session_event_seq": "seq: SessionSeq" in session_types_ts,
    }
    assert all(session_checks.values())

    # Verify capability mapping & events.ts coverage
    cap_map = json.loads(
        (REPO / "experiments/wf5-bridge-b2/src/dsh/capability-mapping.json").read_text(encoding="utf-8")
    )
    ops = list(cap_map["operations"].keys())
    expected_ops = [
        "capabilities", "health", "quota", "start", "status", "cancel",
        "checkpoint", "resume", "receipt", "reconcile", "verify_stop",
    ]
    assert ops == expected_ops
    all_static_safe = all(
        row["availability"] == "UNKNOWN" and row["admission"] == "PENDING"
        for row in cap_map["operations"].values()
    )
    assert all_static_safe

    out = {
        "task_id": "waynewayne893/ai-workflow#5",
        "review_id": "WF5-BR-B2-INTEGRATION-AGY-001",
        "upstream_repository": UPSTREAM_REPO,
        "upstream_commit": UPSTREAM_COMMIT,
        "upstream_tree": tree_sha,
        "upstream_files_verified": len(file_checks),
        "source_files": file_checks,
        "extracted_wire_surface": {
            "requests": req_keys,
            "notifications": notif_keys,
            "host_requests": host_req_keys + client_req_keys,
            "per_session_cancel_rpc_present": has_session_cancel,
            "server_switch_cases_matched": server_cases == req_keys,
        },
        "dispose_teardown_verified": dispose_checks,
        "session_event_types_verified": session_checks,
        "capability_mapping_operations_count": len(ops),
        "capability_mapping_all_unknown_pending": all_static_safe,
    }
    (OUT_DIR / "D05-upstream-protocol-verification.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(f"UPSTREAM_PROTOCOL_PASS files={len(file_checks)} req={len(req_keys)} notif={len(notif_keys)} host={len(host_req_keys)+len(client_req_keys)}")


if __name__ == "__main__":
    main()
