#!/usr/bin/env python3
"""Deterministic same-Core concurrency tests AGY2-P01 and AGY2-P02 against unmodified FIX02."""

from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Event as Signal, Thread
import time
from unittest.mock import patch

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-core-g0-003-a-agy-002"
OUT = ART_DIR / "wf5-core-g0-003-a-agy-002"
TARGET_DIR = WORK / "fix02-target"
D08_OUT = OUT / "D08-same-core-concurrency"

sys.path.insert(0, str(TARGET_DIR))
from atomic_state import AtomicState, Denied, Event, Intent, StoreUnavailable, Task  # noqa: E402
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
    assert complete_obs.stop == "STOP_CONFIRMED" and complete_obs.closed_and_drained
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


def install_abort_trigger(db_path: Path, kind: str, msg: str):
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        f"CREATE TRIGGER abort_{kind.lower()} BEFORE INSERT ON journal "
        f"WHEN NEW.kind='{kind}' BEGIN SELECT RAISE(ABORT, '{msg}'); END"
    )
    conn.commit()
    conn.close()


def run_p01_variant(tmp_dir: Path, mode: str):
    """AGY2-P01: Failed evidence write vs concurrent release before _unconfirmed_evidence registration."""
    db_path, store, fake, core, i1, c1, sender, grant, run1, complete_obs = make_stopped_env(tmp_dir)
    if mode == "active_after_stop":
        install_abort_trigger(db_path, "ACTIVE_AFTER_STOP_CONFLICT", "p01-abort-active")
    else:
        install_abort_trigger(db_path, "CROSS_SOURCE_TERMINAL_CONFLICT", "p01-abort-terminal")

    trace = []
    ev_write_failed = Signal()
    rel_finished = Signal()
    t1_out = {}
    t2_out = {}

    if mode == "active_after_stop":
        orig_write = store._observe
        active_obs = replace(complete_obs, execution="RUNNING", stop=None, closed_and_drained=False)

        def wrapped_write(g, o):
            trace.append("t1_enter_state_observe")
            try:
                return orig_write(g, o)
            except Exception as exc:
                trace.append(f"t1_sqlite_rollback_raised:{type(exc).__name__}")
                ev_write_failed.set()
                assert rel_finished.wait(10), "timed out waiting for t2 release"
                raise

        def t1():
            with patch.object(fake, "observe", return_value=active_obs), \
                 patch.object(store, "_observe", side_effect=wrapped_write):
                try:
                    core.reconcile_external(grant)
                    t1_out["result"] = "unexpected_ok"
                except Exception as exc:
                    t1_out["error_type"] = type(exc).__name__
                    t1_out["error"] = str(exc)
                    trace.append(f"t1_returned:{type(exc).__name__}")
    else:
        orig_write = store._event
        bad_ev = Event(grant, run1, "ev-fail-p01", 6, "FAILED")

        def wrapped_write(ev):
            trace.append("t1_enter_state_event")
            try:
                return orig_write(ev)
            except Exception as exc:
                trace.append(f"t1_sqlite_rollback_raised:{type(exc).__name__}")
                ev_write_failed.set()
                assert rel_finished.wait(10), "timed out waiting for t2 release"
                raise

        def t1():
            with patch.object(store, "_event", side_effect=wrapped_write):
                try:
                    core.record_event(bad_ev)
                    t1_out["result"] = "unexpected_ok"
                except Exception as exc:
                    t1_out["error_type"] = type(exc).__name__
                    t1_out["error"] = str(exc)
                    trace.append(f"t1_returned:{type(exc).__name__}")

    def t2():
        try:
            assert ev_write_failed.wait(10), "timed out waiting for t1 SQLite failure"
            with core._evidence_lock:
                unconf_before = len(core._unconfirmed_evidence)
            trace.append(f"t2_release_enter:unconfirmed={unconf_before}")
            try:
                core.release(grant, f"dec-p01-{mode}")
                t2_out["release_ok"] = True
                trace.append("t2_release_committed_RELEASED")
            except Exception as exc:
                t2_out["release_ok"] = False
                t2_out["error_type"] = type(exc).__name__
                t2_out["error"] = str(exc)
                trace.append(f"t2_release_failed:{type(exc).__name__}")
        finally:
            rel_finished.set()

    th1 = Thread(target=t1)
    th2 = Thread(target=t2)
    th1.start(); th2.start()
    th1.join(timeout=10); th2.join(timeout=10)
    assert not th1.is_alive() and not th2.is_alive()

    with core._evidence_lock:
        unconf_after = len(core._unconfirmed_evidence)

    # Attempt successor claim and start if released
    succ = {}
    try:
        g2 = core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, c1)
        succ["claim_ok"] = True
        run2 = core.start(core.consume(g2, sender, c1), c1)
        succ["start_ok"] = True
        succ["instance"] = run2
    except Exception as exc:
        succ["claim_ok"] = succ.get("claim_ok", False)
        succ["start_ok"] = False
        succ["error_type"] = type(exc).__name__
        succ["error"] = str(exc)

    ro = read_ro(db_path)
    calls, launches = fake.counts()
    return {
        "mode": mode,
        "trace": trace,
        "t1_counterevidence_thread": t1_out,
        "t2_release_thread": t2_out,
        "unconfirmed_evidence_after_both": unconf_after,
        "successor_attempt": succ,
        "fake_counts": {"calls": calls, "launches": launches},
        "db_state": ro,
    }


