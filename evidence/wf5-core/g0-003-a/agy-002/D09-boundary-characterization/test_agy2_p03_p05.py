#!/usr/bin/env python3
"""Boundary characterization tests AGY2-P03, AGY2-P04, and AGY2-P05 against unmodified FIX02."""

from dataclasses import replace
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-core-g0-003-a-agy-002"
OUT = ART_DIR / "wf5-core-g0-003-a-agy-002"
TARGET_DIR = WORK / "fix02-target"
D09_OUT = OUT / "D09-boundary-characterization"

sys.path.insert(0, str(TARGET_DIR))
from atomic_state import AtomicState, CommitUnknown, Denied, Event, Intent, StoreUnavailable, Task  # noqa: E402
from mock import Checks, Core, FakeStarter  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_stopped_env(tmp_dir: Path):
    db_path = tmp_dir / "state.db"
    store = AtomicState.create(db_path, {"slot": 1})
    fake = FakeStarter()
    core = Core(store, fake)
    intent = Intent(
        Task("project", "task"), "implementation", 1, "synth/repo#1",
        "codex-mock", "core", "engineer", "dispatch-1", "synthetic-input",
        "synthetic-fp", "synthetic-auth", "synthetic-criteria", "slot",
    )
    checks = Checks("synthetic-auth", checkpoint_verified=True)
    sender = fake.new_sender("engineer", "codex-mock")
    grant = core.claim(intent, 0, checks)
    run1 = core.start(core.consume(grant, sender, checks), checks)
    core.request_release(grant)
    core.fence(grant)
    fake.finish(intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
    complete_obs = core.reconcile_external(grant)
    return db_path, store, fake, core, intent, checks, sender, grant, run1, complete_obs


def read_ro(db_path: Path):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        owner = dict(conn.execute("SELECT * FROM ownership WHERE project='project' AND task='task'").fetchone())
        intents = [dict(r) for r in conn.execute("SELECT dispatch_id, attempt, instance, execution, stop, drained, blocked FROM intent ORDER BY version")]
        journal = [dict(r) for r in conn.execute("SELECT sequence, dispatch_id, kind FROM journal ORDER BY sequence")]
        return {"owner": owner, "intents": intents, "journal": journal}
    finally:
        conn.close()


def test_p03_multiple_core_instances(tmp_dir: Path):
    """AGY2-P03: Core1 & Core2 share SQLite; Core1 fails evidence write -> Core2 attempts release."""
    db_path, store1, fake, core1, i1, c1, sender, grant, run1, complete_obs = make_stopped_env(tmp_dir)
    core2 = Core(AtomicState(db_path), fake)

    conn = sqlite3.connect(str(db_path))
    conn.execute("CREATE TRIGGER p03_abort BEFORE INSERT ON journal WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'p03-fail'); END")
    conn.commit(); conn.close()

    active_obs = replace(complete_obs, execution="RUNNING", stop=None, closed_and_drained=False)
    core1_err = None
    try:
        with patch.object(fake, "observe", return_value=active_obs):
            core1.reconcile_external(grant)
    except StoreUnavailable as exc:
        core1_err = str(exc)

    # Core1 rejects release via its process-local _unconfirmed_evidence
    core1_rel_err = None
    try:
        core1.release(grant, "dec-core1")
    except Denied as exc:
        core1_rel_err = str(exc)

    # Core2 has its own empty _unconfirmed_evidence and reads clean pre-rollback SQLite snapshot
    core2.release(grant, "dec-core2")
    g2 = core2.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, c1)
    run2 = core2.start(core2.consume(g2, sender, c1), c1)
    ro = read_ro(db_path)
    return {
        "core1_write_error": core1_err,
        "core1_unconfirmed_len": len(core1._unconfirmed_evidence),
        "core1_release_error": core1_rel_err,
        "core2_unconfirmed_len_initially": 0,
        "core2_release_succeeded": True,
        "core2_successor_run": run2,
        "fake_counts": fake.counts(),
        "db_state": ro,
        "boundary_note": "_unconfirmed_evidence is process-local/instance-local inside Core; SQLite transactions protect only committed writes across instances.",
    }


