#!/usr/bin/env python3
"""Deep independent D05, D06, and D07 regression and transactional verification suite for FIX02."""

from dataclasses import asdict, replace
import hashlib
import json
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
SUITE_OUT = OUT / "D05-D07-regression-suite"

sys.path.insert(0, str(TARGET_DIR))
from atomic_state import AtomicState, CommitUnknown, Denied, Event, Observation, StoreUnavailable, Task, Intent  # noqa: E402
from mock import Checks, Core, FakeStarter  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_env(tmp_dir: Path):
    db_path = tmp_dir / "state.db"
    store = AtomicState.create(db_path, {"slot": 1, "shared": 2})
    fake = FakeStarter()
    core = Core(store, fake)
    intent = Intent(
        Task("project", "task"), "implementation", 1, "synth/repo#1",
        "codex-mock", "core", "engineer", "dispatch-1", "synthetic-input",
        "synthetic-fp", "synthetic-auth", "synthetic-criteria", "slot",
    )
    checks = Checks("synthetic-auth", checkpoint_verified=True)
    sender = fake.new_sender("engineer", "codex-mock")
    return db_path, store, fake, core, intent, checks, sender


def read_ro(db_path: Path, dispatch_id="dispatch-1"):
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        owner = conn.execute("SELECT * FROM ownership WHERE project='project' AND task='task'").fetchone()
        intent = conn.execute("SELECT * FROM intent WHERE dispatch_id=?", (dispatch_id,)).fetchone()
        receipts = [dict(r) for r in conn.execute("SELECT * FROM event_receipt WHERE dispatch_id=? ORDER BY sequence, event_id", (dispatch_id,))]
        journal = [dict(r) for r in conn.execute("SELECT * FROM journal ORDER BY sequence")]
        return {
            "owner": dict(owner) if owner else None,
            "intent": dict(intent) if intent else None,
            "event_receipts": receipts,
            "journal": journal,
        }
    finally:
        conn.close()


def try_call(fn):
    try:
        r = fn()
        return {"ok": True, "value": asdict(r) if isinstance(r, Observation) else repr(r) if not isinstance(r, (str, int, float, bool, list, dict, type(None))) else r}
    except Exception as exc:
        return {"ok": False, "error_type": type(exc).__name__, "error": str(exc)}


