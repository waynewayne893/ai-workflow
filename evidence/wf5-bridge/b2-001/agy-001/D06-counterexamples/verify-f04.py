#!/usr/bin/env python3
import hashlib
import json
import pathlib
import subprocess

ART_DIR = pathlib.Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch" / "wf5-br-b2-agy-001"
OUT = ART_DIR / "wf5-br-b2-agy-001"
CAND = WORK / "repo-candidate"
B2_EV = CAND / "evidence" / "wf5-bridge" / "b2-001"

TARGET_FILENAME_SUBSTR = "HAR-002"
TARGET_SHA256 = "3b9940880a728886d119ea88654a0a66e48719f2936a6f9ed3a2e720c61d2d01"


def main():
    # 1. Scan all files in candidate commit for filename containing HAR-002 or blob matching TARGET_SHA256
    all_files = subprocess.check_output(
        ["git", "ls-files"], cwd=CAND, text=True
    ).splitlines()

    filename_hits = [f for f in all_files if TARGET_FILENAME_SUBSTR.lower() in f.lower()]
    sha_hits = []
    for rel in all_files:
        p = CAND / rel
        if p.is_file():
            h = hashlib.sha256(p.read_bytes()).hexdigest()
            if h == TARGET_SHA256:
                sha_hits.append(rel)

    # Check git log across candidate branch for any commit containing HAR-002
    har002_refs_in_repo = subprocess.run(
        ["rg", "-n", "HAR-002", str(B2_EV), str(CAND / "experiments/wf5-bridge-b2")],
        text=True, capture_output=True, check=False
    ).stdout.splitlines()

    # Inspect DB-02 JSON files
    db02_files = {}
    for name in ["DB-02-preflight-attempt-2.json", "DB-02-P1-attempt-1.json", "DB-02-P2-attempt-1.json"]:
        obj = json.loads((B2_EV / name).read_text(encoding="utf-8"))
        db02_files[name] = {
            "stage": obj.get("stage"),
            "attempt": obj.get("attempt"),
            "authorization": obj.get("authorization"),
            "criteria_ref": obj.get("criteria_ref"),
            "artifacts": obj.get("artifacts"),
            "previous_attempt": obj.get("previous_attempt"),
            "status": obj.get("status"),
        }

    # Check Issue #5 via gh CLI (read-only)
    issue5 = json.loads(subprocess.check_output(
        ["gh", "issue", "view", "5", "-R", "waynewayne893/ai-workflow", "--json", "number,title,state,url,body,comments"],
        text=True
    ))
    issue_body = issue5.get("body", "")
    issue_comments = issue5.get("comments", [])

    has_pending_in_issue5_body = "实施授权 PENDING" in issue_body
    har002_in_issue5 = ("HAR-002" in issue_body) or any("HAR-002" in c.get("body", "") for c in issue_comments)

    # Check ORIGINAL-PACKAGE-SHA256SUMS vs SHA256SUMS
    orig_lines = (B2_EV / "ORIGINAL-PACKAGE-SHA256SUMS").read_text(encoding="utf-8").splitlines()
    sha_lines = (B2_EV / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    orig_har_entry = [l for l in orig_lines if "HAR-002" in l]
    sha_har_entry = [l for l in sha_lines if "HAR-002" in l]

    # Check DB-02-P1-attempt-1 artifact path discrepancy
    p1_art_urls = [a["url"] for a in db02_files["DB-02-P1-attempt-1.json"]["artifacts"]]

    result = {
        "target_file_ref": "evidence/HAR-002-offline-input.txt",
        "expected_sha256_in_db02_and_orig_manifest": TARGET_SHA256,
        "candidate_commit": "c5ba2401d38fa6d07d80ed595b6de22bb701c595",
        "exists_in_candidate_tree_by_name": filename_hits,
        "exists_in_candidate_tree_by_sha256": sha_hits,
        "original_package_manifest_entry": orig_har_entry,
        "github_candidate_sha256sums_entry": sha_har_entry,
        "db02_records": db02_files,
        "issue_5_check": {
            "url": issue5.get("url"),
            "body_contains_pending_impl_auth": has_pending_in_issue5_body,
            "mentions_har002_anywhere": har002_in_issue5,
            "comments_count": len(issue_comments),
            "comment_urls": [c.get("url") for c in issue_comments],
        },
        "references_in_candidate_files": har002_refs_in_repo,
        "additional_path_discrepancy": {
            "db02_p1_artifact_urls": p1_art_urls,
            "note": "DB-02-P1-attempt-1.json uses offline-package relative path 'source/experiments/wf5-bridge-b2/HANDOFF-M02-M03.md' instead of repo path 'experiments/wf5-bridge-b2/HANDOFF-M02-M03.md'.",
        },
        "finding_status": "STATIC FINDING (evidence chain gap verified; original HAR-002 content UNVERIFIED)" if (not filename_hits and not sha_hits) else "NOT REPRODUCED",
        "gap_summary": (
            "All three DB-02 records (preflight attempt 2, P1 attempt 1, P2 attempt 1) cite "
            "authorization.ref='WF5-BR-B2-001-HAR-002' and criteria_ref='evidence/HAR-002-offline-input.txt', "
            "and DB-02-preflight-attempt-2.json cites its sha256 as 3b9940880a728886d119ea88654a0a66e48719f2936a6f9ed3a2e720c61d2d01 "
            "(matching ORIGINAL-PACKAGE-SHA256SUMS). However, neither evidence/HAR-002-offline-input.txt nor any blob "
            "with that SHA-256 exists in GitHub candidate commit c5ba2401d38fa6d07d80ed595b6de22bb701c595, and Issue #5 "
            "shows '实施授权 PENDING' with no HAR-002 approval text or verifiable approval link."
        ),
    }

    (OUT / "D06-counterexamples" / "f04-evidence.json").write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "filename_hits": filename_hits,
        "sha_hits": sha_hits,
        "har002_in_issue5": har002_in_issue5,
        "pending_in_issue5_body": has_pending_in_issue5_body,
        "orig_har_entry": orig_har_entry,
        "sha_har_entry": sha_har_entry,
    }, indent=2))


if __name__ == "__main__":
    main()
