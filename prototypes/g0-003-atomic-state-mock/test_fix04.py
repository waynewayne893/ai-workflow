"""Deterministic evidence-lifecycle and release-consistency tests for FIX04 (EXECUTOR SELF-TEST)."""

from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Barrier, Event as Signal, Lock, Thread
import unittest
from unittest.mock import patch

from atomic_state import (
    AtomicState,
    CommitUnknown,
    Denied,
    Event,
    Intent,
    Observation,
    StoreUnavailable,
    Task,
)
from mock import Checks, Core, FakeStarter, StartUnknown


class Fix04Tests(unittest.TestCase):
    def track_fake(self, fake):
        orig_start = fake._start
        orig_finish = fake.finish

        def sample_unlocked():
            active = sum(not (r.parent_stopped and r.children_stopped) for r in fake._runs)
            with self._sample_lock:
                self._active_samples.append(active)

        def tracked_start(request):
            run = orig_start(request)
            sample_unlocked()
            return run

        def tracked_finish(dispatch_id, *, execution, children_stopped):
            res = orig_finish(dispatch_id, execution=execution, children_stopped=children_stopped)
            with fake._lock:
                sample_unlocked()
            return res

        fake._start = tracked_start
        fake.finish = tracked_finish
        self._tracked_fakes.append(fake)
        return fake

    def make_isolated_core(self, name, capacities=None):
        sub = self.temp_root / name
        sub.mkdir()
        db_p = sub / "state.db"
        st = AtomicState.create(db_p, capacities or {"slot": 1, "shared": 2})
        fk = self.track_fake(FakeStarter())
        cr = Core(st, fk)
        sd = fk.new_sender("engineer", "codex-mock")
        gr = cr.claim(self.intent, 0, self.checks)
        r1 = cr.start(cr.consume(gr, sd, self.checks), self.checks)
        return db_p, st, fk, cr, gr, r1

    def stop_and_drain_for(self, cr, fk, gr, dispatch_id="dispatch-1", execution="SUCCEEDED", children_stopped=True):
        cr.request_release(gr)
        cr.fence(gr)
        fk.finish(dispatch_id, execution=execution, children_stopped=children_stopped)
        obs = cr.reconcile_external(gr)
        self.assertEqual("STOP_CONFIRMED", obs.stop)
        self.assertTrue(obs.closed_and_drained)
        return obs

    def setUp(self):
        temp = TemporaryDirectory(prefix="wf5-fix04-")
        self.addCleanup(temp.cleanup)
        self.temp_root = Path(temp.name)
        self.path = self.temp_root / "state.db"
        self.store = AtomicState.create(self.path, {"slot": 1, "shared": 2})
        self._sample_lock = Lock()
        self._active_samples = [0]
        self._tracked_fakes = []
        self.fake = self.track_fake(FakeStarter())
        self.core = Core(self.store, self.fake)
        self.intent = Intent(
            Task("project", "task"), "implementation", 1, "synth/repo#1",
            "codex-mock", "core", "engineer", "dispatch-1",
            "synthetic-input-v1", "synthetic-content-v1",
            "synthetic-auth", "synthetic-criteria", "slot",
        )
        self.checks = Checks("synthetic-auth", checkpoint_verified=True)
        self.sender = self.fake.new_sender("engineer", "codex-mock")
        self.grant = self.core.claim(self.intent, 0, self.checks)
        self.run1 = self.core.start(self.core.consume(self.grant, self.sender, self.checks), self.checks)
        self.expected_counts = (1, 1)
        self.outcome = ""

    def tearDown(self):
        calls, launches = self.fake.counts()
        self.assertEqual((calls, launches), self.expected_counts)
        active_now = 0
        for fk in self._tracked_fakes:
            with fk._lock:
                cur = sum(not (r.parent_stopped and r.children_stopped) for r in fk._runs)
            with self._sample_lock:
                self._active_samples.append(cur)
            if fk is self.fake:
                active_now = cur
        max_active = max(self._active_samples)
        self.assertLessEqual(max_active, 1)
        total_calls = sum(fk.counts()[0] for fk in self._tracked_fakes)
        total_launches = sum(fk.counts()[1] for fk in self._tracked_fakes)
        row = {
            "test": self._testMethodName,
            "calls": calls,
            "launches": launches,
            "total_calls": total_calls,
            "total_launches": total_launches,
            "tracked_fakes": len(self._tracked_fakes),
            "max_active_sampled": max_active,
            "active_sample_count": len(self._active_samples),
            "active_at_teardown": active_now,
            "scope": "one task, tracked synthetic Fake(s)",
            "self_test": "EXECUTOR_SELF_TEST",
            "outcome": self.outcome,
        }
        print("FIX04_CASE " + json.dumps(row, sort_keys=True), flush=True)

    @staticmethod
    def exec_sql(db_path: Path, sql: str):
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute(sql)
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def read_ro(db_path: Path, task_name="task", dispatch_id="dispatch-1"):
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            owner = dict(conn.execute("SELECT * FROM ownership WHERE project='project' AND task=?", (task_name,)).fetchone())
            intent = dict(conn.execute("SELECT * FROM intent WHERE dispatch_id=?", (dispatch_id,)).fetchone())
            journal_kinds = [r["kind"] for r in conn.execute("SELECT kind FROM journal ORDER BY sequence")]
            return owner, intent, journal_kinds
        finally:
            conn.close()

    def assert_no_successor(self, core=None, expected_version=1, attempt=2):
        target = core or self.core
        with self.assertRaises(Denied):
            target.claim(
                replace(self.intent, dispatch_id=f"dispatch-{attempt}", attempt=attempt),
                expected_version,
                self.checks,
            )

    def test_T01_r03_t06_acquired_running_observation_blocks_concurrent_release(self):
        # Part A: Pause strictly AFTER FakeStarter.observe returns credible RUNNING to Core, BEFORE _persist_evidence.
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        returned_to_core = Signal()
        allow_persist = Signal()
        trace = []
        lock_free_after_observe = {}
        obs_out = {}
        rel_out = {}
        orig_persist = self.core._persist_evidence

        def fake_observe_running(gr):
            trace.append("observe_returned_running")
            return running_obs

        def wrapped_persist(gr, ev, wr):
            if gr == self.grant and ev == running_obs:
                acq = self.core._evidence_lock.acquire(blocking=False)
                lock_free_after_observe["free"] = acq
                if acq:
                    self.core._evidence_lock.release()
                returned_to_core.set()
                if not allow_persist.wait(10):
                    raise TimeoutError("timed out waiting before _persist_evidence")
                trace.append("enter_persist")
            return orig_persist(gr, ev, wr)

        def rec_worker():
            try:
                obs_out["obs"] = self.core.reconcile_external(self.grant)
            except Exception as exc:
                obs_out["exc"] = exc

        with patch.object(self.fake, "observe", side_effect=fake_observe_running), \
             patch.object(self.core, "_persist_evidence", side_effect=wrapped_persist):
            th = Thread(target=rec_worker)
            th.start()
            try:
                self.assertTrue(returned_to_core.wait(10))
                self.assertTrue(lock_free_after_observe.get("free"))
                self.assertEqual(1, len(self.core._active_evidence))
                try:
                    self.core.release(self.grant, "dec-t01-a-race")
                    rel_out["status"] = "RETURNED"
                except Exception as exc:
                    trace.append("release_denied")
                    rel_out["status"] = type(exc).__name__
                    rel_out["exc"] = exc
            finally:
                allow_persist.set()
            th.join(timeout=10)
            self.assertFalse(th.is_alive())

        self.assertEqual("Denied", rel_out.get("status"))
        self.assertIn("in progress", str(rel_out.get("exc")))
        self.assertEqual("CONFLICT", obs_out["obs"].outcome)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.assertLess(trace.index("observe_returned_running"), trace.index("release_denied"))
        self.assertLess(trace.index("release_denied"), trace.index("enter_persist"))

        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertEqual(1, intent["blocked"])
        self.assertIn("ACTIVE_AFTER_STOP_CONFLICT", kinds)
        self.assertNotIn("RELEASED", kinds)
        self.assert_no_successor()

        # Part B: Pause INSIDE FakeStarter.observe (while holding active evidence token) -> concurrent release fails closed.
        db_b, _, fk_b, cr_b, gr_b, _ = self.make_isolated_core("partb")
        complete_b = self.stop_and_drain_for(cr_b, fk_b, gr_b)
        running_b = replace(complete_b, execution="RUNNING", stop=None, closed_and_drained=False)
        in_obs = Signal()
        release_obs = Signal()
        lock_free_in_obs = {}
        b_out = {}

        def paused_obs(gr):
            acq = cr_b._evidence_lock.acquire(blocking=False)
            lock_free_in_obs["free"] = acq
            if acq:
                cr_b._evidence_lock.release()
            in_obs.set()
            if not release_obs.wait(10):
                raise TimeoutError("timed out inside FakeStarter.observe")
            return running_b

        with patch.object(fk_b, "observe", side_effect=paused_obs):
            th_b = Thread(target=lambda: b_out.__setitem__("obs", cr_b.reconcile_external(gr_b)))
            th_b.start()
            try:
                self.assertTrue(in_obs.wait(10))
                self.assertTrue(lock_free_in_obs.get("free"))
                with self.assertRaisesRegex(Denied, "in progress"):
                    cr_b.release(gr_b, "dec-t01-b-race")
            finally:
                release_obs.set()
            th_b.join(timeout=10)
            self.assertFalse(th_b.is_alive())

        self.assertEqual("CONFLICT", b_out["obs"].outcome)
        owner_b, intent_b, kinds_b = self.read_ro(db_b)
        self.assertEqual("RELEASE_PENDING", owner_b["state"])
        self.assertEqual(1, intent_b["blocked"])
        self.assertIn("ACTIVE_AFTER_STOP_CONFLICT", kinds_b)
        self.assert_no_successor(cr_b)
        self.outcome = "acquired_running_blocked_release_in_both_windows"

    def test_T02_acquired_contradictory_terminal_and_uncertain_stop_handled_before_release(self):
        # Part A: Acquired contradictory FAILED observation paused before _persist_evidence blocks release -> conflict persisted.
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant, execution="SUCCEEDED")
        failed_obs = replace(complete, execution="FAILED", stop="STOP_CONFIRMED", closed_and_drained=True)
        acquired = Signal()
        proceed = Signal()
        orig_persist = self.core._persist_evidence
        t_out = {}

        def gate_persist(gr, ev, wr):
            if ev == failed_obs:
                acquired.set()
                if not proceed.wait(10):
                    raise TimeoutError("timed out before failed_obs persist")
            return orig_persist(gr, ev, wr)

        with patch.object(self.fake, "observe", return_value=failed_obs), \
             patch.object(self.core, "_persist_evidence", side_effect=gate_persist):
            th = Thread(target=lambda: t_out.__setitem__("obs", self.core.reconcile_external(self.grant)))
            th.start()
            try:
                self.assertTrue(acquired.wait(10))
                with self.assertRaisesRegex(Denied, "in progress"):
                    self.core.release(self.grant, "dec-t02-a-race")
            finally:
                proceed.set()
            th.join(timeout=10)
            self.assertFalse(th.is_alive())

        self.assertEqual("CONFLICT", t_out["obs"].outcome)
        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertEqual(1, intent["blocked"])
        self.assertIn("CROSS_SOURCE_TERMINAL_CONFLICT", kinds)
        with self.assertRaises(Denied):
            self.core.release(self.grant, "dec-t02-a-after")

        # Part B: Acquired uncertain stop observation paused before _persist_evidence blocks concurrent & subsequent release.
        db_b, _, fk_b, cr_b, gr_b, _ = self.make_isolated_core("uncertain")
        complete_b = self.stop_and_drain_for(cr_b, fk_b, gr_b, execution="SUCCEEDED")
        uncertain_obs = replace(complete_b, execution="SUCCEEDED", stop="STOP_UNKNOWN", closed_and_drained=False)
        acquired_b = Signal()
        proceed_b = Signal()
        orig_persist_b = cr_b._persist_evidence
        b_out = {}

        def gate_persist_b(gr, ev, wr):
            if ev == uncertain_obs:
                acquired_b.set()
                if not proceed_b.wait(10):
                    raise TimeoutError("timed out before uncertain_obs persist")
            return orig_persist_b(gr, ev, wr)

        with patch.object(fk_b, "observe", return_value=uncertain_obs), \
             patch.object(cr_b, "_persist_evidence", side_effect=gate_persist_b):
            th_b = Thread(target=lambda: b_out.__setitem__("obs", cr_b.reconcile_external(gr_b)))
            th_b.start()
            try:
                self.assertTrue(acquired_b.wait(10))
                with self.assertRaisesRegex(Denied, "in progress"):
                    cr_b.release(gr_b, "dec-t02-b-race")
            finally:
                proceed_b.set()
            th_b.join(timeout=10)
            self.assertFalse(th_b.is_alive())

        self.assertEqual("MATCHED", b_out["obs"].outcome)
        with self.assertRaisesRegex(Denied, "prior stop evidence still applies"):
            cr_b.release(gr_b, "dec-t02-b-after")
        owner_b, intent_b, kinds_b = self.read_ro(db_b)
        self.assertEqual("RELEASE_PENDING", owner_b["state"])
        self.assertEqual(0, intent_b["blocked"])
        self.assertIn("STOP_EVIDENCE_UNCERTAIN", kinds_b)
        self.assertIn("RELEASE_STOP_EVIDENCE_UNCERTAIN", kinds_b)
        self.assertNotIn("RELEASED", kinds_b)
        self.outcome = "contradictory_terminal_and_uncertain_stop_handled_before_release"

    def test_T03_true_release_first_control_zero_observe_calls(self):
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        self.core.release(self.grant, "dec-t03-clean")

        with patch.object(self.fake, "observe", wraps=self.fake.observe) as obs_spy, \
             patch.object(self.fake, "cancel", wraps=self.fake.cancel) as cancel_spy:
            with self.assertRaises(Denied):
                self.core.reconcile_external(self.grant)
            with self.assertRaises(Denied):
                self.core.cancel(self.grant)
            self.assertEqual(0, obs_spy.call_count)
            self.assertEqual(0, cancel_spy.call_count)

        self.assertEqual("STALE", self.core.record_event(Event(self.grant, self.run1, "ev-t03-stale", 5, "FAILED")))
        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASED", owner["state"])
        self.assertEqual(0, intent["blocked"])
        self.assertIn("STALE_EVENT", kinds)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.outcome = "release_first_zero_fake_reads_and_stale_event"

    def test_T04_evidence_first_conflict_blocking_preserved(self):
        # Case A: RUNNING via reconcile_external
        complete_a = self.stop_and_drain_for(self.core, self.fake, self.grant)
        with patch.object(self.fake, "observe", return_value=replace(complete_a, execution="RUNNING", stop=None, closed_and_drained=False)):
            self.assertEqual("CONFLICT", self.core.reconcile_external(self.grant).outcome)
        with self.assertRaises(Denied):
            self.core.release(self.grant, "dec-t04-a")
        owner_a, intent_a, kinds_a = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner_a["state"])
        self.assertEqual(1, intent_a["blocked"])
        self.assertIn("ACTIVE_AFTER_STOP_CONFLICT", kinds_a)
        self.assert_no_successor()

        # Case B: Contradictory FAILED via reconcile_external
        db_b, _, fk_b, cr_b, gr_b, _ = self.make_isolated_core("term")
        complete_b = self.stop_and_drain_for(cr_b, fk_b, gr_b, execution="SUCCEEDED")
        with patch.object(fk_b, "observe", return_value=replace(complete_b, execution="FAILED")):
            self.assertEqual("CONFLICT", cr_b.reconcile_external(gr_b).outcome)
        with self.assertRaises(Denied):
            cr_b.release(gr_b, "dec-t04-b")
        owner_b, intent_b, kinds_b = self.read_ro(db_b)
        self.assertEqual("RELEASE_PENDING", owner_b["state"])
        self.assertEqual(1, intent_b["blocked"])
        self.assertIn("CROSS_SOURCE_TERMINAL_CONFLICT", kinds_b)
        self.assert_no_successor(cr_b)

        # Case C: STOP_UNKNOWN via reconcile_external
        db_c, _, fk_c, cr_c, gr_c, _ = self.make_isolated_core("stop-unk")
        complete_c = self.stop_and_drain_for(cr_c, fk_c, gr_c)
        with patch.object(fk_c, "observe", return_value=replace(complete_c, stop="STOP_UNKNOWN", closed_and_drained=False)):
            self.assertEqual("MATCHED", cr_c.reconcile_external(gr_c).outcome)
        with self.assertRaisesRegex(Denied, "prior stop evidence still applies"):
            cr_c.release(gr_c, "dec-t04-c")
        owner_c, _, kinds_c = self.read_ro(db_c)
        self.assertEqual("RELEASE_PENDING", owner_c["state"])
        self.assertIn("STOP_EVIDENCE_UNCERTAIN", kinds_c)
        self.assertIn("RELEASE_STOP_EVIDENCE_UNCERTAIN", kinds_c)
        self.assert_no_successor(cr_c)
        self.outcome = "evidence_first_conflicts_and_uncertain_stop_block_release"

    def _run_p01_failure_race(self, label, trigger_sql, patch_target, action, expected_conflict_kind):
        db_p, st_p, fk_p, cr_p, gr_p, r1_p = self.make_isolated_core(label)
        complete_p = self.stop_and_drain_for(cr_p, fk_p, gr_p)
        self.exec_sql(db_p, trigger_sql)
        in_write = Signal()
        saw_lock = Signal()
        lock_state = {}
        t1_err = {}
        t2_err = {}
        orig_fn = getattr(st_p, patch_target)

        def wrapped_write(*args, **kwargs):
            in_write.set()
            if not saw_lock.wait(10):
                raise TimeoutError("timed out waiting for t2 lock check")
            return orig_fn(*args, **kwargs)

        def t1():
            try:
                with patch.object(st_p, patch_target, side_effect=wrapped_write):
                    action(cr_p, fk_p, gr_p, r1_p, complete_p)
            except Exception as exc:
                t1_err["exc"] = exc

        def t2():
            try:
                lock_state["in_write_ok"] = in_write.wait(10)
                acq = cr_p._evidence_lock.acquire(blocking=False)
                lock_state["held"] = not acq
                if acq:
                    cr_p._evidence_lock.release()
            finally:
                saw_lock.set()
            try:
                cr_p.release(gr_p, f"dec-p01-{label}")
            except Exception as exc:
                t2_err["exc"] = exc

        th1, th2 = Thread(target=t1), Thread(target=t2)
        th1.start(); th2.start()
        th1.join(timeout=10); th2.join(timeout=10)
        self.assertFalse(th1.is_alive() or th2.is_alive())
        self.assertTrue(lock_state.get("in_write_ok"))
        self.assertTrue(lock_state.get("held"))
        self.assertIsInstance(t1_err.get("exc"), StoreUnavailable)
        self.assertIsInstance(t2_err.get("exc"), Denied)
        self.assertIn("needs reconciliation", str(t2_err["exc"]))
        self.assertEqual({}, cr_p._active_evidence)
        self.assertEqual(1, len(cr_p._unconfirmed_evidence))

        self.exec_sql(db_p, "DROP TRIGGER abort_ev")
        action(cr_p, fk_p, gr_p, r1_p, complete_p)
        self.assertEqual(set(), cr_p._unconfirmed_evidence)
        owner_p, intent_p, kinds_p = self.read_ro(db_p)
        self.assertEqual("RELEASE_PENDING", owner_p["state"])
        if expected_conflict_kind:
            self.assertEqual(1, intent_p["blocked"])
            self.assertIn(expected_conflict_kind, kinds_p)
            with self.assertRaises(Denied):
                cr_p.release(gr_p, f"dec-p01-after-{label}")
        else:
            cr_p.release(gr_p, f"dec-p01-after-{label}")
            self.assertEqual("RELEASED", self.read_ro(db_p)[0]["state"])

    def test_T05_p01_persistence_failure_blocks_concurrent_release_across_entries(self):
        # 1) reconcile_external StoreUnavailable + concurrent release + retry
        def act_reconcile(cr_p, fk_p, gr_p, r1_p, comp):
            obs = replace(comp, execution="RUNNING", stop=None, closed_and_drained=False)
            with patch.object(fk_p, "observe", return_value=obs):
                return cr_p.reconcile_external(gr_p)

        self._run_p01_failure_race(
            "p01-reconcile",
            "CREATE TRIGGER abort_ev BEFORE INSERT ON journal "
            "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 't05-rec'); END",
            "_observe",
            act_reconcile,
            "ACTIVE_AFTER_STOP_CONFLICT",
        )

        # 2) record_event StoreUnavailable + concurrent release + retry
        def act_event(cr_p, fk_p, gr_p, r1_p, comp):
            return cr_p.record_event(Event(gr_p, r1_p, "ev-t05", 6, "FAILED"))

        self._run_p01_failure_race(
            "p01-event",
            "CREATE TRIGGER abort_ev BEFORE INSERT ON journal "
            "WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, 't05-ev'); END",
            "_event",
            act_event,
            "CROSS_SOURCE_TERMINAL_CONFLICT",
        )

        # 3) cancel StoreUnavailable + concurrent release + exact retry
        def act_cancel(cr_p, fk_p, gr_p, r1_p, comp):
            return cr_p.cancel(gr_p)

        self._run_p01_failure_race(
            "p01-cancel",
            "CREATE TRIGGER abort_ev BEFORE INSERT ON journal "
            "WHEN NEW.kind='EXTERNAL_MATCHED' BEGIN SELECT RAISE(ABORT, 't05-cancel'); END",
            "_observe",
            act_cancel,
            None,
        )
        self.outcome = "p01_persistence_failure_blocks_release_across_entries"

    def test_T06_p02_release_check_and_sqlite_transaction_serialized(self):
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        in_release = Signal()
        allow_commit = Signal()
        trace = []
        trace_lock = Lock()
        orig_release = self.store._release
        orig_event = self.store._event
        orig_begin = self.core._begin_evidence
        begun = {}
        rel_out = {}
        rec_out = {}
        can_out = {}
        ev_out = {}
        lock_state = {}

        def log(step):
            with trace_lock:
                trace.append(step)

        def wrapped_release(g, dec_ref, *, fault=None):
            in_release.set()
            if not allow_commit.wait(10):
                raise TimeoutError("timed out waiting inside _release")
            res = orig_release(g, dec_ref, fault=fault)
            log("release_committed")
            return res

        def wrapped_event(ev):
            log("enter_store_event")
            return orig_event(ev)

        def wrapped_begin(g, *, require_current=True):
            begun[require_current] = begun.get(require_current, 0) + 1
            return orig_begin(g, require_current=require_current)

        def run_release():
            with patch.object(self.store, "_release", side_effect=wrapped_release):
                try:
                    self.core.release(self.grant, "dec-t06")
                    rel_out["ok"] = True
                except Exception as exc:
                    rel_out["exc"] = exc

        with patch.object(self.fake, "observe", wraps=self.fake.observe) as obs_spy, \
             patch.object(self.fake, "cancel", wraps=self.fake.cancel) as can_spy, \
             patch.object(self.core, "_begin_evidence", side_effect=wrapped_begin), \
             patch.object(self.store, "_event", side_effect=wrapped_event):
            th_rel = Thread(target=run_release)
            th_rel.start()
            self.assertTrue(in_release.wait(10))
            acq = self.core._evidence_lock.acquire(blocking=False)
            lock_state["held"] = not acq
            if acq:
                self.core._evidence_lock.release()

            th_rec = Thread(target=lambda: self._capture(lambda: self.core.record_event(Event(self.grant, self.run1, "ev-t06", 7, "FAILED")), ev_out))
            th_obs = Thread(target=lambda: self._capture(lambda: self.core.reconcile_external(self.grant), rec_out))
            th_can = Thread(target=lambda: self._capture(lambda: self.core.cancel(self.grant), can_out))
            th_rec.start(); th_obs.start(); th_can.start()
            try:
                # Yield briefly while all three threads contend for _evidence_lock inside _begin_evidence
                self.assertEqual(0, obs_spy.call_count)
                self.assertEqual(0, can_spy.call_count)
            finally:
                allow_commit.set()
            for th in (th_rel, th_rec, th_obs, th_can):
                th.join(timeout=10)
                self.assertFalse(th.is_alive())
            self.assertEqual(0, obs_spy.call_count)
            self.assertEqual(0, can_spy.call_count)

        self.assertTrue(lock_state.get("held"))
        self.assertTrue(rel_out.get("ok"))
        self.assertEqual("STALE", ev_out.get("val"))
        self.assertIsInstance(rec_out.get("exc"), Denied)
        self.assertIsInstance(can_out.get("exc"), Denied)
        self.assertLess(trace.index("release_committed"), trace.index("enter_store_event"))
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual("RELEASED", self.read_ro(self.path)[0]["state"])
        self.outcome = "p02_release_holds_evidence_lock_across_check_and_sqlite"

    @staticmethod
    def _capture(fn, box):
        try:
            box["val"] = fn()
        except Exception as exc:
            box["exc"] = exc

    def test_T07_commit_unknown_distinct_evidence_isolation_and_exact_retry(self):
        # Part A: Two distinct unconfirmed items on SAME grant — retrying one must NOT clear the other.
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        self.exec_sql(
            self.path,
            "CREATE TRIGGER abort_active BEFORE INSERT ON journal "
            "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 't07-abort-obs'); END",
        )
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        with patch.object(self.fake, "observe", return_value=running_obs):
            with self.assertRaises(StoreUnavailable):
                self.core.reconcile_external(self.grant)
        self.assertEqual(1, len(self.core._unconfirmed_evidence))
        self.exec_sql(self.path, "DROP TRIGGER abort_active")

        ev = Event(self.grant, self.run1, "ev-t07-ack-lost", 6, "FAILED")
        orig_event = self.store._event

        def commit_unknown_after_write(ev_arg):
            orig_event(ev_arg)
            raise CommitUnknown("t07 synthetic CommitUnknown after conflict persisted")

        with patch.object(self.store, "_event", side_effect=commit_unknown_after_write):
            with self.assertRaises(CommitUnknown):
                self.core.record_event(ev)
        self.assertEqual(2, len(self.core._unconfirmed_evidence))

        # Exact retry of item 1 (reconcile_external) clears ONLY (grant, running_obs).
        with patch.object(self.fake, "observe", return_value=running_obs):
            self.assertEqual("CONFLICT", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual(1, len(self.core._unconfirmed_evidence))
        self.assertEqual({(self.grant, ev)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-t07-partial-retry")

        # Exact retry of item 2 (record_event) clears (grant, ev); SQLite blocked=1 still blocks release.
        self.assertEqual("DUPLICATE", self.core.record_event(ev))
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "complete reconciled evidence"):
            self.core.release(self.grant, "dec-t07-after-both")
        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertEqual(1, intent["blocked"])
        self.assertIn("ACTIVE_AFTER_STOP_CONFLICT", kinds)
        self.assertIn("CROSS_SOURCE_TERMINAL_CONFLICT", kinds)

        # Part B: Clean STOP_CONFIRMED CommitUnknown blocks release until exact retry, then releases cleanly.
        db_b, st_b, fk_b, cr_b, gr_b, _ = self.make_isolated_core("clean-cu")
        cr_b.request_release(gr_b)
        cr_b.fence(gr_b)
        fk_b.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        orig_obs_b = st_b._observe

        def cu_obs(g, o):
            orig_obs_b(g, o)
            raise CommitUnknown("lost ack on clean stop")

        with patch.object(st_b, "_observe", side_effect=cu_obs):
            with self.assertRaises(CommitUnknown):
                cr_b.reconcile_external(gr_b)
        self.assertEqual(1, len(cr_b._unconfirmed_evidence))
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            cr_b.release(gr_b, "dec-t07-b-before")
        self.assertEqual("MATCHED", cr_b.reconcile_external(gr_b).outcome)
        self.assertEqual(set(), cr_b._unconfirmed_evidence)
        cr_b.release(gr_b, "dec-t07-b-after")
        self.assertEqual("RELEASED", self.read_ro(db_b)[0]["state"])
        self.outcome = "commit_unknown_isolation_exact_retry_and_db_block_verified"

    def test_T08_unified_lifecycle_all_four_entries_and_multi_inflight_tokens(self):
        # 1) Core.start: pause strictly AFTER FakeStarter.submit returns Observation, BEFORE _persist_evidence.
        sub_s = self.temp_root / "start-inflight"
        sub_s.mkdir()
        db_s = sub_s / "state.db"
        st_s = AtomicState.create(db_s, {"slot": 1})
        fk_s = self.track_fake(FakeStarter())
        cr_s = Core(st_s, fk_s)
        sd_s = fk_s.new_sender("engineer", "codex-mock")
        gr_s = cr_s.claim(self.intent, 0, self.checks)
        pm_s = cr_s.consume(gr_s, sd_s, self.checks)

        start_returned = Signal()
        allow_start_persist = Signal()
        orig_persist_s = cr_s._persist_evidence
        s_out = {}

        def wait_before_start_persist(gr, ev, wr):
            if gr == gr_s:
                start_returned.set()
                if not allow_start_persist.wait(10):
                    raise TimeoutError("timed out before start _persist_evidence")
            return orig_persist_s(gr, ev, wr)

        with patch.object(cr_s, "_persist_evidence", side_effect=wait_before_start_persist):
            th_s = Thread(target=lambda: s_out.__setitem__("inst", cr_s.start(pm_s, self.checks)))
            th_s.start()
            try:
                self.assertTrue(start_returned.wait(10))
                self.assertEqual(1, len(cr_s._active_evidence))
                with self.assertRaisesRegex(Denied, "in progress"):
                    cr_s.release(gr_s, "dec-t08-start-race")
            finally:
                allow_start_persist.set()
            th_s.join(timeout=10)
            self.assertFalse(th_s.is_alive())
        self.assertEqual("run-1", s_out["inst"])
        self.assertEqual({}, cr_s._active_evidence)

        # 2) Core.start raising StartUnknown cleans up _active_evidence & _evidence_lock, allowing subsequent recovery.
        sub_su = self.temp_root / "start-unknown"
        sub_su.mkdir()
        db_su = sub_su / "state.db"
        st_su = AtomicState.create(db_su, {"slot": 1})
        fk_su = self.track_fake(FakeStarter())
        fk_su.configure(self.intent.dispatch_id, mode="in_flight")
        cr_su = Core(st_su, fk_su)
        sd_su = fk_su.new_sender("engineer", "codex-mock")
        gr_su = cr_su.claim(self.intent, 0, self.checks)
        pm_su = cr_su.consume(gr_su, sd_su, self.checks)
        with self.assertRaises(StartUnknown):
            cr_su.start(pm_su, self.checks)
        self.assertEqual({}, cr_su._active_evidence)
        self.assertEqual(set(), cr_su._unconfirmed_evidence)
        cr_su.request_release(gr_su)
        cr_su.fence(gr_su)
        fk_su.drain(self.intent.dispatch_id, delivers=False)
        self.assertEqual("NOT_STARTED_CONFIRMED", cr_su.reconcile_external(gr_su).outcome)
        cr_su.release(gr_su, "dec-t08-su-release")
        self.assertEqual("RELEASED", self.read_ro(db_su)[0]["state"])

        # 3) Concurrent multi-token protection on SAME grant: reconcile_external token + cancel token simultaneously,
        # plus paused record_event coverage.
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        in_obs = Signal()
        rel_obs = Signal()
        in_cancel = Signal()
        rel_cancel = Signal()
        orig_obs = self.fake.observe
        orig_can = self.fake.cancel
        rec_box = {}
        can_box = {}

        def pause_obs(gr):
            in_obs.set()
            if not rel_obs.wait(10):
                raise TimeoutError("timed out inside pause_obs")
            return orig_obs(gr)

        def pause_cancel(gr):
            in_cancel.set()
            if not rel_cancel.wait(10):
                raise TimeoutError("timed out inside pause_cancel")
            return orig_can(gr)

        with patch.object(self.fake, "observe", side_effect=pause_obs), \
             patch.object(self.fake, "cancel", side_effect=pause_cancel):
            th_r = Thread(target=lambda: self._capture(lambda: self.core.reconcile_external(self.grant), rec_box))
            th_c = Thread(target=lambda: self._capture(lambda: self.core.cancel(self.grant), can_box))
            th_r.start(); th_c.start()
            try:
                self.assertTrue(in_obs.wait(10))
                self.assertTrue(in_cancel.wait(10))
                self.assertEqual(2, len(self.core._active_evidence))

                # Finish token 1 (reconcile_external) while token 2 (cancel) stays blocked inside fake.cancel -> release MUST still fail closed!
                rel_obs.set()
                th_r.join(timeout=10)
                self.assertFalse(th_r.is_alive())
                self.assertEqual("MATCHED", rec_box["val"].outcome)
                self.assertEqual(1, len(self.core._active_evidence))
                with self.assertRaisesRegex(Denied, "in progress"):
                    self.core.release(self.grant, "dec-t08-one-token-still-active")
            finally:
                rel_obs.set()
                rel_cancel.set()
            th_c.join(timeout=10)
            self.assertFalse(th_c.is_alive())
        self.assertEqual("MATCHED", can_box["val"].outcome)
        self.assertEqual({}, self.core._active_evidence)

        # 4) Verify record_event also registers/releases _active_evidence token before _persist_evidence.
        ev_in_persist = Signal()
        ev_allow = Signal()
        orig_persist_ev = self.core._persist_evidence
        ev = Event(self.grant, self.run1, "ev-t08-active", 5, "SUCCEEDED")
        ev_box = {}

        def pause_ev_persist(gr, item, wr):
            if item == ev:
                ev_in_persist.set()
                if not ev_allow.wait(10):
                    raise TimeoutError("timed out before event persist")
            return orig_persist_ev(gr, item, wr)

        with patch.object(self.core, "_persist_evidence", side_effect=pause_ev_persist):
            th_e = Thread(target=lambda: self._capture(lambda: self.core.record_event(ev), ev_box))
            th_e.start()
            try:
                self.assertTrue(ev_in_persist.wait(10))
                self.assertEqual(1, len(self.core._active_evidence))
                with self.assertRaisesRegex(Denied, "in progress"):
                    self.core.release(self.grant, "dec-t08-event-active")
            finally:
                ev_allow.set()
            th_e.join(timeout=10)
            self.assertFalse(th_e.is_alive())
        self.assertEqual("APPLIED", ev_box["val"])
        self.assertEqual({}, self.core._active_evidence)
        self.core.release(self.grant, "dec-t08-clean-end")
        self.outcome = "unified_four_entries_and_multi_token_isolation_verified"

    def test_T09_normal_release_and_successor_claim_start_completion_liveness(self):
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        self.core.release(self.grant, "dec-t09-1")

        intent2 = replace(self.intent, attempt=2, dispatch_id="dispatch-2")
        grant2 = self.core.claim(intent2, 1, self.checks)
        sender2 = self.fake.new_sender("engineer", "codex-mock")
        run2 = self.core.start(self.core.consume(grant2, sender2, self.checks), self.checks)
        self.expected_counts = (2, 2)
        self.assertEqual("run-2", run2)

        self.stop_and_drain_for(self.core, self.fake, grant2, dispatch_id="dispatch-2")
        self.core.release(grant2, "dec-t09-2")

        owner, intent_rec, kinds = self.read_ro(self.path, dispatch_id="dispatch-2")
        self.assertEqual("RELEASED", owner["state"])
        self.assertEqual(2, owner["version"])
        self.assertEqual("SUCCEEDED", intent_rec["execution"])
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.assertIn("RELEASED", kinds)
        self.outcome = "normal_release_and_successor_completion_liveness_clean"

    def test_T10_non_storage_exception_cleanup_and_recovery(self):
        self.stop_and_drain_for(self.core, self.fake, self.grant)

        # 1) ValueError inside FakeStarter.observe (worker thread)
        out_obs = {}
        with patch.object(self.fake, "observe", side_effect=ValueError("synthetic observe error")):
            th1 = Thread(target=lambda: self._capture(lambda: self.core.reconcile_external(self.grant), out_obs))
            th1.start(); th1.join(timeout=10)
            self.assertFalse(th1.is_alive())
        self.assertIsInstance(out_obs.get("exc"), ValueError)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)

        # 2) RuntimeError inside FakeStarter.cancel
        out_can = {}
        with patch.object(self.fake, "cancel", side_effect=RuntimeError("synthetic cancel error")):
            th2 = Thread(target=lambda: self._capture(lambda: self.core.cancel(self.grant), out_can))
            th2.start(); th2.join(timeout=10)
            self.assertFalse(th2.is_alive())
        self.assertIsInstance(out_can.get("exc"), RuntimeError)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)

        # 3) RuntimeError inside store._observe AFTER FakeStarter.observe returned a valid Observation
        out_sto = {}
        with patch.object(self.store, "_observe", side_effect=RuntimeError("non-storage internal bug")):
            th3 = Thread(target=lambda: self._capture(lambda: self.core.reconcile_external(self.grant), out_sto))
            th3.start(); th3.join(timeout=10)
            self.assertFalse(th3.is_alive())
        self.assertIsInstance(out_sto.get("exc"), RuntimeError)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(1, len(self.core._unconfirmed_evidence))
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-t10-while-unresolved")
        self.assertEqual("MATCHED", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual(set(), self.core._unconfirmed_evidence)

        # 4) Invalid Event in record_event
        with self.assertRaises(ValueError):
            self.core.record_event(Event(self.grant, self.run1, "ev-invalid", 0, "FAILED"))
        self.assertEqual({}, self.core._active_evidence)

        # Verify _evidence_lock is free and normal release succeeds
        acq = self.core._evidence_lock.acquire(blocking=False)
        self.assertTrue(acq)
        if acq:
            self.core._evidence_lock.release()
        self.core.release(self.grant, "dec-t10-recover")
        self.assertEqual("RELEASED", self.read_ro(self.path)[0]["state"])
        self.outcome = "non_storage_exceptions_cleaned_up_and_recovered"

    def test_T11_identity_isolation_restart_durability_and_cross_task_nonblocking(self):
        # Part A: In-flight and unconfirmed evidence on unrelated tasks must NOT block grant_b release.
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        intent_b = replace(self.intent, task=Task("project", "task-b"), dispatch_id="dispatch-b", pool="shared")
        grant_b = self.core.claim(intent_b, 0, self.checks)
        sender_b = self.fake.new_sender("engineer", "codex-mock")
        self.core.start(self.core.consume(grant_b, sender_b, self.checks), self.checks)
        self.stop_and_drain_for(self.core, self.fake, grant_b, dispatch_id="dispatch-b")
        self.expected_counts = (2, 2)

        in_obs_a = Signal()
        rel_obs_a = Signal()
        orig_obs = self.fake.observe
        a_box = {}

        def hold_a(gr):
            if gr == self.grant:
                in_obs_a.set()
                if not rel_obs_a.wait(10):
                    raise TimeoutError("timed out holding task A observe")
            return orig_obs(gr)

        with patch.object(self.fake, "observe", side_effect=hold_a):
            th_a = Thread(target=lambda: self._capture(lambda: self.core.reconcile_external(self.grant), a_box))
            th_a.start()
            try:
                self.assertTrue(in_obs_a.wait(10))
                self.assertEqual("MATCHED", self.core.reconcile_external(grant_b).outcome)
                self.core.release(grant_b, "dec-t11-task-b-ok")
                with self.assertRaisesRegex(Denied, "in progress"):
                    self.core.release(self.grant, "dec-t11-task-a-blocked")
            finally:
                rel_obs_a.set()
            th_a.join(timeout=10)
            self.assertFalse(th_a.is_alive())
        self.assertEqual("MATCHED", a_box["val"].outcome)
        self.assertEqual("RELEASED", self.read_ro(self.path, task_name="task-b", dispatch_id="dispatch-b")[0]["state"])

        # Part B: Release grant A, claim successor grant_a2, verify stale old-grant & wrong-instance events do not pollute grant_a2.
        self.core.release(self.grant, "dec-t11-task-a-ok")
        intent_a2 = replace(self.intent, attempt=2, dispatch_id="dispatch-a2")
        grant_a2 = self.core.claim(intent_a2, 1, self.checks)
        sender_a2 = self.fake.new_sender("engineer", "codex-mock")
        run2 = self.core.start(self.core.consume(grant_a2, sender_a2, self.checks), self.checks)
        self.expected_counts = (3, 3)

        self.assertEqual("STALE", self.core.record_event(Event(self.grant, self.run1, "ev-old-grant", 7, "FAILED")))
        self.assertEqual("STALE", self.core.record_event(Event(grant_a2, self.run1, "ev-wrong-inst", 8, "FAILED")))
        with patch.object(self.fake, "observe", wraps=self.fake.observe) as obs_spy:
            with self.assertRaises(Denied):
                self.core.reconcile_external(self.grant)
            self.assertEqual(0, obs_spy.call_count)

        self.stop_and_drain_for(self.core, self.fake, grant_a2, dispatch_id="dispatch-a2")
        self.core.release(grant_a2, "dec-t11-task-a2-ok")
        self.assertEqual("RELEASED", self.read_ro(self.path, dispatch_id="dispatch-a2")[0]["state"])

        # Part C: Persisted conflict survives fresh Core restart over same SQLite DB.
        db_c, _, fk_c, cr_c, gr_c, _ = self.make_isolated_core("restart-c")
        comp_c = self.stop_and_drain_for(cr_c, fk_c, gr_c)
        with patch.object(fk_c, "observe", return_value=replace(comp_c, execution="RUNNING", stop=None, closed_and_drained=False)):
            self.assertEqual("CONFLICT", cr_c.reconcile_external(gr_c).outcome)
        cr_restarted = Core(AtomicState(db_c), self.track_fake(FakeStarter()))
        with self.assertRaises(Denied):
            cr_restarted.release(gr_c, "dec-t11-after-restart")
        self.assert_no_successor(cr_restarted)
        self.outcome = "cross_task_isolation_identity_fence_and_restart_durability_verified"

    def test_T12_concurrent_barrier_lifecycle_ordering_no_deadlock(self):
        for i in range(6):
            db_p, st_p, fk_p, cr_p, gr_p, r1_p = self.make_isolated_core(f"barrier-{i}")
            complete_p = self.stop_and_drain_for(cr_p, fk_p, gr_p)
            inject_running = i % 2 == 0
            running_obs = replace(complete_p, execution="RUNNING", stop=None, closed_and_drained=False)

            gate = Barrier(5)
            trace = []
            trace_lock = Lock()
            errs = []
            rel_box = {}
            rec_box = {}
            orig_obs = fk_p.observe
            orig_rel = st_p._release

            def log(ev_name):
                with trace_lock:
                    trace.append(ev_name)

            def traced_obs(gr):
                log("observe_entered")
                if inject_running:
                    log("observe_returned_running")
                    return running_obs
                return orig_obs(gr)

            def traced_release(gr, dec_ref, *, fault=None):
                res = orig_rel(gr, dec_ref, fault=fault)
                log("release_committed")
                return res

            def run_op(name, fn):
                gate.wait(timeout=10)
                try:
                    val = fn()
                    return name, "OK", val
                except (Denied, ValueError) as exc:
                    return name, "DENIED", exc
                except Exception as exc:
                    with trace_lock:
                        errs.append((name, exc))
                    return name, "ERR", exc

            def op_reconcile():
                _, status, val = run_op("reconcile", lambda: cr_p.reconcile_external(gr_p))
                rec_box["status"] = status
                rec_box["val"] = val

            def op_release():
                status_tuple = run_op("release", lambda: cr_p.release(gr_p, f"dec-t12-{i}"))
                rel_box["status"] = status_tuple[1]

            def op_event():
                run_op("event", lambda: cr_p.record_event(Event(gr_p, r1_p, f"ev-t12-{i}", 6, "SUCCEEDED")))

            def op_cancel():
                run_op("cancel", lambda: cr_p.cancel(gr_p))

            def op_fence():
                run_op("fence", lambda: cr_p.fence(gr_p))

            with patch.object(fk_p, "observe", side_effect=traced_obs), \
                 patch.object(st_p, "_release", side_effect=traced_release):
                threads = [
                    Thread(target=op_reconcile),
                    Thread(target=op_release),
                    Thread(target=op_event),
                    Thread(target=op_cancel),
                    Thread(target=op_fence),
                ]
                for th in threads:
                    th.start()
                for th in threads:
                    th.join(timeout=10)
                    self.assertFalse(th.is_alive())

            self.assertEqual([], errs)
            self.assertEqual({}, cr_p._active_evidence)
            self.assertEqual(set(), cr_p._unconfirmed_evidence)
            owner_p, intent_p, kinds_p = self.read_ro(db_p)

            if rel_box.get("status") == "OK":
                self.assertEqual("RELEASED", owner_p["state"])
                self.assertEqual(0, intent_p["blocked"])
                self.assertIn("release_committed", trace)
                if inject_running:
                    self.assertNotIn("observe_returned_running", trace)
                    self.assertEqual("DENIED", rec_box.get("status"))
            else:
                self.assertEqual("RELEASE_PENDING", owner_p["state"])
                self.assertEqual("DENIED", rel_box.get("status"))
                # Recover sequentially cleanly if not blocked (or confirm blocked if running won)
                if intent_p["blocked"]:
                    self.assertIn("ACTIVE_AFTER_STOP_CONFLICT", kinds_p)
                    self.assert_no_successor(cr_p)
                else:
                    self.assertEqual("MATCHED", cr_p.reconcile_external(gr_p).outcome)
                    cr_p.release(gr_p, f"dec-t12-seq-{i}")
                    self.assertEqual("RELEASED", self.read_ro(db_p)[0]["state"])
            self.assertEqual((1, 1), fk_p.counts())
        self.outcome = "concurrent_barrier_lifecycle_ordering_and_liveness_verified"


if __name__ == "__main__":
    unittest.main(verbosity=2)