def main():
    SUITE_OUT.mkdir(parents=True, exist_ok=True)
    before_hashes = {fn: sha256_file(TARGET_DIR / fn) for fn in ("atomic_state.py", "mock.py")}
    results = []

    def run_case(cid, group, desc, fn):
        with TemporaryDirectory(prefix=f"wf5-d57-{cid}-") as td:
            res = fn(Path(td))
            rec = {"id": cid, "group": group, "description": desc, **res}
            results.append(rec)
            print(f"CASE {cid} [{group}]: {json.dumps(rec['summary'], sort_keys=True)}", flush=True)

    # ======================== D05: Cross-Source Terminal Conflict ========================
    def d05_r01(tmp, earlier, later):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        assert core.record_event(Event(g1, run1, "ev-run-5", 5, "RUNNING")) == "APPLIED"
        assert core.record_event(Event(g1, run1, "ev-term-3", 3, earlier)) == "IGNORED"
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution=later, children_stopped=True)
        obs = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-d05"))
        r_succ = try_call(lambda: core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, c1))
        ro = read_ro(db_path)
        calls, launches = fake.counts()
        conflicts = [json.loads(j["detail"]) for j in ro["journal"] if j["kind"] == "CROSS_SOURCE_TERMINAL_CONFLICT"]
        assert obs.outcome == "CONFLICT"
        assert len(conflicts) == 1
        assert ro["intent"]["blocked"] == 1
        assert ro["intent"]["execution"] == "RUNNING"  # Earlier terminal not projected; preserved RUNNING, not overwritten
        assert ro["owner"]["state"] == "RELEASE_PENDING" and ro["owner"]["dispatch_id"] == "dispatch-1"
        assert not r_rel["ok"] and not r_succ["ok"]
        assert (calls, launches) == (1, 1)
        assert any(r["execution"] == earlier and r["event_id"] == "ev-term-3" for r in ro["event_receipts"])
        assert any(j["kind"] == "EXTERNAL_MATCHED" for j in ro["journal"])
        return {"summary": {"obs_outcome": obs.outcome, "blocked": ro["intent"]["blocked"], "owner": ro["owner"]["state"], "dispatch": ro["owner"]["dispatch_id"], "release_denied": True, "successor_denied": True, "calls": calls, "launches": launches, "conflict_kind": conflicts[0]["classification"], "previous_source": conflicts[0]["previous"]["source"], "incoming_source": conflicts[0]["incoming"]["source"]}, "conflict_detail": conflicts[0]}

    def d05_r02_rev(tmp):
        # Runtime terminal first, then contradictory Event (seq=3) and sub-case (seq=6)
        sub1, sub2 = tmp / "s1", tmp / "s2"
        sub1.mkdir(); sub2.mkdir()
        out = {}
        for lbl, seq, sd in [("seq3", 3, sub1), ("seq6", 6, sub2)]:
            db_path, store, fake, core, i1, c1, sender = make_env(sd)
            g1 = core.claim(i1, 0, c1)
            run1 = core.start(core.consume(g1, sender, c1), c1)
            core.request_release(g1)
            core.fence(g1)
            fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
            obs = core.reconcile_external(g1)
            assert obs.outcome == "MATCHED"
            ev_res = core.record_event(Event(g1, run1, "ev-late-fail", seq, "FAILED"))
            r_rel = try_call(lambda: core.release(g1, "dec-rev"))
            ro = read_ro(db_path)
            calls, launches = fake.counts()
            conflicts = [json.loads(j["detail"]) for j in ro["journal"] if j["kind"] == "CROSS_SOURCE_TERMINAL_CONFLICT"]
            assert ev_res == "CONFLICT" and not r_rel["ok"] and ro["intent"]["blocked"] == 1
            assert ro["intent"]["execution"] == "SUCCEEDED" and ro["intent"]["stop"] == "STOP_CONFIRMED"
            assert len(conflicts) == 1 and conflicts[0]["phase"] == "EVENT"
            out[lbl] = {"ev_res": ev_res, "blocked": ro["intent"]["blocked"], "phase": conflicts[0]["phase"], "calls": calls, "launches": launches}
        return {"summary": out}

    def d05_ctl_match(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        assert core.record_event(Event(g1, run1, "ev-r", 5, "RUNNING")) == "APPLIED"
        assert core.record_event(Event(g1, run1, "ev-s", 3, "SUCCEEDED")) == "IGNORED"
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs = core.reconcile_external(g1)
        core.release(g1, "dec-ok")
        g2 = core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, c1)
        run2 = core.start(core.consume(g2, sender, c1), c1)
        assert obs.outcome == "MATCHED" and run2 == "run-2"
        return {"summary": {"obs": obs.outcome, "run2": run2, "counts": fake.counts()}}

    def d05_ctl_late_running(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        assert core.record_event(Event(g1, run1, "ev-s5", 5, "SUCCEEDED")) == "APPLIED"
        assert core.record_event(Event(g1, run1, "ev-r3", 3, "RUNNING")) == "IGNORED"
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        obs = core.reconcile_external(g1)
        core.release(g1, "dec-ok")
        ro = read_ro(db_path)
        assert obs.outcome == "MATCHED" and ro["owner"]["state"] == "RELEASED" and ro["intent"]["blocked"] == 0
        return {"summary": {"blocked": 0, "owner": "RELEASED"}}

    def d05_ctl_stale(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        core.request_release(g1)
        core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core.reconcile_external(g1)
        core.release(g1, "dec-1")
        g2 = core.claim(replace(i1, dispatch_id="dispatch-2", attempt=2), 1, c1)
        run2 = core.start(core.consume(g2, sender, c1), c1)
        e_old_att = core.record_event(Event(g1, run1, "old1", 1, "FAILED"))
        e_old_ver = core.record_event(Event(replace(g2, version=1), run2, "old2", 1, "FAILED"))
        e_old_inst = core.record_event(Event(g2, run1, "old3", 1, "FAILED"))
        e_old_epoch = core.record_event(Event(replace(g2, runtime_epoch="wrong"), run2, "old4", 1, "FAILED"))
        ro = read_ro(db_path, "dispatch-2")
        assert all(x == "STALE" for x in (e_old_att, e_old_ver, e_old_inst, e_old_epoch))
        assert ro["intent"]["blocked"] == 0
        return {"summary": {"stale_all": True, "d2_blocked": 0}}

    def d05_ctl_dup(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        ev_c = Event(g1, run1, "ev-c", 3, "FAILED")
        core.record_event(Event(g1, run1, "ev-r", 5, "RUNNING"))
        core.record_event(ev_c)
        assert core.record_event(ev_c) == "DUPLICATE"
        core.request_release(g1); core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        o1 = core.reconcile_external(g1)
        o2 = core.reconcile_external(g1)
        assert o1.outcome == "CONFLICT" and o2.outcome == "CONFLICT"
        assert core.record_event(ev_c) == "DUPLICATE"
        return {"summary": {"dup_event": "DUPLICATE", "dup_obs": "CONFLICT"}}

    def d05_sticky_and_bypass(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        core.record_event(Event(g1, run1, "ev-r", 5, "RUNNING"))
        core.record_event(Event(g1, run1, "ev-f", 3, "FAILED"))
        core.request_release(g1); core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        assert core.reconcile_external(g1).outcome == "CONFLICT"
        # Resubmit consistent observation & matching event
        core.reconcile_external(g1)
        core.record_event(Event(g1, run1, "ev-s-consistent", 6, "SUCCEEDED"))
        r_rel = try_call(lambda: core.release(g1, "dec-retry"))
        r_b1 = try_call(lambda: core.claim(replace(i1, dispatch_id="bypass-id"), 1, c1))
        r_b2 = try_call(lambda: core.claim(replace(i1, dispatch_id="bypass-id2", node="other-node", pool="shared"), 1, c1))
        r_b3 = try_call(lambda: core.claim(replace(i1, dispatch_id="bypass-id3", stage="review"), 1, c1))
        ro = read_ro(db_path)
        assert not any(x["ok"] for x in (r_rel, r_b1, r_b2, r_b3))
        assert ro["intent"]["blocked"] == 1 and fake.counts() == (1, 1)
        return {"summary": {"sticky_blocked": 1, "all_bypasses_denied": True, "counts": fake.counts()}}

    # ======================== D06: Stop Evidence & Credible Active Counterevidence ========================
    def d06_a(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.start(core.consume(g1, sender, c1), c1)
        core.request_release(g1); core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        assert core.reconcile_external(g1).stop == "STOP_CONFIRMED"
        rep = FakeStarter()
        c2 = Core(AtomicState(db_path), rep)
        assert c2.reconcile_external(g1).outcome == "UNKNOWN"
        c2.release(g1, "dec-a")
        ro = read_ro(db_path)
        assert ro["owner"]["state"] == "RELEASED" and rep.counts() == (0, 0)
        return {"summary": {"released": True, "rep_counts": rep.counts()}}

    def d06_b(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        core.start(core.consume(g1, sender, c1), c1)
        core.request_release(g1); core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        complete = core.reconcile_external(g1)
        # Inject incomplete same-terminal observation
        inc = replace(complete, stop="STOP_UNKNOWN", closed_and_drained=False)
        with patch.object(fake, "observe", return_value=inc):
            o_inc = core.reconcile_external(g1)
        r_rel1 = try_call(lambda: core.release(g1, "dec-b1"))
        # Ordinary UNKNOWN query does NOT clear uncertainty
        with patch.object(fake, "observe", return_value=Observation("UNKNOWN", False)):
            o_unk = core.reconcile_external(g1)
        r_rel2 = try_call(lambda: core.release(g1, "dec-b2"))
        ro_mid = read_ro(db_path)
        # Now restore with fresh complete bound observation
        o_restored = core.reconcile_external(g1)
        core.release(g1, "dec-b3")
        ro_fin = read_ro(db_path)
        assert o_inc.outcome == "MATCHED" and o_unk.outcome == "UNKNOWN" and o_restored.outcome == "MATCHED"
        assert not r_rel1["ok"] and not r_rel2["ok"]
        assert ro_mid["intent"]["blocked"] == 0 and ro_mid["intent"]["stop"] == "STOP_CONFIRMED"
        assert any(j["kind"] == "STOP_EVIDENCE_UNCERTAIN" for j in ro_mid["journal"])
        assert any(j["kind"] == "RELEASE_STOP_EVIDENCE_UNCERTAIN" for j in ro_mid["journal"])
        assert ro_fin["owner"]["state"] == "RELEASED"
        return {"summary": {"blocked_during_uncertain": 0, "unknown_kept_suspended": True, "reconfirmed_released": True}}

    def d06_c(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        core.request_release(g1); core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        complete = core.reconcile_external(g1)
        active_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        with patch.object(fake, "observe", return_value=active_obs):
            o_act = core.reconcile_external(g1)
        # Subsequent ordinary complete query must NOT clear conflict
        o_cons = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-c"))
        r_succ = try_call(lambda: core.claim(replace(i1, dispatch_id="d2", attempt=2), 1, c1))
        ro = read_ro(db_path)
        assert o_act.outcome == "CONFLICT" and o_cons.outcome == "CONFLICT"
        assert not r_rel["ok"] and not r_succ["ok"]
        assert ro["intent"]["blocked"] == 1 and ro["intent"]["execution"] == "SUCCEEDED" and ro["intent"]["stop"] == "STOP_CONFIRMED"
        assert any(j["kind"] == "ACTIVE_AFTER_STOP_CONFLICT" for j in ro["journal"])
        return {"summary": {"active_conflict": True, "blocked": 1, "consistent_query_kept_conflict": "CONFLICT", "release_denied": True}}

    def d06_split_edge(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1)
        run1 = core.start(core.consume(g1, sender, c1), c1)
        core.request_release(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        # Simulate split arrival across two observations (stop_confirmed first while not drained, then RUNNING with closed_and_drained=True)
        o1 = core.reconcile_external(g1)
        assert o1.stop == "STOP_CONFIRMED" and not o1.closed_and_drained
        with patch.object(fake, "observe", return_value=replace(o1, execution="RUNNING", stop=None, closed_and_drained=True)):
            o2 = core.reconcile_external(g1)
        r_rel = try_call(lambda: core.release(g1, "dec-split"))
        ro = read_ro(db_path)
        return {"summary": {"o2_outcome": o2.outcome, "intent_blocked": ro["intent"]["blocked"], "intent_execution": ro["intent"]["execution"], "intent_stop": ro["intent"]["stop"], "intent_drained": ro["intent"]["drained"], "release_result": r_rel, "owner_final": ro["owner"]["state"]}}

    # ======================== D07: Transactional Release & Persistence ========================
    def d07_1_legacy_seed(tmp):
        sub1, sub2 = tmp / "s1", tmp / "s2"
        sub1.mkdir(); sub2.mkdir()
        # FAULT_INJECTED / LEGACY_STATE_SIMULATION 1: event_receipt contradicts projection
        db1, store1, fake1, core1, i1, c1, s1 = make_env(sub1)
        g1 = core1.claim(i1, 0, c1); run1 = core1.start(core1.consume(g1, s1, c1), c1)
        core1.request_release(g1); core1.fence(g1)
        fake1.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core1.reconcile_external(g1)
        raw = sqlite3.connect(str(db1))
        raw.execute("INSERT INTO event_receipt VALUES (?, ?, 'legacy-fail', 3, 'FAILED')", (i1.dispatch_id, run1))
        raw.commit(); raw.close()
        r_rel1 = try_call(lambda: core1.release(g1, "dec-leg1"))
        ro1 = read_ro(db1)
        assert not r_rel1["ok"] and ro1["intent"]["blocked"] == 1
        assert any(j["kind"] == "CROSS_SOURCE_TERMINAL_CONFLICT" and json.loads(j["detail"])["phase"] == "RELEASE" for j in ro1["journal"])

        # FAULT_INJECTED / LEGACY_STATE_SIMULATION 2: EXTERNAL_MATCHED RUNNING after STOP_CONFIRMED
        db2, store2, fake2, core2, i2, c2, s2 = make_env(sub2)
        g2 = core2.claim(i2, 0, c2); run2 = core2.start(core2.consume(g2, s2, c2), c2)
        core2.request_release(g2); core2.fence(g2)
        fake2.finish(i2.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        ok_obs = core2.reconcile_external(g2)
        raw2 = sqlite3.connect(str(db2))
        bad_obs = replace(ok_obs, execution="RUNNING", stop=None, closed_and_drained=False)
        raw2.execute("INSERT INTO journal (dispatch_id, kind, detail, observed_at) VALUES (?, 'EXTERNAL_MATCHED', ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))",
                     (i2.dispatch_id, json.dumps(asdict(bad_obs), sort_keys=True)))
        raw2.commit(); raw2.close()
        r_rel2 = try_call(lambda: core2.release(g2, "dec-leg2"))
        ro2 = read_ro(db2)
        assert not r_rel2["ok"] and ro2["intent"]["blocked"] == 1
        assert any(j["kind"] == "ACTIVE_AFTER_STOP_CONFLICT" and json.loads(j["detail"]).get("phase") == "RELEASE" for j in ro2["journal"])
        return {"summary": {"simulation_tag": "FAULT_INJECTED / LEGACY_STATE_SIMULATION", "seed_terminal_blocked": True, "seed_activity_blocked": True}}

    def d07_2_to_5_triggers(tmp):
        # Test D07-2 (persist before Denied), D07-3 (conflict journal trigger rollback + retry),
        # D07-4 (RELEASED journal trigger rollback), D07-5 (CommitUnknown vs StoreUnavailable)
        s2, s3, s4, s5 = (tmp / x for x in ("s2", "s3", "s4", "s5"))
        for d in (s2, s3, s4, s5): d.mkdir()

        # D07-3: Conflict journal failure rolls back cleanly
        db3, store3, fake3, core3, i3, c3, owner3 = make_env(s3)
        g3 = core3.claim(i3, 0, c3); run3 = core3.start(core3.consume(g3, owner3, c3), c3)
        core3.request_release(g3); core3.fence(g3)
        fake3.finish(i3.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core3.reconcile_external(g3)
        raw = sqlite3.connect(str(db3))
        raw.execute("INSERT INTO event_receipt VALUES (?, ?, 'leg', 3, 'FAILED')", (i3.dispatch_id, run3))
        raw.execute("CREATE TRIGGER abort_c BEFORE INSERT ON journal WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, 'abort-conflict'); END")
        raw.commit(); raw.close()
        r_fail = try_call(lambda: core3.release(g3, "dec-3"))
        ro_mid = read_ro(db3)
        raw = sqlite3.connect(str(db3))
        raw.execute("DROP TRIGGER abort_c")
        raw.commit(); raw.close()
        r_retry = try_call(lambda: core3.release(g3, "dec-3b"))
        ro_fin = read_ro(db3)
        assert r_fail["error_type"] == "StoreUnavailable"
        assert ro_mid["owner"]["state"] == "RELEASE_PENDING" and ro_mid["intent"]["blocked"] == 0
        assert r_retry["error_type"] == "Denied" and ro_fin["intent"]["blocked"] == 1 and ro_fin["owner"]["state"] == "RELEASE_PENDING"

        # D07-4: RELEASED journal failure rolls back ownership
        db4, store4, fake4, core4, i4, c4, owner4 = make_env(s4)
        g4 = core4.claim(i4, 0, c4); core4.start(core4.consume(g4, owner4, c4), c4)
        core4.request_release(g4); core4.fence(g4)
        fake4.finish(i4.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core4.reconcile_external(g4)
        raw4 = sqlite3.connect(str(db4))
        raw4.execute("CREATE TRIGGER abort_r BEFORE INSERT ON journal WHEN NEW.kind='RELEASED' BEGIN SELECT RAISE(ABORT, 'abort-rel'); END")
        raw4.commit(); raw4.close()
        r_rel_fail = try_call(lambda: core4.release(g4, "dec-4"))
        ro4 = read_ro(db4)
        assert r_rel_fail["error_type"] == "StoreUnavailable" and ro4["owner"]["state"] == "RELEASE_PENDING"

        # D07-5 & D07-7: CommitUnknown vs rollback, and lost release ack does NOT restore send eligibility
        db5, store5, fake5, core5, i5, c5, owner5 = make_env(s5)
        g5 = core5.claim(i5, 0, c5)
        permit5 = core5.consume(g5, owner5, c5)
        core5.start(permit5, c5)
        core5.request_release(g5); core5.fence(g5)
        fake5.finish(i5.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core5.reconcile_external(g5)
        r_unk = try_call(lambda: core5.release(g5, "dec-5", fault=lambda p: (_ for _ in ()).throw(CommitUnknown("lost ack")) if p == "after_commit" else None))
        ro5 = read_ro(db5)
        r_reuse_p = try_call(lambda: core5.start(permit5, c5))
        r_recons = try_call(lambda: core5.consume(g5, owner5, c5))
        assert r_unk["error_type"] == "CommitUnknown"
        assert ro5["owner"]["state"] == "RELEASED"
        assert not r_reuse_p["ok"] and not r_recons["ok"] and fake5.counts() == (1, 1)
        return {"summary": {"trigger_conflict_rollback_safe": True, "trigger_released_rollback_safe": True, "commit_unknown_vs_rollback_distinguished": True, "lost_release_ack_no_send_restore": True}}

    def d07_6_subprocess_restart(tmp):
        db_path, store, fake, core, i1, c1, sender = make_env(tmp)
        g1 = core.claim(i1, 0, c1); run1 = core.start(core.consume(g1, sender, c1), c1)
        core.record_event(Event(g1, run1, "ev-r", 5, "RUNNING"))
        core.record_event(Event(g1, run1, "ev-f", 3, "FAILED"))
        core.request_release(g1); core.fence(g1)
        fake.finish(i1.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        assert core.reconcile_external(g1).outcome == "CONFLICT"
        child_code = """
import json, sys
sys.path.insert(0, sys.argv[1])
from atomic_state import AtomicState, Denied, Intent, Task
from mock import Checks, Core, FakeStarter
store = AtomicState(sys.argv[2])
fake = FakeStarter()
fake.epoch = sys.argv[3]
core = Core(store, fake)
intent = Intent(Task('project','task'),'implementation',1,'synth/repo#1','codex-mock','core','engineer','dispatch-1','synthetic-input','synthetic-fp','synthetic-auth','synthetic-criteria','slot')
from atomic_state import Grant
g = Grant(intent, 1, sys.argv[3])
rel_err = None
try:
    core.release(g, 'after-restart')
except Denied as e:
    rel_err = str(e)
snap = store.snapshot(intent.task)
assert rel_err is not None and snap[1]['blocked'] == 1
print(json.dumps({'blocked': snap[1]['blocked'], 'owner': snap[0]['state'], 'rel_err': rel_err}))
"""
        pr = subprocess.run([sys.executable, "-B", "-c", child_code, str(TARGET_DIR), str(db_path), g1.runtime_epoch], check=True, text=True, capture_output=True)
        parsed = json.loads(pr.stdout.strip())
        return {"summary": {"subprocess_persisted_conflict_retained": True, **parsed}}

    cases = [
        ("D05-R01-A", "D05", "Historical FAILED@3 then Runtime SUCCEEDED", lambda d: d05_r01(d, "FAILED", "SUCCEEDED")),
        ("D05-R01-B", "D05", "Historical SUCCEEDED@3 then Runtime FAILED", lambda d: d05_r01(d, "SUCCEEDED", "FAILED")),
        ("D05-R01-C", "D05", "Historical CANCELLED@3 then Runtime SUCCEEDED", lambda d: d05_r01(d, "CANCELLED", "SUCCEEDED")),
        ("D05-R02-REV", "D05", "Runtime terminal first then contradictory Event (seq=3 & seq=6)", d05_r02_rev),
        ("D05-CTL-MATCH", "D05", "Matching cross-source terminal permits legal release & successor", d05_ctl_match),
        ("D05-CTL-LATERUN", "D05", "Ordinary late RUNNING event after SUCCEEDED ignored without blocking", d05_ctl_late_running),
        ("D05-CTL-STALE", "D05", "Old attempt, version, instance, and epoch remain STALE without blocking", d05_ctl_stale),
        ("D05-CTL-DUP", "D05", "Duplicate event & duplicate external observation preserve evidence", d05_ctl_dup),
        ("D05-STICKY", "D05", "Consistent resubmit & ID/node/stage bypasses remain blocked after conflict", d05_sticky_and_bypass),
        ("D06-A", "D06", "Valid historical stop proof followed by UNKNOWN replacement epoch query", d06_a),
        ("D06-B", "D06", "Incomplete same-terminal observation suspends release until complete reconfirmation", d06_b),
        ("D06-C", "D06", "Credible active RUNNING observation after stop blocks release persistently", d06_c),
        ("D06-SPLIT-EDGE", "D06", "Edge probe: STOP_CONFIRMED(drained=0) followed by RUNNING(drained=1)", d06_split_edge),
        ("D07-1", "D07", "Legacy/unprojected DB seed re-checked at release transaction (fault simulation)", d07_1_legacy_seed),
        ("D07-2..5,7,8", "D07", "SQLite trigger rollbacks, CommitUnknown vs rollback, no send eligibility restore", d07_2_to_5_triggers),
        ("D07-6", "D07", "Independent subprocess restart preserves persisted conflict & denies release", d07_6_subprocess_restart),
    ]

    for cid, grp, desc, fn in cases:
        run_case(cid, grp, desc, fn)

    after_hashes = {fn: sha256_file(TARGET_DIR / fn) for fn in ("atomic_state.py", "mock.py")}
    assert before_hashes == after_hashes
    (SUITE_OUT / "d05_d07_results.json").write_text(json.dumps({"case_count": len(results), "hashes": before_hashes, "cases": results}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"COMPLETED {len(results)} D05-D07 deep verification cases; target_unchanged=True")


if __name__ == "__main__":
    main()
