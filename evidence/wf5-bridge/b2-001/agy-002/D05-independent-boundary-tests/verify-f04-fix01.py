#!/usr/bin/env python3
import hashlib
import json
import pathlib
import subprocess

ART_DIR = pathlib.Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch" / "wf5-br-b2-agy-002"
OUT = ART_DIR / "wf5-br-b2-agy-002"
FIX01 = WORK / "repo-fix01"

TARGET_SHA256 = "3b9940880a728886d119ea88654a0a66e48719f2936a6f9ed3a2e720c61d2d01"


def main():
    all_files = subprocess.check_output(["git", "ls-files"], cwd=FIX01, text=True).splitlines()
    har002_name_hits = [f for f in all_files if "har-002" in f.lower()]
    sha_hits = []
    for rel in all_files:
        p = FIX01 / rel
        if p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() == TARGET_SHA256:
            sha_hits.append(rel)

    d09_text = (FIX01 / "evidence/wf5-bridge/b2-001/fix01/D09-authorization-index.md").read_text(encoding="utf-8")
    d10_obj = json.loads((FIX01 / "evidence/wf5-bridge/b2-001/fix01/D10-db02-fix01.json").read_text(encoding="utf-8"))

    res = {
        "fix01_commit": "06eb9ce04e0aac9499aee8243e4235a40f9ec87d",
        "har002_target_sha256": TARGET_SHA256,
        "har002_files_in_fix01_tree": har002_name_hits,
        "har002_sha256_hits_in_fix01_tree": sha_hits,
        "d09_index_present": True,
        "d09_acknowledges_remote_readback_unavailable": "独立远端读回仍不可用" in d09_text,
        "d09_records_expected_sha256": TARGET_SHA256 in d09_text,
        "d09_records_handoff_path_mapping": "experiments/wf5-bridge-b2/HANDOFF-M02-M03.md" in d09_text,
        "d10_db02_fix01_authorization": d10_obj.get("authorization"),
        "d10_db02_fix01_criteria_ref": d10_obj.get("criteria_ref"),
        "remote_original_har002_readback_status": "UNVERIFIED (file absent from GitHub tree; full authorization text requires human-approved archive if GitHub-only auditability is required)",
    }

    (OUT / "D05-independent-boundary-tests" / "f04-fix01-check.json").write_text(json.dumps(res, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
