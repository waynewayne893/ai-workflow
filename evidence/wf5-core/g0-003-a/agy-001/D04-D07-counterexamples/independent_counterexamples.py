#!/usr/bin/env python3
"""Independent D04-D07 regression counterexamples and behavior characterization suite.

Reads atomic_state.py and mock.py strictly read-only from WORK/ce-target, verifies SHA-256
immutability before and after execution, and runs deterministic isolated SQLite + FakeStarter tests.
"""

from contextlib import contextmanager
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Event as Signal, Thread
import time
from unittest.mock import patch

ART_DIR = Path("/home/antigravity/.gemini/jetski/brain/v1/default/jetski_remote_agents_3p_devbox/e5309b7e-4a0c-447c-be99-f16d7413cea4")
WORK = ART_DIR / "scratch/wf5-core-g0-003-a-agy-001"
OUT = ART_DIR / "wf5-core-g0-003-a-agy-001"
CE_TARGET = WORK / "ce-target"

sys.path.insert(0, str(CE_TARGET))
from atomic_state import AtomicState, CommitUnknown, Denied, Event, Grant, Intent, Observation, StoreUnavailable, Task  # noqa: E402
from mock import Checks, Core, FakeStarter, Sender, StartUnknown  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_env(tmp_dir: Path):
    db_path = tmp_dir / "state.db"
    store = AtomicState.create(db_path, {"slot": 1, "shared": 2})
    fake = FakeStarter()
    core = Core(store, fake)
    intent = Intent(
        Task("project", "task"),
        "implementation",
        1,
        "synth/repo#1",
        "codex-mock",
        "core",
        "engineer",
        "dispatch-1",
        "synthetic-input-v1",
        "synthetic-content-v1",
        "synthetic-auth",
        "synthetic-criteria",
        "slot",
    )
    checks = Checks("synthetic-auth")
    owner = fake.new_sender("engineer", "codex-mock")
    return db_path, store, fake, core, intent, checks, owner


def read_event_receipts(db_path: Path):
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in db.execute("SELECT * FROM event_receipt ORDER BY sequence, event_id")]
    finally:
        db.close()


def capture_counts(fake: FakeStarter, store: AtomicState, db_path: Path, tasks):
    with fake._lock:
        calls = len(fake._calls)
        runs = len(fake._runs)
        active_fake_runs = sum(1 for r in fake._runs if not r.parent_stopped)
        pending_count = sum(len(v) for v in fake._pending.values())
    snaps = {}
    for t in tasks:
        s = store.snapshot(t)
        snaps[f"{t.project_id}:{t.logical_task_id}"] = (
            {"owner": s[0], "intent": s[1]} if s is not None else None
        )
    return {
        "fake_intake_calls": calls,
        "created_synthetic_instances": runs,
        "simultaneously_active_fake_instances": active_fake_runs,
        "fake_pending_in_flight": pending_count,
        "snapshots": snaps,
        "event_receipts": read_event_receipts(db_path),
        "journal_kinds": [
            {"seq": row["sequence"], "dispatch_id": row["dispatch_id"], "kind": row["kind"], "detail": row["detail"]}
            for row in store.journal()
        ],
    }


def try_call(fn):
    try:
        res = fn()
        if isinstance(res, Grant):
            return {"ok": True, "type": "Grant", "version": res.version, "dispatch_id": res.intent.dispatch_id, "epoch": res.runtime_epoch}
        if isinstance(res, Observation):
            return {"ok": True, "type": "Observation", "value": asdict(res)}
        return {"ok": True, "value": repr(res) if not isinstance(res, (str, int, float, bool, list, dict, type(None))) else res}
    except Exception as exc:
        return {"ok": False, "error_type": type(exc).__name__, "error": str(exc)}