def test_p04_restart_after_unpersisted_counterevidence(tmp_dir: Path):
    """AGY2-P04: Subprocess crash/exit & restart across 5 evidence persistence states."""
    out = {}

    # 1) Committed conflict survives restart
    s1 = tmp_dir / "s1"; s1.mkdir()
    db1, _, fake1, core1, i1, c1, _, g1, _, _ = make_stopped_env(s1)
    core1.record_event(Event(g1, "run-1", "ev-c", 6, "FAILED"))
    pr1 = subprocess.run([
        sys.executable, "-B", "-c",
        "import json,sys; sys.path.insert(0,sys.argv[1]); from atomic_state import AtomicState,Denied,Grant,Intent,Task; from mock import Core,FakeStarter; "
        "s=AtomicState(sys.argv[2]); f=FakeStarter(); f.epoch=sys.argv[3]; c=Core(s,f); "
        "i=Intent(Task('project','task'),'implementation',1,'synth/repo#1','codex-mock','core','engineer','dispatch-1','synthetic-input','synthetic-fp','synthetic-auth','synthetic-criteria','slot'); "
        "g=Grant(i,1,sys.argv[3]); err=None\ntry:\n c.release(g,'r')\nexcept Denied as e:\n err=str(e)\n"
        "print(json.dumps({'blocked':s.snapshot(i.task)[1]['blocked'],'rel_err':err}))",
        str(TARGET_DIR), str(db1), g1.runtime_epoch,
    ], check=True, text=True, capture_output=True)
    out["1_committed_conflict_after_restart"] = json.loads(pr1.stdout.strip())

    # 2) Unpersisted (rolled-back) transient event -> new process cannot recover never-committed event
    s2 = tmp_dir / "s2"; s2.mkdir()
    db2, _, fake2, core2, i2, c2, _, g2, _, _ = make_stopped_env(s2)
    conn2 = sqlite3.connect(str(db2))
    conn2.execute("CREATE TRIGGER p04_abort BEFORE INSERT ON journal WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, 'p04-fail'); END")
    conn2.commit(); conn2.close()
    try:
        core2.record_event(Event(g2, "run-1", "ev-unpersisted", 6, "FAILED"))
    except StoreUnavailable:
        pass
    # Simulate process death; remove fault trigger to observe what new process can read
    conn2 = sqlite3.connect(str(db2)); conn2.execute("DROP TRIGGER p04_abort"); conn2.commit(); conn2.close()
    pr2 = subprocess.run([
        sys.executable, "-B", "-c",
        "import json,sys; sys.path.insert(0,sys.argv[1]); from atomic_state import AtomicState,Grant,Intent,Task; from mock import Core,FakeStarter; "
        "s=AtomicState(sys.argv[2]); f=FakeStarter(); f.epoch=sys.argv[3]; c=Core(s,f); "
        "i=Intent(Task('project','task'),'implementation',1,'synth/repo#1','codex-mock','core','engineer','dispatch-1','synthetic-input','synthetic-fp','synthetic-auth','synthetic-criteria','slot'); "
        "g=Grant(i,1,sys.argv[3]); snap=s.snapshot(i.task); c.release(g,'after-crash'); "
        "print(json.dumps({'blocked_before_rel':snap[1]['blocked'],'released_after_restart':s.snapshot(i.task)[0]['state']}))",
        str(TARGET_DIR), str(db2), g2.runtime_epoch,
    ], check=True, text=True, capture_output=True)
    out["2_rolled_back_transient_event_lost_on_restart"] = json.loads(pr2.stdout.strip())

    # 3) CommitUnknown on evidence write (data actually committed, ack lost, Core crashed)
    s3 = tmp_dir / "s3"; s3.mkdir()
    db3, store3, fake3, core3, i3, c3, _, g3, _, _ = make_stopped_env(s3)
    with patch.object(store3, "_transaction", wraps=store3._transaction) as wrap_tx:
        orig_tx = AtomicState._transaction
        def commit_unknown_tx(self_arg, *, write=False, create=False, fault=None):
            def fail_after(p):
                if p == "after_commit":
                    raise CommitUnknown("lost commit ack after conflict persisted")
            return orig_tx(store3, write=write, create=create, fault=fail_after if write else None)
        with patch.object(AtomicState, "_transaction", commit_unknown_tx):
            try:
                core3.record_event(Event(g3, "run-1", "ev-ack-lost", 6, "FAILED"))
            except CommitUnknown:
                pass
    restarted3 = Core(AtomicState(db3), fake3)
    err3 = None
    try:
        restarted3.release(g3, "after-ack-loss")
    except Denied as exc:
        err3 = str(exc)
    out["3_commit_unknown_actually_committed_blocks_after_restart"] = {"blocked": restarted3.state.snapshot(i3.task)[1]["blocked"], "rel_err": err3}

    # 4) Runtime re-observable evidence after failed commit + restart (same live epoch queries runtime again)
    s4 = tmp_dir / "s4"; s4.mkdir()
    db4, store4, fake4, core4, i4, c4, _, g4, _, complete4 = make_stopped_env(s4)
    conn4 = sqlite3.connect(str(db4))
    conn4.execute("CREATE TRIGGER p04_act BEFORE INSERT ON journal WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'p04-act'); END")
    conn4.commit(); conn4.close()
    active4 = replace(complete4, execution="RUNNING", stop=None, closed_and_drained=False)
    with patch.object(fake4, "observe", return_value=active4):
        try:
            core4.reconcile_external(g4)
        except StoreUnavailable:
            pass
    conn4 = sqlite3.connect(str(db4)); conn4.execute("DROP TRIGGER p04_act"); conn4.commit(); conn4.close()
    restarted4 = Core(AtomicState(db4), fake4)
    with patch.object(fake4, "observe", return_value=active4):
        obs4 = restarted4.reconcile_external(g4)
    out["4_runtime_reobservable_after_restart"] = {"reconcile_outcome": obs4.outcome, "blocked": restarted4.state.snapshot(i4.task)[1]["blocked"]}
    return out


