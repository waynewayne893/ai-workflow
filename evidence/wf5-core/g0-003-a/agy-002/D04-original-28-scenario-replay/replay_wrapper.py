#!/usr/bin/env python3
"""Unmodified replay wrapper for AGY-001 independent_counterexamples.py (SHA256=3cbb5286...).

Executes the exact original script AST in isolated child Python processes with runtime-only
path overrides for WORK, OUT, and CE_TARGET so zero AGY-001 or FIX02 source files are touched.
"""

import ast
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-core-g0-003-a-agy-002"
OUT = ART_DIR / "wf5-core-g0-003-a-agy-002"
REPLAY_OUT = OUT / "D04-original-28-scenario-replay"

ORIG_SCRIPT = WORK / "repo-agy001/evidence/wf5-core/g0-003-a/agy-001/D04-D07-counterexamples/independent_counterexamples.py"
EXP_ORIG_SCRIPT_SHA = "3cbb52861072d02b7e0ef79e800de88ddffd949328fb0dd8a516b6ffed10fa16"
PROTO_REL = Path("prototypes/g0-003-atomic-state-mock")


def raw_sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


CHILD_BOOTSTRAP = r"""
import ast, pathlib, sys
script_path, ce_target_dir, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]
src = pathlib.Path(script_path).read_text(encoding="utf-8")
tree = ast.parse(src, filename=script_path)
for node in tree.body:
    if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
        name = node.targets[0].id
        if name == "OUT":
            node.value = ast.Call(func=ast.Name(id="Path", ctx=ast.Load()), args=[ast.Constant(value=out_dir)], keywords=[])
        elif name == "CE_TARGET":
            node.value = ast.Call(func=ast.Name(id="Path", ctx=ast.Load()), args=[ast.Constant(value=ce_target_dir)], keywords=[])
ast.fix_missing_locations(tree)
ns = {"__name__": "__main__", "__file__": script_path}
exec(compile(tree, script_path, "exec"), ns)
"""


def replay_on(label: str, repo_dir: Path):
    assert raw_sha256(ORIG_SCRIPT) == EXP_ORIG_SCRIPT_SHA
    ce_dir = WORK / f"replay-ce-{label}"
    out_tmp = WORK / f"replay-out-{label}"
    for d in (ce_dir, out_tmp):
        if d.exists():
            shutil.rmtree(d)
    ce_dir.mkdir(parents=True)
    (out_tmp / "D04-D07-counterexamples").mkdir(parents=True)
    for fn in ("atomic_state.py", "mock.py"):
        shutil.copy2(repo_dir / PROTO_REL / fn, ce_dir / fn)

    before_hashes = {fn: raw_sha256(ce_dir / fn) for fn in ("atomic_state.py", "mock.py")}
    proc = subprocess.run(
        [sys.executable, "-B", "-c", CHILD_BOOTSTRAP, str(ORIG_SCRIPT), str(ce_dir), str(out_tmp)],
        cwd=ce_dir,
        text=True,
        capture_output=True,
    )
    after_hashes = {fn: raw_sha256(ce_dir / fn) for fn in ("atomic_state.py", "mock.py")}
    assert before_hashes == after_hashes
    assert raw_sha256(ORIG_SCRIPT) == EXP_ORIG_SCRIPT_SHA

    (REPLAY_OUT / f"replay-{label}.stdout.txt").write_text(proc.stdout, encoding="utf-8")
    (REPLAY_OUT / f"replay-{label}.stderr.txt").write_text(proc.stderr, encoding="utf-8")
    res_src = out_tmp / "D04-D07-counterexamples/counterexamples-results.json"
    res_dst = REPLAY_OUT / f"replay-{label}.results.json"
    if res_src.is_file():
        shutil.copy2(res_src, res_dst)
        parsed = json.loads(res_src.read_text(encoding="utf-8"))
    else:
        parsed = None
    return {
        "label": label,
        "exit_code": proc.returncode,
        "stderr_len": len(proc.stderr),
        "hashes": before_hashes,
        "parsed": parsed,
    }


def main():
    REPLAY_OUT.mkdir(parents=True, exist_ok=True)
    r_fix01 = replay_on("fix01", WORK / "repo-fix01")
    r_fix02 = replay_on("fix02", WORK / "repo-fix02")

    s_fix01 = {s["id"]: s for s in r_fix01["parsed"]["scenarios"]} if r_fix01["parsed"] else {}
    s_fix02 = {s["id"]: s for s in r_fix02["parsed"]["scenarios"]} if r_fix02["parsed"] else {}
    all_ids = list(s_fix01.keys()) if s_fix01 else list(s_fix02.keys())

    comparison = []
    changed_ids = []
    for sid in all_ids:
        a = s_fix01.get(sid)
        b = s_fix02.get(sid)
        a_sum = a["summary"] if a else None
        b_sum = b["summary"] if b else None
        # Normalize dynamic runtime_epoch / admission_id / sender UUIDs when checking equivalence
        def norm(obj):
            if isinstance(obj, dict):
                out = {}
                for k, v in obj.items():
                    if k in {"epoch", "admission_id", "sender"} and isinstance(v, str) and len(v) == 32:
                        out[k] = "<UUID>"
                    elif k == "elapsed_seconds":
                        out[k] = "<ELAPSED>"
                    else:
                        out[k] = norm(v)
                return out
            if isinstance(obj, list):
                return [norm(x) for x in obj]
            return obj

        same = norm(a_sum) == norm(b_sum)
        if not same:
            changed_ids.append(sid)
        comparison.append({
            "id": sid,
            "category": (b or a)["category"],
            "title": (b or a)["title"],
            "before_fix01": a_sum,
            "after_fix02": b_sum,
            "normalized_equivalent": same,
        })

    out_summary = {
        "original_script_sha256_expected": EXP_ORIG_SCRIPT_SHA,
        "original_script_sha256_verified": raw_sha256(ORIG_SCRIPT),
        "fix01_exit_code": r_fix01["exit_code"],
        "fix02_exit_code": r_fix02["exit_code"],
        "total_scenarios": len(comparison),
        "changed_scenarios_count": len(changed_ids),
        "changed_scenarios": changed_ids,
        "scenarios": comparison,
    }
    (REPLAY_OUT / "before-after-28-comparison.json").write_text(
        json.dumps(out_summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print("D04 replay summary:")
    print("  orig script sha match:", raw_sha256(ORIG_SCRIPT) == EXP_ORIG_SCRIPT_SHA)
    print("  fix01 rc:", r_fix01["exit_code"], "fix02 rc:", r_fix02["exit_code"])
    print("  changed scenarios:", changed_ids)


if __name__ == "__main__":
    main()