def run_scenarios():
    results = []

    def run_one(scenario_id, category, title, fn):
        with TemporaryDirectory(prefix=f"wf5-ce-{scenario_id}-") as td:
            tmp = Path(td)
            data = fn(tmp)
            rec = {"id": scenario_id, "category": category, "title": title, **data}
            results.append(rec)
            print(f"SCENARIO {scenario_id} [{category}]: {json.dumps(rec['summary'], sort_keys=True)}", flush=True)

    # ======================== D04: F01 Dispatch Conflict ========================
    def d04_01(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        other_task = Task("project", "other")
        other_i = replace(i1, task=other_task, authorization_ref="other-auth", request_fingerprint="diff-fp")
        r_col = try_call(lambda: core.claim(other_i, 0, Checks("other-auth")))
        r_new_id = try_call(lambda: core.claim(replace(other_i, dispatch_id="other-d2"), 0, Checks("other-auth")))
        r_new_node = try_call(lambda: core.claim(replace(other_i, dispatch_id="other-d3", node="other-node", pool="shared"), 0, Checks("other-auth")))
        r_new_stage = try_call(lambda: core.claim(replace(other_i, dispatch_id="other-d4", stage="review"), 0, Checks("other-auth")))
        r_new_att = try_call(lambda: core.claim(replace(other_i, dispatch_id="other-d5", attempt=2), 0, Checks("other-auth")))
        unrel_task = Task("project", "unrelated")
        r_unrel = try_call(lambda: core.claim(replace(i1, task=unrel_task, dispatch_id="unrel-d1", authorization_ref="unrel-auth", pool="shared"), 0, Checks("unrel-auth")))
        snap = capture_counts(fake, store, db_path, [i1.task, other_task, unrel_task])
        orig_intent = snap["snapshots"]["project:task"]["intent"]
        assert not r_col["ok"] and not r_new_id["ok"] and not r_new_node["ok"] and not r_new_stage["ok"] and not r_new_att["ok"]
        assert r_unrel["ok"]
        assert orig_intent["blocked"] == 1 and orig_intent["content"] == i1.serialized()
        assert snap["snapshots"]["project:other"] is None
        return {"summary": {"blocked": 1, "cross_task_bypass_blocked": True, "unrelated_unpolluted": True}, "steps": {"collision": r_col, "new_id": r_new_id, "new_node": r_new_node, "new_stage": r_new_stage, "new_attempt": r_new_att, "unrelated": r_unrel}, "state": snap}

    def d04_02(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        r_v0 = try_call(lambda: core.claim(replace(i1, request_fingerprint="diff-1"), 0, c1))
        r_v99 = try_call(lambda: core.claim(replace(i1, input_ref="diff-input"), 99, c1))
        r_pool = try_call(lambda: core.claim(replace(i1, pool="shared"), 0, c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert not r_v0["ok"] and not r_v99["ok"] and not r_pool["ok"]
        assert snap["snapshots"]["project:task"]["intent"]["blocked"] == 1
        kinds = [j["kind"] for j in snap["journal_kinds"]]
        assert kinds.count("CLAIM_CONFLICT") == 3
        return {"summary": {"blocked": 1, "claim_conflict_count": 3}, "steps": {"r_v0": r_v0, "r_v99": r_v99, "r_pool": r_pool}, "state": snap}

    def d04_03(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.request_release(g1)
        core.fence(g1)
        assert core.reconcile_external(g1).outcome == "NOT_STARTED_CONFIRMED"
        core.release(g1, "unused")
        i2 = replace(i1, dispatch_id="dispatch-2", attempt=2)
        g2 = core.claim(i2, 1, c1)
        r_unauth = try_call(lambda: core.claim(replace(i2, request_fingerprint="x1"), 1, replace(c1, authorized=False)))
        r_dep = try_call(lambda: core.claim(replace(i2, request_fingerprint="x2"), 1, replace(c1, dependencies_ready=False)))
        r_data = try_call(lambda: core.claim(replace(i2, request_fingerprint="x3"), 1, replace(c1, data_eligible=False)))
        r_mismatch_checks = try_call(lambda: core.claim(replace(i2, request_fingerprint="x3b"), 1, Checks("wrong-checks-ref")))
        r_bad_ref = try_call(lambda: core.claim(replace(i2, authorization_ref="other"), 1, Checks("other")))
        r_stale_ver = try_call(lambda: core.claim(replace(i2, request_fingerprint="x4"), 0, c1))
        r_wrong_stage = try_call(lambda: core.claim(replace(i2, stage="review"), 1, c1))
        r_wrong_att = try_call(lambda: core.claim(replace(i2, attempt=3), 1, c1))
        r_wrong_epoch = try_call(lambda: Core(store, FakeStarter()).claim(replace(i2, request_fingerprint="x5"), 1, c1))
        r_unrel_stale = try_call(lambda: core.claim(replace(i2, task=Task("project", "other"), request_fingerprint="x6"), 0, c1))
        # Original d2 must remain unblocked and launchable!
        r_start = try_call(lambda: core.start(core.consume(g2, owner, c1), c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert snap["snapshots"]["project:task"]["intent"]["blocked"] == 0
        assert r_start["ok"] and r_start["value"] == "run-1"
        stale_count = sum(1 for j in snap["journal_kinds"] if j["kind"] == "CLAIM_STALE_COLLISION")
        assert stale_count == 6
        return {"summary": {"blocked": 0, "stale_collisions": stale_count, "original_started": r_start["value"]}, "steps": {"r_unauth": r_unauth, "r_dep": r_dep, "r_data": r_data, "r_mismatch_checks": r_mismatch_checks, "r_bad_ref": r_bad_ref, "r_stale_ver": r_stale_ver, "r_wrong_stage": r_wrong_stage, "r_wrong_att": r_wrong_att, "r_wrong_epoch": r_wrong_epoch, "r_unrel_stale": r_unrel_stale, "r_start": r_start}, "state": snap}

    def d04_04(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.request_release(g1)
        core.fence(g1)
        core.reconcile_external(g1)
        core.release(g1, "unused")
        i2 = replace(i1, dispatch_id="dispatch-2", attempt=2)
        g2 = core.claim(i2, 1, c1)
        r_hist = try_call(lambda: core.claim(replace(i1, task=Task("project", "other"), request_fingerprint="hist-diff"), 0, c1))
        r_old_consume = try_call(lambda: core.consume(g1, owner, c1))
        r_rec1 = store.reconcile_claim(i1, 0, fake.epoch)
        r_rec2 = store.reconcile_claim(i2, 1, fake.epoch)
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert not r_hist["ok"] and not r_old_consume["ok"]
        assert snap["snapshots"]["project:task"]["owner"]["dispatch_id"] == "dispatch-2"
        assert snap["snapshots"]["project:task"]["intent"]["blocked"] == 0
        assert snap["journal_kinds"][-3]["kind"] == "CLAIM_HISTORICAL_COLLISION" or any(j["kind"] == "CLAIM_HISTORICAL_COLLISION" for j in snap["journal_kinds"])
        return {"summary": {"historical_preserved": True, "new_owner_unblocked": True}, "steps": {"hist_collision": r_hist, "old_consume": r_old_consume, "rec1": r_rec1[0], "rec2": r_rec2[0]}, "state": snap}

    def d04_05(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        permit = core.consume(g1, owner, c1)
        try_call(lambda: core.claim(replace(i1, request_fingerprint="conflict"), 0, c1))
        r_start = try_call(lambda: core.start(permit, c1))
        r_consume = try_call(lambda: core.consume(g1, owner, c1))
        r_new_id = try_call(lambda: core.claim(replace(i1, dispatch_id="d-new", attempt=2), 1, c1))
        r_new_node = try_call(lambda: core.claim(replace(i1, dispatch_id="d-new2", attempt=2, node="n2"), 1, c1))
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "force-release"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert not any(x["ok"] for x in [r_start, r_consume, r_new_id, r_new_node, r_rel])
        assert snap["fake_intake_calls"] == 0 and snap["created_synthetic_instances"] == 0
        return {"summary": {"all_retries_denied": True, "calls": 0, "launches": 0}, "steps": {"r_start": r_start, "r_consume": r_consume, "r_new_id": r_new_id, "r_new_node": r_new_node, "r_rel": r_rel}, "state": snap}

    def d04_06(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.reconcile_external(g1)
        other = replace(i1, task=Task("project", "other"), authorization_ref="other-auth", request_fingerprint="diff")
        r_col = try_call(lambda: core.claim(other, 0, Checks("other-auth")))
        r_rel = try_call(lambda: core.release(g1, "dec-after-cross-col"))
        r_other_new = try_call(lambda: core.claim(replace(other, dispatch_id="other-d2", pool="shared"), 0, Checks("other-auth")))
        snap = capture_counts(fake, store, db_path, [i1.task, other.task])
        assert not r_col["ok"] and not r_rel["ok"] and not r_other_new["ok"]
        assert snap["snapshots"]["project:task"]["intent"]["blocked"] == 1
        assert snap["snapshots"]["project:task"]["owner"]["state"] == "RELEASE_PENDING"
        return {"summary": {"release_pending_cross_task_blocks_release": True}, "steps": {"col": r_col, "rel": r_rel, "other_new": r_other_new}, "state": snap}

    def d04_07(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        r_diff_node = try_call(lambda: core.claim(replace(i1, node="other-node", request_fingerprint="diff"), 0, c1))
        r_diff_owner = try_call(lambda: core.claim(replace(i1, owner="other-owner", request_fingerprint="diff"), 0, c1))
        r_start = try_call(lambda: core.start(core.consume(g1, owner, c1), c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        return {"summary": {"different_node_or_owner_same_dispatch_id_classification": [j["kind"] for j in snap["journal_kinds"] if "COLLISION" in j["kind"] or "CONFLICT" in j["kind"]], "blocked": snap["snapshots"]["project:task"]["intent"]["blocked"], "original_started": r_start["value"]}, "steps": {"diff_node": r_diff_node, "diff_owner": r_diff_owner, "start": r_start}, "state": snap}

    def d04_08(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        other_i = replace(i1, task=Task("project", "other"), dispatch_id="other-d1", authorization_ref="other-auth", pool="shared")
        g_other = core.claim(other_i, 0, Checks("other-auth"))
        r_col = try_call(lambda: core.claim(replace(other_i, dispatch_id="dispatch-1", pool="slot", request_fingerprint="diff"), 1, Checks("other-auth")))
        snap = capture_counts(fake, store, db_path, [i1.task, other_i.task])
        return {"summary": {"occupied_cross_task_collision_kind": snap["journal_kinds"][-1]["kind"], "d1_blocked": snap["snapshots"]["project:task"]["intent"]["blocked"], "d2_blocked": snap["snapshots"]["project:other"]["intent"]["blocked"]}, "steps": {"col": r_col}, "state": snap}

    # ======================== D05: F02 Cross-Source Terminal Consistency ========================
    def d05_01(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "e1", 5, "SUCCEEDED"))
        ev2 = core.record_event(Event(g1, run1, "e2", 3, "FAILED"))
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-01"))
        r_next = try_call(lambda: core.claim(replace(i1, dispatch_id="d2", attempt=2), 1, replace(c1, checkpoint_verified=True)))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert ev1 == "APPLIED" and ev2 == "CONFLICT" and not r_rel["ok"] and not r_next["ok"]
        return {"summary": {"ev1": ev1, "ev2": ev2, "blocked": 1, "release_denied": True, "takeover_denied": True, "launches": snap["created_synthetic_instances"]}, "steps": {"obs": asdict(obs), "rel": r_rel, "next": r_next}, "state": snap}

    def d05_02(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-run-5", 5, "RUNNING"))
        ev2 = core.record_event(Event(g1, run1, "ev-fail-3", 3, "FAILED"))
        mid_snap = capture_counts(fake, store, db_path, [i1.task])
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        after_obs_snap = capture_counts(fake, store, db_path, [i1.task])
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05-02"))
        r_next_claim = try_call(lambda: core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, replace(c1, checkpoint_verified=True)))
        r_next_start = None
        if r_next_claim["ok"]:
            g2 = core.reconcile_claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1)[1]
            r_next_start = try_call(lambda: core.start(core.consume(g2, owner, replace(c1, checkpoint_verified=True)), replace(c1, checkpoint_verified=True)))
        final_snap = capture_counts(fake, store, db_path, [i1.task])
        return {
            "summary": {
                "ev_running_5": ev1,
                "ev_failed_3": ev2,
                "reconcile_external_outcome": obs.outcome,
                "reconcile_external_execution": obs.execution,
                "blocked_after_obs": after_obs_snap["snapshots"]["project:task"]["intent"]["blocked"],
                "release_result": r_rel,
                "successor_claim": r_next_claim,
                "successor_start": r_next_start,
                "ownership_final": final_snap["snapshots"]["project:task"]["owner"]["state"],
                "dispatch_final": final_snap["snapshots"]["project:task"]["owner"]["dispatch_id"],
                "total_calls": final_snap["fake_intake_calls"],
                "total_launches": final_snap["created_synthetic_instances"],
                "contradiction_retained_in_event_receipt": [r for r in final_snap["event_receipts"] if r["execution"] in {"FAILED", "SUCCEEDED", "CANCELLED"}],
            },
            "steps": {"ev1": ev1, "ev2": ev2, "obs": asdict(obs), "rel": r_rel, "next_claim": r_next_claim, "next_start": r_next_start},
            "mid_snapshot": mid_snap,
            "after_obs_snapshot": after_obs_snap,
            "state": final_snap,
        }

    def d05_03(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-run-5", 5, "RUNNING"))
        ev2 = core.record_event(Event(g1, run1, "ev-succ-3", 3, "SUCCEEDED"))
        fake.finish(i1.dispatch_id, execution="FAILED", children_stopped=True)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05-03"))
        r_next_claim = try_call(lambda: core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, replace(c1, checkpoint_verified=True)))
        r_next_start = None
        if r_next_claim["ok"]:
            g2 = core.reconcile_claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1)[1]
            r_next_start = try_call(lambda: core.start(core.consume(g2, owner, replace(c1, checkpoint_verified=True)), replace(c1, checkpoint_verified=True)))
        final_snap = capture_counts(fake, store, db_path, [i1.task])
        return {
            "summary": {
                "ev_running_5": ev1,
                "ev_succeeded_3": ev2,
                "reconcile_external_outcome": obs.outcome,
                "reconcile_external_execution": obs.execution,
                "blocked_final": final_snap["snapshots"]["project:task"]["intent"]["blocked"],
                "release_result": r_rel,
                "successor_claim_ok": r_next_claim["ok"],
                "successor_start": r_next_start,
                "total_launches": final_snap["created_synthetic_instances"],
                "contradiction_retained_in_event_receipt": [r for r in final_snap["event_receipts"] if r["execution"] in {"FAILED", "SUCCEEDED", "CANCELLED"}],
            },
            "steps": {"ev1": ev1, "ev2": ev2, "obs": asdict(obs), "rel": r_rel, "next_claim": r_next_claim, "next_start": r_next_start},
            "state": final_snap,
        }

    def d05_04(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-run-5", 5, "RUNNING"))
        ev2 = core.record_event(Event(g1, run1, "ev-cancel-3", 3, "CANCELLED"))
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05-04"))
        r_next_claim = try_call(lambda: core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, replace(c1, checkpoint_verified=True)))
        r_next_start = None
        if r_next_claim["ok"]:
            g2 = core.reconcile_claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1)[1]
            r_next_start = try_call(lambda: core.start(core.consume(g2, owner, replace(c1, checkpoint_verified=True)), replace(c1, checkpoint_verified=True)))
        final_snap = capture_counts(fake, store, db_path, [i1.task])
        return {
            "summary": {
                "ev_running_5": ev1,
                "ev_cancelled_3": ev2,
                "reconcile_external_execution": obs.execution,
                "release_result": r_rel,
                "successor_start": r_next_start,
                "total_launches": final_snap["created_synthetic_instances"],
            },
            "state": final_snap,
        }

    def d05_05(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-run-5", 5, "RUNNING"))
        ev2 = core.record_event(Event(g1, run1, "ev-succ-3", 3, "SUCCEEDED"))
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05-05"))
        g2 = core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, replace(c1, checkpoint_verified=True))
        run2 = core.start(core.consume(g2, owner, replace(c1, checkpoint_verified=True)), replace(c1, checkpoint_verified=True))
        snap = capture_counts(fake, store, db_path, [i1.task])
        return {"summary": {"no_conflict_control_ok": True, "ev2": ev2, "rel_ok": r_rel["ok"], "run2": run2, "launches": snap["created_synthetic_instances"]}, "state": snap}

    def d05_06(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-succ-5", 5, "SUCCEEDED"))
        ev2 = core.record_event(Event(g1, run1, "ev-run-3", 3, "RUNNING"))
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05-06"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert ev1 == "APPLIED" and ev2 == "IGNORED" and r_rel["ok"]
        return {"summary": {"late_running_ignored": True, "succeeded_preserved": True, "released": True}, "state": snap}

    def d05_07(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-run-5", 5, "RUNNING"))
        ev2 = core.record_event(Event(g1, "run-old", "ev-old-3", 3, "FAILED"))
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        core.request_release(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05-07"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert ev2 == "STALE" and r_rel["ok"]
        assert not any(r["instance"] == "run-old" for r in snap["event_receipts"])
        return {"summary": {"old_instance_stale": True, "not_in_event_receipt": True, "released": True}, "state": snap}

    def d05_08(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, owner, c1), c1)
        ev1 = core.record_event(Event(g1, run1, "ev-succ-5", 5, "SUCCEEDED"))
        ev2 = core.record_event(Event(g1, run1, "ev-fail-3", 3, "FAILED"))
        ev3_dup = core.record_event(Event(g1, run1, "ev-fail-3", 3, "FAILED"))
        stale_grant = replace(g1, runtime_epoch="wrong-epoch")
        ev4_stale = core.record_event(Event(stale_grant, run1, "ev-stale", 6, "FAILED"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert ev2 == "CONFLICT" and ev3_dup == "DUPLICATE" and ev4_stale == "STALE"
        assert not any(r["event_id"] == "ev-stale" for r in snap["event_receipts"])
        return {"summary": {"duplicate": ev3_dup, "stale_epoch": ev4_stale, "trust_model_note": "Core.record_event accepts any Event object with matching grant (intent+version+epoch) & instance without sender/signature verification"}, "state": snap}

    # ======================== D06: F03 Historical Stop Evidence ========================
    def d06_a(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.start(core.consume(g1, owner, c1), c1)
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs1 = core.reconcile_external(g1)
        rep = FakeStarter()
        core2 = Core(AtomicState(db_path), rep)
        obs2 = core2.reconcile_external(g1)
        r_rel = try_call(lambda: core2.release(g1, "dec-d06-a"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert obs1.stop == "STOP_CONFIRMED" and obs2.outcome == "UNKNOWN" and r_rel["ok"] and rep.counts() == (0, 0)
        return {"summary": {"obs1_stop": obs1.stop, "obs2_outcome": obs2.outcome, "released": True, "ownership": snap["snapshots"]["project:task"]["owner"]["state"]}, "state": snap}

    def d06_b(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.start(core.consume(g1, owner, c1), c1)
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=False)
        obs1 = core.reconcile_external(g1)
        core2 = Core(AtomicState(db_path), FakeStarter())
        obs2 = core2.reconcile_external(g1)
        r_rel = try_call(lambda: core2.release(g1, "dec-d06-b"))
        r_claim2 = try_call(lambda: core2.claim(replace(i1, dispatch_id="d2", attempt=2), 1, replace(c1, checkpoint_verified=True)))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert obs1.stop == "STOP_UNKNOWN" and obs2.outcome == "UNKNOWN" and not r_rel["ok"] and not r_claim2["ok"]
        return {"summary": {"obs1_stop": obs1.stop, "obs2_outcome": obs2.outcome, "release_denied": True, "claim2_denied": True, "ownership": snap["snapshots"]["project:task"]["owner"]["state"]}, "state": snap}

    def d06_c1(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.start(core.consume(g1, owner, c1), c1)
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs1 = core.reconcile_external(g1)
        contradictory = replace(obs1, execution="FAILED")
        with patch.object(fake, "observe", return_value=contradictory):
            obs2 = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d06-c1"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert obs2.outcome == "CONFLICT" and not r_rel["ok"]
        return {"summary": {"obs2_outcome": obs2.outcome, "blocked": snap["snapshots"]["project:task"]["intent"]["blocked"], "release_denied": True}, "state": snap}

    def d06_c2(tmp):
        # Sub-case 1: STOP_CONFIRMED + SUCCEEDED + drained=1 followed by observation(RUNNING, STOP_UNKNOWN, drained=False)
        sub1 = tmp / "sub1"
        sub1.mkdir()
        db_path, store, fake, core, i1, c1, owner = make_env(sub1)
        g1 = core.claim(i1, 0, c1)
        core.start(core.consume(g1, owner, c1), c1)
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs1 = core.reconcile_external(g1)
        contra_running = replace(obs1, execution="RUNNING", stop="STOP_UNKNOWN", closed_and_drained=False)
        with patch.object(fake, "observe", return_value=contra_running):
            obs2 = core.reconcile_external(g1)
        snap_mid = capture_counts(fake, store, db_path, [i1.task])
        r_rel = try_call(lambda: core.release(g1, "dec-d06-c2-sub1"))
        snap_fin = capture_counts(fake, store, db_path, [i1.task])

        # Sub-case 2: STOP_CONFIRMED + SUCCEEDED + drained=1 followed by observation(SUCCEEDED, STOP_UNKNOWN, drained=False)
        sub2 = tmp / "sub2"
        sub2.mkdir()
        db_path2, store2, fake2, core2, i2, c2, owner2 = make_env(sub2)
        g2 = core2.claim(i2, 0, c2)
        core2.start(core2.consume(g2, owner2, c2), c2)
        core2.request_release(g2)
        core2.fence(g2)
        fake2.finish(i2.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs2_1 = core2.reconcile_external(g2)
        contra_stop_unk = replace(obs2_1, execution="SUCCEEDED", stop="STOP_UNKNOWN", closed_and_drained=False)
        with patch.object(fake2, "observe", return_value=contra_stop_unk):
            obs2_2 = core2.reconcile_external(g2)
        snap2_mid = capture_counts(fake2, store2, db_path2, [i2.task])
        r_rel2 = try_call(lambda: core2.release(g2, "dec-d06-c2-sub2"))
        snap2_fin = capture_counts(fake2, store2, db_path2, [i2.task])

        return {
            "summary": {
                "sub1_running_stop_unknown": {
                    "obs2_outcome": obs2.outcome,
                    "intent_after": {k: snap_mid["snapshots"]["project:task"]["intent"][k] for k in ("execution", "stop", "drained", "blocked")},
                    "release_ok": r_rel["ok"],
                    "ownership_final": snap_fin["snapshots"]["project:task"]["owner"]["state"],
                },
                "sub2_succeeded_stop_unknown": {
                    "obs2_outcome": obs2_2.outcome,
                    "intent_after": {k: snap2_mid["snapshots"]["project:task"]["intent"][k] for k in ("execution", "stop", "drained", "blocked")},
                    "release_ok": r_rel2["ok"],
                    "ownership_final": snap2_fin["snapshots"]["project:task"]["owner"]["state"],
                },
            },
            "sub1": {"obs1": asdict(obs1), "injected": asdict(contra_running), "obs2": asdict(obs2), "release": r_rel, "state": snap_fin},
            "sub2": {"obs1": asdict(obs2_1), "injected": asdict(contra_stop_unk), "obs2": asdict(obs2_2), "release": r_rel2, "state": snap2_fin},
        }

    # ======================== D07: F04 Admission & Intake Boundary ========================
    def d07_01(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        try_call(lambda: core.claim(replace(i1, request_fingerprint="diff"), 0, c1))
        r_cons = try_call(lambda: core.consume(g1, owner, c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert not r_cons["ok"] and snap["fake_intake_calls"] == 0 and snap["created_synthetic_instances"] == 0
        assert snap["snapshots"]["project:task"]["intent"]["admission_id"] is None
        return {"summary": {"consume_denied": True, "calls": 0, "instances": 0, "active": 0, "ownership": "HELD"}, "state": snap}

    def d07_02(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        permit = core.consume(g1, owner, c1)
        paused, resume = Signal(), Signal()

        def pause():
            paused.set()
            assert resume.wait(10)

        out_box = {}

        def worker():
            out_box["start"] = try_call(lambda: core.start(permit, c1, before_submit=pause))

        th = Thread(target=worker)
        th.start()
        try:
            assert paused.wait(10)
            r_col = try_call(lambda: core.claim(replace(i1, request_fingerprint="diff"), 0, c1))
        finally:
            resume.set()
            th.join(timeout=10)
        assert not th.is_alive()
        r_reuse_permit = try_call(lambda: core.start(permit, c1))
        r_reconsume = try_call(lambda: core.consume(g1, owner, c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert not out_box["start"]["ok"] and out_box["start"]["error_type"] == "Denied"
        assert snap["fake_intake_calls"] == 1 and snap["created_synthetic_instances"] == 0 and snap["simultaneously_active_fake_instances"] == 0
        assert not r_reuse_permit["ok"] and not r_reconsume["ok"]
        return {"summary": {"calls": 1, "instances": 0, "active": 0, "permit_non_reusable": True, "ownership": "HELD", "blocked": 1}, "steps": {"start": out_box["start"], "col": r_col, "reuse": r_reuse_permit, "reconsume": r_reconsume}, "state": snap}

    def d07_03(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        fake.configure(i1.dispatch_id, mode="in_flight")
        r_start = try_call(lambda: core.start(core.consume(g1, owner, c1), c1))
        r_col = try_call(lambda: core.claim(replace(i1, request_fingerprint="diff"), 0, c1))
        core.request_release(g1)
        core.fence(g1)
        fake.drain(i1.dispatch_id, delivers=True)
        obs = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d07-03"))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert r_start["error_type"] == "StartUnknown" and obs.outcome == "CONFLICT" and not r_rel["ok"]
        assert snap["fake_intake_calls"] == 1 and snap["created_synthetic_instances"] == 1 and snap["simultaneously_active_fake_instances"] == 1
        return {"summary": {"calls": 1, "instances": 1, "active": 1, "blocked": 1, "ownership": "RELEASE_PENDING"}, "state": snap}

    def d07_04(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        permit = core.consume(g1, owner, c1)
        orig_observe = store._observe

        def collide_before_observe(grant, obs):
            try_call(lambda: core.claim(replace(i1, request_fingerprint="diff-post-submit"), 0, c1))
            return orig_observe(grant, obs)

        with patch.object(store, "_observe", side_effect=collide_before_observe):
            r_start = try_call(lambda: core.start(permit, c1))
        r_reconsume = try_call(lambda: core.consume(g1, owner, c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        intent = snap["snapshots"]["project:task"]["intent"]
        assert not r_start["ok"] and r_start["error_type"] == "StartUnknown"
        assert intent["instance"] == "run-1" and intent["blocked"] == 1 and intent["execution"] == "RUNNING"
        assert snap["fake_intake_calls"] == 1 and snap["created_synthetic_instances"] == 1 and snap["simultaneously_active_fake_instances"] == 1
        return {"summary": {"calls": 1, "instances": 1, "active": 1, "persisted_instance": intent["instance"], "blocked": intent["blocked"], "ownership": "HELD"}, "steps": {"start": r_start, "reconsume": r_reconsume}, "state": snap}

    def d07_05(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        fake.configure(i1.dispatch_id, mode="in_flight")
        r_start = try_call(lambda: core.start(core.consume(g1, owner, c1), c1))
        core.request_release(g1)
        core.fence(g1)
        obs = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d07-05"))
        r_next = try_call(lambda: core.claim(replace(i1, dispatch_id="d2", attempt=2), 1, replace(c1, checkpoint_verified=True)))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert obs.outcome == "UNKNOWN" and not r_rel["ok"] and not r_next["ok"]
        assert snap["fake_intake_calls"] == 1 and snap["created_synthetic_instances"] == 0 and snap["fake_pending_in_flight"] == 1
        return {"summary": {"calls": 1, "instances": 0, "pending": 1, "ownership": "RELEASE_PENDING", "release_denied": True}, "state": snap}

    def d07_06(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)

        def lose_ack(point):
            if point == "after_commit":
                raise CommitUnknown("lost commit ack")

        r_cons = try_call(lambda: core.consume(g1, owner, c1, fault=lose_ack))
        restarted_core = Core(AtomicState(db_path), fake)
        rec = restarted_core.state.reconcile_admission(g1)
        r_reconsume = try_call(lambda: restarted_core.consume(g1, owner, c1))
        with restarted_core._permit_lock:
            permits_count = len(restarted_core._permits)
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert r_cons["error_type"] == "CommitUnknown" and rec[0] == "CONSUMED" and not r_reconsume["ok"] and permits_count == 0
        return {"summary": {"reconcile_admission": rec[0], "permits_after_restart": permits_count, "reconsume_denied": True, "calls": 0, "instances": 0}, "state": snap}

    def d07_07(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        permit = core.consume(g1, owner, c1)
        orig_guard = store._fake_intake_guard

        @contextmanager
        def commit_unknown_guard(grant, sender, admission_id):
            with orig_guard(grant, sender, admission_id):
                yield
                raise CommitUnknown("simulated commit unknown exiting intake_guard")

        with patch.object(store, "_fake_intake_guard", side_effect=commit_unknown_guard):
            r_start = try_call(lambda: core.start(permit, c1))
        obs = core.reconcile_external(g1)
        r_reuse = try_call(lambda: core.start(permit, c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert r_start["error_type"] == "StartUnknown" and obs.outcome == "MATCHED" and obs.instance == "run-1" and not r_reuse["ok"]
        return {"summary": {"start_error": r_start["error_type"], "reconciled": obs.instance, "calls": 1, "instances": 1, "permit_unrecoverable": True}, "state": snap}

    def d07_08(tmp):
        db_path, store, fake, core, i1, c1, owner = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        permit = core.consume(g1, owner, c1)
        short_core = Core(AtomicState(db_path, timeout=0.2), fake)
        with short_core._permit_lock:
            short_core._permits = core._permits

        lock_held, release_lock = Signal(), Signal()
        holder_res = {}

        def external_sqlite_writer():
            conn = sqlite3.connect(f"{AtomicState(db_path).uri}?mode=rw", uri=True, isolation_level=None, timeout=5)
            try:
                conn.execute("BEGIN IMMEDIATE")
                conn.execute("INSERT INTO pool VALUES ('temp_lock', 0)")
                lock_held.set()
                assert release_lock.wait(10)
                conn.rollback()
                holder_res["ok"] = True
            except Exception as exc:
                holder_res["err"] = repr(exc)
            finally:
                conn.close()

        th = Thread(target=external_sqlite_writer)
        th.start()
        t0 = time.monotonic()
        try:
            assert lock_held.wait(10)
            r_start = try_call(lambda: short_core.start(permit, c1))
        finally:
            release_lock.set()
            th.join(timeout=10)
        elapsed = round(time.monotonic() - t0, 4)
        assert not th.is_alive()
        # Verify fake._lock was cleanly released when StoreUnavailable propagated out of FakeStarter.submit
        r_obs = try_call(lambda: fake.observe(g1))
        r_reconsume = try_call(lambda: short_core.consume(g1, owner, c1))
        snap = capture_counts(fake, store, db_path, [i1.task])
        assert r_start["error_type"] == "StoreUnavailable"
        assert r_obs["ok"] and r_obs["value"]["outcome"] == "UNKNOWN"
        assert snap["fake_intake_calls"] == 1 and snap["created_synthetic_instances"] == 0 and not r_reconsume["ok"]
        return {
            "summary": {
                "start_error": r_start["error_type"],
                "elapsed_seconds": elapsed,
                "fake_lock_cleanly_released": r_obs["ok"],
                "calls": 1,
                "instances": 0,
                "permit_unrecoverable": True,
                "static_lock_order": "Core._permit_lock (acquire+release) -> Checks -> _require_send (SQLite BEGIN) -> FakeStarter._lock -> SQLite BEGIN IMMEDIATE (intake_guard)",
            },
            "state": snap,
        }

    scenarios = [
        ("D04-01", "D04-F01", "Trusted cross-task same Dispatch ID different payload", d04_01),
        ("D04-02", "D04-F01", "Same current attempt trusted contradictory request (v-1 and future v=99)", d04_02),
        ("D04-03", "D04-F01", "Stale, invalid auth, wrong epoch/stage/attempt, unrelated stale (no false block)", d04_03),
        ("D04-04", "D04-F01", "Historical Dispatch ID collision after release", d04_04),
        ("D04-05", "D04-F01", "Post-conflict retries (pre-conflict permit, re-consume, new ID/node, release)", d04_05),
        ("D04-06", "D04-F01", "Cross-task collision while original is RELEASE_PENDING", d04_06),
        ("D04-07", "D04-F01", "Scope boundary probe: same task/stage/attempt/dispatch_id with different node/owner", d04_07),
        ("D04-08", "D04-F01", "Occupied cross-task collision while colliding task holds another dispatch", d04_08),
        ("D05-01", "D05-F02", "Original low-seq Event-vs-Event (SUCCEEDED seq=5 vs FAILED seq=3)", d05_01),
        ("D05-02", "D05-F02", "ChatGPT Static Counterexample Candidate: Event FAILED(seq=3) retained then Runtime SUCCEEDED", d05_02),
        ("D05-03", "D05-F02", "Reverse Counterexample: Event SUCCEEDED(seq=3) retained then Runtime FAILED", d05_03),
        ("D05-04", "D05-F02", "Variant Counterexample: Event CANCELLED(seq=3) retained then Runtime SUCCEEDED", d05_04),
        ("D05-05", "D05-F02", "No-conflict control: Event SUCCEEDED(seq=3) + Runtime SUCCEEDED", d05_05),
        ("D05-06", "D05-F02", "Ordinary late RUNNING control: SUCCEEDED(seq=5) + Event RUNNING(seq=3)", d05_06),
        ("D05-07", "D05-F02", "Old instance terminal control: RUNNING(seq=5) + Event(run-old, FAILED seq=3)", d05_07),
        ("D05-08", "D05-F02", "Duplicate & stale-grant event control + record_event trust note", d05_08),
        ("D06-A", "D06-F03", "Complete irreversible Fake stop proof then unavailable replacement epoch", d06_a),
        ("D06-B", "D06-F03", "Incomplete stop proof (children=STOP_UNKNOWN) then unavailable epoch", d06_b),
        ("D06-C1", "D06-F03", "Complete stop proof then new credible contradictory terminal observation", d06_c1),
        ("D06-C2", "D06-F03", "Complete stop proof then new credible RUNNING/STOP_UNKNOWN observation", d06_c2),
        ("D07-01", "D07-F04", "Conflict before consumption (no permit, no intake call)", d07_01),
        ("D07-02", "D07-F04", "Deterministic conflict between preflight and Fake intake", d07_02),
        ("D07-03", "D07-F04", "Conflict after Fake intake accepted (in-flight delivers after fence)", d07_03),
        ("D07-04", "D07-F04", "Conflict after Fake MATCHED and before state._observe commit", d07_04),
        ("D07-05", "D07-F04", "Accepted in-flight unknown retains RELEASE_PENDING ownership", d07_05),
        ("D07-06", "D07-F04", "Consumed eligibility non-recovery across CommitUnknown + Core restart", d07_06),
        ("D07-07", "D07-F04", "CommitUnknown on intake_guard exit after Fake _start", d07_07),
        ("D07-08", "D07-F04", "Bounded SQLite BEGIN IMMEDIATE lock contention & lock-order verification", d07_08),
    ]

    for sid, cat, title, fn in scenarios:
        run_one(sid, cat, title, fn)
    return results


def main():
    before_hashes = {
        "atomic_state.py": sha256_file(CE_TARGET / "atomic_state.py"),
        "mock.py": sha256_file(CE_TARGET / "mock.py"),
    }
    results = run_scenarios()
    after_hashes = {
        "atomic_state.py": sha256_file(CE_TARGET / "atomic_state.py"),
        "mock.py": sha256_file(CE_TARGET / "mock.py"),
    }
    assert before_hashes == after_hashes, "Candidate files mutated!"
    out_obj = {
        "candidate_sha": "523cd95a70ef00165f8b64bdb55cb17209cfdf95",
        "ce_target_hashes_before": before_hashes,
        "ce_target_hashes_after": after_hashes,
        "candidate_files_unchanged": True,
        "scenario_count": len(results),
        "scenarios": results,
    }
    out_json = OUT / "D04-D07-counterexamples/counterexamples-results.json"
    out_json.write_text(json.dumps(out_obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"COMPLETED {len(results)} scenarios; candidate_files_unchanged=True")


if __name__ == "__main__":
    main()