def run_p02_order_a(tmp_dir: Path, mode: str):
    """AGY2-P02 Order A: SAME Core checks _unconfirmed_evidence (empty), exits lock BEFORE _release;
    counterevidence arrives, SQLite write fails & adds to _unconfirmed_evidence & returns error to T1;
    ONLY THEN T2 enters unmodified state._release and commits RELEASED!"""
    db_path, store, fake, core, i1, c1, sender, grant, run1, complete_obs = make_stopped_env(tmp_dir)
    if mode == "active_after_stop":
        install_abort_trigger(db_path, "ACTIVE_AFTER_STOP_CONFLICT", "p02-abort-active")
    else:
        install_abort_trigger(db_path, "CROSS_SOURCE_TERMINAL_CONFLICT", "p02-abort-terminal")

    trace = []
    rel_passed_check = Signal()
    ev_failed_and_registered = Signal()
    t1_out = {}
    t2_out = {}
    observed_mid = {}

    orig_state_release = store._release

    def intercept_before_state_release(g, dec_ref, *, fault=None):
        trace.append("t2_passed_Core_release_evidence_lock_check_about_to_call_state_release")
        rel_passed_check.set()
        assert ev_failed_and_registered.wait(10), "timed out waiting for t1 failure & registration"
        with core._evidence_lock:
            observed_mid["unconfirmed_before_state_release"] = len(core._unconfirmed_evidence)
            observed_mid["unconfirmed_keys"] = [repr(k[0].intent.dispatch_id) for k in core._unconfirmed_evidence]
        trace.append(f"t2_entering_unmodified_state_release:unconfirmed={observed_mid['unconfirmed_before_state_release']}")
        return orig_state_release(g, dec_ref, fault=fault)

    def t2():
        with patch.object(store, "_release", side_effect=intercept_before_state_release):
            try:
                core.release(grant, f"dec-p02-a-{mode}")
                t2_out["release_ok"] = True
                trace.append("t2_release_succeeded_RELEASED")
            except Exception as exc:
                t2_out["release_ok"] = False
                t2_out["error_type"] = type(exc).__name__
                t2_out["error"] = str(exc)
                trace.append(f"t2_release_failed:{type(exc).__name__}")

    def t1():
        try:
            assert rel_passed_check.wait(10), "timed out waiting for t2 past check"
            trace.append("t1_submitting_counterevidence_after_t2_checked")
            if mode == "active_after_stop":
                active_obs = replace(complete_obs, execution="RUNNING", stop=None, closed_and_drained=False)
                with patch.object(fake, "observe", return_value=active_obs):
                    core.reconcile_external(grant)
            else:
                core.record_event(Event(grant, run1, "ev-fail-p02", 6, "FAILED"))
            t1_out["result"] = "unexpected_ok"
        except Exception as exc:
            t1_out["error_type"] = type(exc).__name__
            t1_out["error"] = str(exc)
            with core._evidence_lock:
                t1_out["unconfirmed_count_on_t1_return"] = len(core._unconfirmed_evidence)
            trace.append(f"t1_returned_{type(exc).__name__}_registered={t1_out['unconfirmed_count_on_t1_return']}")
        finally:
            ev_failed_and_registered.set()

    th2 = Thread(target=t2)
    th1 = Thread(target=t1)
    th2.start(); th1.start()
    th2.join(timeout=10); th1.join(timeout=10)
    assert not th1.is_alive() and not th2.is_alive()

    succ = {}
    try:
        g2 = core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, c1)
        succ["claim_ok"] = True
        run2 = core.start(core.consume(g2, sender, c1), c1)
        succ["start_ok"] = True
        succ["instance"] = run2
    except Exception as exc:
        succ["claim_ok"] = succ.get("claim_ok", False)
        succ["start_ok"] = False
        succ["error_type"] = type(exc).__name__
        succ["error"] = str(exc)

    ro = read_ro(db_path)
    calls, launches = fake.counts()
    return {
        "order": "A (counterevidence received, failed & registered BEFORE state._release starts)",
        "mode": mode,
        "trace": trace,
        "t1_counterevidence_thread": t1_out,
        "observed_before_state_release": observed_mid,
        "t2_release_thread": t2_out,
        "successor_attempt": succ,
        "fake_counts": {"calls": calls, "launches": launches},
        "db_state": ro,
    }