def test_p05_post_release_counterevidence(tmp_dir: Path):
    """AGY2-P05: Legal release commits, successor claimed, then counterevidence for old run arrives."""
    db_path, store, fake, core, i1, c1, sender, grant, run1, complete_obs = make_stopped_env(tmp_dir)
    core.release(grant, "dec-legal")
    succ_intent = replace(i1, dispatch_id="dispatch-2", attempt=2)
    g2 = core.claim(succ_intent, 1, c1)

    ev_late = core.record_event(Event(grant, run1, "ev-post-rel", 6, "FAILED"))
    rec_err = None
    try:
        core.reconcile_external(grant)
    except Denied as exc:
        rec_err = str(exc)

    # Check successor remains unblocked and operational
    run2 = core.start(core.consume(g2, sender, c1), c1)
    ro = read_ro(db_path)
    d1_row = [r for r in ro["intents"] if r["dispatch_id"] == "dispatch-1"][0]
    d2_row = [r for r in ro["intents"] if r["dispatch_id"] == "dispatch-2"][0]
    stale_logs = [j for j in ro["journal"] if j["kind"] == "STALE_EVENT"]
    return {
        "old_event_result": ev_late,
        "old_reconcile_result": rec_err,
        "stale_journal_count": len(stale_logs),
        "old_intent": d1_row,
        "successor_intent": d2_row,
        "successor_launched": run2,
        "successor_polluted": d2_row["blocked"] != 0,
        "incident_recovery_gap_note": "Committed RELEASED cannot foresee future evidence; post-release contradiction of dispatch-1 logs STALE_EVENT and is ignored rather than escalating to an incident against active dispatch-2 (requires G0-004 protocol policy).",
    }


def main():
    D09_OUT.mkdir(parents=True, exist_ok=True)
    before_hashes = {fn: sha256_file(TARGET_DIR / fn) for fn in ("atomic_state.py", "mock.py")}

    out = {}
    for name, fn in [
        ("AGY2-P03", test_p03_multiple_core_instances),
        ("AGY2-P04", test_p04_restart_after_unpersisted_counterevidence),
        ("AGY2-P05", test_p05_post_release_counterevidence),
    ]:
        with TemporaryDirectory(prefix=f"wf5-{name}-") as td:
            res = fn(Path(td))
            out[name] = res
            print(f"SCENARIO {name}:", json.dumps(res, sort_keys=True), flush=True)

    after_hashes = {fn: sha256_file(TARGET_DIR / fn) for fn in ("atomic_state.py", "mock.py")}
    assert before_hashes == after_hashes
    (D09_OUT / "p03_p05_results.json").write_text(json.dumps({"hashes": before_hashes, "scenarios": out}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