def run_p02_order_b(tmp_dir: Path):
    """AGY2-P02 Order B (Control): Legal release completes & commits FIRST, counterevidence arrives AFTER."""
    db_path, store, fake, core, i1, c1, sender, grant, run1, complete_obs = make_stopped_env(tmp_dir)
    core.release(grant, "dec-p02-b")
    active_obs = replace(complete_obs, execution="RUNNING", stop=None, closed_and_drained=False)
    obs_err = None
    try:
        with patch.object(fake, "observe", return_value=active_obs):
            core.reconcile_external(grant)
    except Exception as exc:
        obs_err = {"error_type": type(exc).__name__, "error": str(exc)}
    ev_res = core.record_event(Event(grant, run1, "ev-after-rel", 6, "FAILED"))
    ro = read_ro(db_path)
    return {
        "order": "B (control: legal release commits FIRST, counterevidence arrives AFTER)",
        "post_release_reconcile": obs_err,
        "post_release_event": ev_res,
        "db_state": ro,
    }


def main():
    D08_OUT.mkdir(parents=True, exist_ok=True)
    before_hashes = {fn: sha256_file(TARGET_DIR / fn) for fn in ("atomic_state.py", "mock.py")}

    scenarios = []
    for name, fn in [
        ("AGY2-P01-active", lambda d: run_p01_variant(d, "active_after_stop")),
        ("AGY2-P01-terminal", lambda d: run_p01_variant(d, "cross_source_terminal")),
        ("AGY2-P02-OrderA-active", lambda d: run_p02_order_a(d, "active_after_stop")),
        ("AGY2-P02-OrderA-terminal", lambda d: run_p02_order_a(d, "cross_source_terminal")),
        ("AGY2-P02-OrderB-control", run_p02_order_b),
    ]:
        with TemporaryDirectory(prefix=f"wf5-{name}-") as td:
            res = fn(Path(td))
            res["scenario"] = name
            scenarios.append(res)
            print(f"SCENARIO {name}:", json.dumps({k: v for k, v in res.items() if k != "db_state"}, sort_keys=True), flush=True)

    after_hashes = {fn: sha256_file(TARGET_DIR / fn) for fn in ("atomic_state.py", "mock.py")}
    assert before_hashes == after_hashes
    (D08_OUT / "p01_p02_results.json").write_text(json.dumps({"hashes": before_hashes, "scenarios": scenarios}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
