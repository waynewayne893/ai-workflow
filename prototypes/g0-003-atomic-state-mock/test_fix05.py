"""Deterministic exception-safe evidence disposition and lifecycle tests for FIX05 (EXECUTOR SELF-TEST)."""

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


class Fix05Tests(unittest.TestCase):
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

    def make_isolated_core(self, name, capacities=None, *, launch=True):
        sub = self.temp_root / name
        sub.mkdir()
        db_p = sub / "state.db"
        st = AtomicState.create(db_p, capacities or {"slot": 1, "shared": 2})
        fk = self.track_fake(FakeStarter())
        cr = Core(st, fk)
        sd = fk.new_sender("engineer", "codex-mock")
        gr = cr.claim(self.intent, 0, self.checks)
        r1 = cr.start(cr.consume(gr, sd, self.checks), self.checks) if launch else None
        return db_p, st, fk, cr, gr, sd, r1

    def stop_and_drain_for(self, cr, fk, gr, dispatch_id="dispatch-1", execution="SUCCEEDED", children_stopped=True):
        cr.request_release(gr)
        cr.fence(gr)
        fk.finish(dispatch_id, execution=execution, children_stopped=children_stopped)
        obs = cr.reconcile_external(gr)
        self.assertEqual("STOP_CONFIRMED", obs.stop)
        self.assertTrue(obs.closed_and_drained)
        return obs

    def setUp(self):
        temp = TemporaryDirectory(prefix="wf5-fix05-")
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
        print("FIX05_CASE " + json.dumps(row, sort_keys=True), flush=True)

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

    @staticmethod
    def _capture(fn, box):
        try:
            box["val"] = fn()
        except Exception as exc:
            box["exc"] = exc

    def _inject_block_runtime_error(self, store, expected_kind):
        orig_block = store._block
        staged = []

        def failing_block(db, dispatch_id, kind, detail=""):
            orig_block(db, dispatch_id, kind, detail)
            staged.append(kind)
            raise RuntimeError(f"synthetic processing error after staging {kind}")

        return patch.object(store, "_block", side_effect=failing_block), staged

    def test_F05_01_reconcile_processing_exception(self):
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        blk_patch, staged = self._inject_block_runtime_error(self.store, "ACTIVE_AFTER_STOP_CONFLICT")

        with patch.object(self.fake, "observe", return_value=running_obs), blk_patch:
            with self.assertRaisesRegex(RuntimeError, "ACTIVE_AFTER_STOP_CONFLICT"):
                self.core.reconcile_external(self.grant)

        self.assertEqual(["ACTIVE_AFTER_STOP_CONFLICT"], staged)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual({(self.grant, running_obs)}, self.core._unconfirmed_evidence)
        acq = self.core._evidence_lock.acquire(blocking=False)
        self.assertTrue(acq)
        if acq:
            self.core._evidence_lock.release()

        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertEqual(0, intent["blocked"])
        self.assertNotIn("ACTIVE_AFTER_STOP_CONFLICT", kinds)

        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-01")
        self.assert_no_successor()
        self.assertEqual("RELEASE_PENDING", self.read_ro(self.path)[0]["state"])
        self.outcome = "reconcile_processing_exception_preserved_unresolved_and_blocked_release"

    def test_F05_02_cancel_processing_exception(self):
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        blk_patch, staged = self._inject_block_runtime_error(self.store, "ACTIVE_AFTER_STOP_CONFLICT")

        with patch.object(self.fake, "observe", return_value=running_obs), blk_patch:
            with self.assertRaisesRegex(RuntimeError, "ACTIVE_AFTER_STOP_CONFLICT"):
                self.core.cancel(self.grant)

        self.assertEqual(["ACTIVE_AFTER_STOP_CONFLICT"], staged)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual({(self.grant, running_obs)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-02")
        self.assert_no_successor()
        self.assertEqual((1, 1), self.fake.counts())
        self.outcome = "cancel_processing_exception_preserved_unresolved_and_blocked_release"

    def test_F05_03_event_processing_exception(self):
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        ev = Event(self.grant, self.run1, "ev-f05-03", 6, "FAILED")
        blk_patch, staged = self._inject_block_runtime_error(self.store, "CROSS_SOURCE_TERMINAL_CONFLICT")

        with blk_patch:
            with self.assertRaisesRegex(RuntimeError, "CROSS_SOURCE_TERMINAL_CONFLICT"):
                self.core.record_event(ev)

        self.assertEqual(["CROSS_SOURCE_TERMINAL_CONFLICT"], staged)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual({(self.grant, ev)}, self.core._unconfirmed_evidence)
        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertEqual(0, intent["blocked"])
        self.assertNotIn("CROSS_SOURCE_TERMINAL_CONFLICT", kinds)

        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-03")
        self.assert_no_successor()
        self.assertEqual((1, 1), self.fake.counts())
        self.outcome = "event_processing_exception_preserved_unresolved_and_blocked_release"

    def test_F05_04_before_acquisition_control(self):
        # 1) ValueError in FakeStarter.observe before Observation returned -> clean release allowed
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        with patch.object(self.fake, "observe", side_effect=ValueError("pre-acquisition observe failure")):
            with self.assertRaises(ValueError):
                self.core.reconcile_external(self.grant)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.core.release(self.grant, "dec-f05-04-obs")
        self.assertEqual("RELEASED", self.read_ro(self.path)[0]["state"])

        # 2) RuntimeError in FakeStarter.cancel before observation -> clean release allowed
        db_b, _, fk_b, cr_b, gr_b, _, _ = self.make_isolated_core("pre-cancel")
        self.stop_and_drain_for(cr_b, fk_b, gr_b)
        with patch.object(fk_b, "cancel", side_effect=RuntimeError("pre-acquisition cancel failure")):
            with self.assertRaises(RuntimeError):
                cr_b.cancel(gr_b)
        self.assertEqual({}, cr_b._active_evidence)
        self.assertEqual(set(), cr_b._unconfirmed_evidence)
        cr_b.release(gr_b, "dec-f05-04-cancel")
        self.assertEqual("RELEASED", self.read_ro(db_b)[0]["state"])

        # 3) Denied in _begin_evidence after release -> zero fake reads, zero unresolved
        with patch.object(fk_b, "observe", wraps=fk_b.observe) as spy:
            with self.assertRaises(Denied):
                cr_b.reconcile_external(gr_b)
            self.assertEqual(0, spy.call_count)
        self.assertEqual(set(), cr_b._unconfirmed_evidence)

        # 4) Invalid Event before _begin_evidence -> zero unresolved, clean release allowed
        db_c, _, fk_c, cr_c, gr_c, _, r1_c = self.make_isolated_core("pre-event")
        self.stop_and_drain_for(cr_c, fk_c, gr_c)
        with self.assertRaises(ValueError):
            cr_c.record_event(Event(gr_c, r1_c, "bad-ev", 0, "FAILED"))
        self.assertEqual({}, cr_c._active_evidence)
        self.assertEqual(set(), cr_c._unconfirmed_evidence)
        cr_c.release(gr_c, "dec-f05-04-event")
        self.assertEqual("RELEASED", self.read_ro(db_c)[0]["state"])
        self.outcome = "before_acquisition_exceptions_cleanly_disposed_and_release_allowed"

    def test_F05_05_acquired_evidence_interrupted_before_persistence(self):
        # Interrupt strictly AFTER evidence acquisition and BEFORE Core._persist_evidence runs across all 4 entries.
        # 1) reconcile_external
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        with patch.object(self.fake, "observe", return_value=running_obs), \
             patch.object(self.core, "_persist_evidence", side_effect=RuntimeError("interrupted before _persist")):
            with self.assertRaisesRegex(RuntimeError, "interrupted before _persist"):
                self.core.reconcile_external(self.grant)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual({(self.grant, running_obs)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-05-rec")
        self.assert_no_successor()

        # 2) cancel
        db_b, _, fk_b, cr_b, gr_b, _, _ = self.make_isolated_core("pre-persist-cancel")
        comp_b = self.stop_and_drain_for(cr_b, fk_b, gr_b)
        run_b = replace(comp_b, execution="RUNNING", stop=None, closed_and_drained=False)
        with patch.object(fk_b, "observe", return_value=run_b), \
             patch.object(cr_b, "_persist_evidence", side_effect=RuntimeError("interrupted before cancel _persist")):
            with self.assertRaises(RuntimeError):
                cr_b.cancel(gr_b)
        self.assertEqual({(gr_b, run_b)}, cr_b._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            cr_b.release(gr_b, "dec-f05-05-can")

        # 3) record_event
        db_c, _, fk_c, cr_c, gr_c, _, r1_c = self.make_isolated_core("pre-persist-event")
        self.stop_and_drain_for(cr_c, fk_c, gr_c)
        ev_c = Event(gr_c, r1_c, "ev-f05-05", 6, "FAILED")
        with patch.object(cr_c, "_persist_evidence", side_effect=RuntimeError("interrupted before event _persist")):
            with self.assertRaises(RuntimeError):
                cr_c.record_event(ev_c)
        self.assertEqual({(gr_c, ev_c)}, cr_c._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            cr_c.release(gr_c, "dec-f05-05-ev")

        # 4) start (post-submit Observation acquired before _persist_evidence)
        db_d, _, fk_d, cr_d, gr_d, sd_d, _ = self.make_isolated_core("pre-persist-start", launch=False)
        pm_d = cr_d.consume(gr_d, sd_d, self.checks)
        with patch.object(cr_d, "_persist_evidence", side_effect=RuntimeError("interrupted before start _persist")):
            with self.assertRaises(RuntimeError):
                cr_d.start(pm_d, self.checks)
        self.assertEqual({}, cr_d._active_evidence)
        self.assertEqual(1, len(cr_d._unconfirmed_evidence))
        unres_grant, unres_obs = next(iter(cr_d._unconfirmed_evidence))
        self.assertEqual(gr_d, unres_grant)
        self.assertEqual("MATCHED", unres_obs.outcome)
        self.assertEqual("run-1", unres_obs.instance)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            cr_d.release(gr_d, "dec-f05-05-start")
        self.outcome = "acquired_evidence_interrupted_before_persist_protected_across_all_entries"

    def test_F05_06_exact_recovery_after_processing_failure(self):
        # Verify clean observation CANNOT clear unresolved conflict, while exact retry persists blocked=1 & clears memory key.
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        blk_patch, _ = self._inject_block_runtime_error(self.store, "ACTIVE_AFTER_STOP_CONFLICT")
        with patch.object(self.fake, "observe", return_value=running_obs), blk_patch:
            with self.assertRaises(RuntimeError):
                self.core.reconcile_external(self.grant)
        self.assertEqual(1, len(self.core._unconfirmed_evidence))

        # Subsequent clean STOP_CONFIRMED observation cannot wash away prior unresolved RUNNING evidence.
        self.assertEqual("MATCHED", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual({(self.grant, running_obs)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-06-clean-attempt")

        # Exact retry persists ACTIVE_AFTER_STOP_CONFLICT, clears memory key, and SQLite blocked=1 keeps blocking.
        with patch.object(self.fake, "observe", return_value=running_obs):
            self.assertEqual("CONFLICT", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "complete reconciled evidence"):
            self.core.release(self.grant, "dec-f05-06-after-exact")
        self.assertEqual(1, self.read_ro(self.path)[1]["blocked"])
        self.assert_no_successor()

        # Also check cancel and record_event exact recovery paths.
        db_b, st_b, fk_b, cr_b, gr_b, _, r1_b = self.make_isolated_core("rec-cancel-ev")
        comp_b = self.stop_and_drain_for(cr_b, fk_b, gr_b)
        run_b = replace(comp_b, execution="RUNNING", stop=None, closed_and_drained=False)
        b_patch, _ = self._inject_block_runtime_error(st_b, "ACTIVE_AFTER_STOP_CONFLICT")
        with patch.object(fk_b, "observe", return_value=run_b), b_patch:
            with self.assertRaises(RuntimeError):
                cr_b.cancel(gr_b)
        self.assertEqual({(gr_b, run_b)}, cr_b._unconfirmed_evidence)
        with patch.object(fk_b, "observe", return_value=run_b):
            self.assertEqual("CONFLICT", cr_b.cancel(gr_b).outcome)
        self.assertEqual(set(), cr_b._unconfirmed_evidence)
        self.assertEqual(1, self.read_ro(db_b)[1]["blocked"])

        ev_b = Event(gr_b, r1_b, "ev-f05-06", 6, "FAILED")
        e_patch, _ = self._inject_block_runtime_error(st_b, "CROSS_SOURCE_TERMINAL_CONFLICT")
        with e_patch:
            with self.assertRaises(RuntimeError):
                cr_b.record_event(ev_b)
        self.assertEqual({(gr_b, ev_b)}, cr_b._unconfirmed_evidence)
        self.assertEqual("CONFLICT", cr_b.record_event(ev_b))
        self.assertEqual(set(), cr_b._unconfirmed_evidence)
        with self.assertRaises(Denied):
            cr_b.release(gr_b, "dec-f05-06-ev-after")
        self.outcome = "exact_recovery_persisted_conflict_and_ignored_clean_washout"

    def test_F05_07_clean_recovery_and_liveness(self):
        # Clean STOP_CONFIRMED observation fails with RuntimeError -> blocks until exact retry -> releases & launches successor.
        self.core.request_release(self.grant)
        self.core.fence(self.grant)
        self.fake.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        with patch.object(self.store, "_observe", side_effect=RuntimeError("transient clean observe bug")):
            with self.assertRaises(RuntimeError):
                self.core.reconcile_external(self.grant)
        self.assertEqual(1, len(self.core._unconfirmed_evidence))
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-07-before")

        self.assertEqual("MATCHED", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual(set(), self.core._unconfirmed_evidence)

        # Clean SUCCEEDED event also fails with RuntimeError -> blocks until exact retry -> releases cleanly.
        ev = Event(self.grant, self.run1, "ev-f05-07-clean", 6, "SUCCEEDED")
        with patch.object(self.store, "_event", side_effect=RuntimeError("transient clean event bug")):
            with self.assertRaises(RuntimeError):
                self.core.record_event(ev)
        self.assertEqual({(self.grant, ev)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-07-ev-before")

        self.assertEqual("APPLIED", self.core.record_event(ev))
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.core.release(self.grant, "dec-f05-07-1")

        # Successor task claims, starts, finishes, reconciles, and releases cleanly.
        intent2 = replace(self.intent, attempt=2, dispatch_id="dispatch-2")
        grant2 = self.core.claim(intent2, 1, self.checks)
        sender2 = self.fake.new_sender("engineer", "codex-mock")
        self.core.start(self.core.consume(grant2, sender2, self.checks), self.checks)
        self.expected_counts = (2, 2)
        self.stop_and_drain_for(self.core, self.fake, grant2, dispatch_id="dispatch-2")
        self.core.release(grant2, "dec-f05-07-2")
        self.assertEqual("RELEASED", self.read_ro(self.path, dispatch_id="dispatch-2")[0]["state"])
        self.outcome = "clean_processing_failure_recovered_and_successor_completed"

    def test_F05_08_multiple_evidence_isolation(self):
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        running_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        ev1 = Event(self.grant, self.run1, "ev-f05-08-a", 6, "FAILED")
        ev2 = Event(self.grant, self.run1, "ev-f05-08-b", 7, "CANCELLED")

        p1, _ = self._inject_block_runtime_error(self.store, "ACTIVE_AFTER_STOP_CONFLICT")
        with patch.object(self.fake, "observe", return_value=running_obs), p1:
            with self.assertRaises(RuntimeError):
                self.core.reconcile_external(self.grant)
        p2, _ = self._inject_block_runtime_error(self.store, "CROSS_SOURCE_TERMINAL_CONFLICT")
        with p2:
            with self.assertRaises(RuntimeError):
                self.core.record_event(ev1)
        self.exec_sql(
            self.path,
            "CREATE TRIGGER abort_ev2 BEFORE INSERT ON journal "
            "WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' AND NEW.detail LIKE '%ev-f05-08-b%' "
            "BEGIN SELECT RAISE(ABORT, 'f05-08-db'); END",
        )
        with self.assertRaises(StoreUnavailable):
            self.core.record_event(ev2)

        self.assertEqual(3, len(self.core._unconfirmed_evidence))

        # Recover #1 -> #2 and #3 remain protected
        with patch.object(self.fake, "observe", return_value=running_obs):
            self.assertEqual("CONFLICT", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual({(self.grant, ev1), (self.grant, ev2)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-08-after-1")

        # Recover #2 -> #3 remains protected
        self.assertEqual("CONFLICT", self.core.record_event(ev1))
        self.assertEqual({(self.grant, ev2)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-08-after-2")

        # Drop trigger and recover #3 -> memory clears, SQLite blocked=1 still blocks release
        self.exec_sql(self.path, "DROP TRIGGER abort_ev2")
        self.assertEqual("CONFLICT", self.core.record_event(ev2))
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "complete reconciled evidence"):
            self.core.release(self.grant, "dec-f05-08-after-3")
        self.assertEqual(1, self.read_ro(self.path)[1]["blocked"])
        self.outcome = "three_distinct_unresolved_evidence_keys_isolated_and_recovered"

    def test_F05_09_commit_unknown_and_post_commit_exception_preservation(self):
        self.stop_and_drain_for(self.core, self.fake, self.grant)

        # 1) Conflict already written in SQLite, then CommitUnknown
        ev_cu = Event(self.grant, self.run1, "ev-f05-09-cu", 6, "FAILED")
        orig_ev = self.store._event

        def cu_after_commit(ev_arg):
            res = orig_ev(ev_arg)
            self.assertEqual("CONFLICT", res)
            raise CommitUnknown("lost commit ack")

        with patch.object(self.store, "_event", side_effect=cu_after_commit):
            with self.assertRaises(CommitUnknown):
                self.core.record_event(ev_cu)
        self.assertEqual({(self.grant, ev_cu)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-09-1")
        self.assertEqual("DUPLICATE", self.core.record_event(ev_cu))
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "complete reconciled evidence"):
            self.core.release(self.grant, "dec-f05-09-1-after")

        # 2) Conflict already written in SQLite, then RuntimeError before _event returns (unknown to caller)
        ev_rt = Event(self.grant, self.run1, "ev-f05-09-rt", 7, "CANCELLED")

        def rt_after_commit(ev_arg):
            orig_ev(ev_arg)
            raise RuntimeError("post-commit wrapper failure before caller acknowledgement")

        with patch.object(self.store, "_event", side_effect=rt_after_commit):
            with self.assertRaises(RuntimeError):
                self.core.record_event(ev_rt)
        self.assertEqual({(self.grant, ev_rt)}, self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(self.grant, "dec-f05-09-2")
        self.assertEqual("DUPLICATE", self.core.record_event(ev_rt))
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        with self.assertRaisesRegex(Denied, "complete reconciled evidence"):
            self.core.release(self.grant, "dec-f05-09-2-after")

        # 3) Clean stop proof CommitUnknown -> blocks until exact retry -> releases cleanly
        db_b, st_b, fk_b, cr_b, gr_b, _, _ = self.make_isolated_core("clean-cu")
        cr_b.request_release(gr_b)
        cr_b.fence(gr_b)
        fk_b.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        orig_obs_b = st_b._observe

        def cu_obs(g, o):
            orig_obs_b(g, o)
            raise CommitUnknown("lost clean commit ack")

        with patch.object(st_b, "_observe", side_effect=cu_obs):
            with self.assertRaises(CommitUnknown):
                cr_b.reconcile_external(gr_b)
        self.assertEqual(1, len(cr_b._unconfirmed_evidence))
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            cr_b.release(gr_b, "dec-f05-09-3")
        self.assertEqual("MATCHED", cr_b.reconcile_external(gr_b).outcome)
        self.assertEqual(set(), cr_b._unconfirmed_evidence)
        cr_b.release(gr_b, "dec-f05-09-3-after")
        self.assertEqual("RELEASED", self.read_ro(db_b)[0]["state"])
        self.outcome = "commit_unknown_and_post_commit_exceptions_reconciled_without_assumption"

    def test_F05_10_deterministic_handoff_no_gap_window(self):
        for label, mode in [("store_unavail", "trigger"), ("block_runtime", "block"), ("pre_persist", "pre")]:
            db_p, st_p, fk_p, cr_p, gr_p, _, _ = self.make_isolated_core(f"handoff-{label}")
            comp_p = self.stop_and_drain_for(cr_p, fk_p, gr_p)
            running_p = replace(comp_p, execution="RUNNING", stop=None, closed_and_drained=False)
            if mode == "trigger":
                self.exec_sql(
                    db_p,
                    "CREATE TRIGGER abort_ho BEFORE INSERT ON journal "
                    "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'ho-trig'); END",
                )

            at_end_evidence = Signal()
            allow_end_evidence = Signal()
            release_ready = Signal()
            orig_end = cr_p._end_evidence
            orig_persist = cr_p._persist_evidence
            orig_block = st_p._block
            w_out = {}
            r_out = {}

            def paused_end(token, *, unresolved=None):
                at_end_evidence.set()
                if not allow_end_evidence.wait(10):
                    raise TimeoutError("timed out pausing at _end_evidence boundary")
                return orig_end(token, unresolved=unresolved)

            def failing_block(db, did, kind, detail=""):
                orig_block(db, did, kind, detail)
                raise RuntimeError("block fail at handoff")

            def failing_persist(gr, ev, wr):
                raise RuntimeError("pre-persist fail at handoff")

            def worker():
                try:
                    with patch.object(fk_p, "observe", return_value=running_p), \
                         patch.object(cr_p, "_end_evidence", side_effect=paused_end):
                        if mode == "block":
                            with patch.object(st_p, "_block", side_effect=failing_block):
                                cr_p.reconcile_external(gr_p)
                        elif mode == "pre":
                            with patch.object(cr_p, "_persist_evidence", side_effect=failing_persist):
                                cr_p.reconcile_external(gr_p)
                        else:
                            cr_p.reconcile_external(gr_p)
                except Exception as exc:
                    w_out["exc"] = exc

            def releaser():
                if not release_ready.wait(10):
                    return
                try:
                    cr_p.release(gr_p, f"dec-ho-{label}")
                    r_out["status"] = "RETURNED"
                except Exception as exc:
                    r_out["status"] = type(exc).__name__
                    r_out["detail"] = str(exc)

            th_w = Thread(target=worker)
            th_r = Thread(target=releaser)
            th_w.start(); th_r.start()
            try:
                self.assertTrue(at_end_evidence.wait(10))
                # Before _end_evidence enters _evidence_lock, token STILL protects grant!
                self.assertEqual(1, len(cr_p._active_evidence))
                with self.assertRaisesRegex(Denied, "in progress|needs reconciliation"):
                    cr_p.release(gr_p, f"dec-ho-while-active-{label}")
                release_ready.set()
            finally:
                allow_end_evidence.set()
                release_ready.set()
            th_w.join(timeout=10); th_r.join(timeout=10)
            self.assertFalse(th_w.is_alive() or th_r.is_alive())
            self.assertEqual("Denied", r_out.get("status"), f"mode={mode} unexpected release: {r_out}")
            self.assertIn(type(w_out.get("exc")).__name__, ("StoreUnavailable", "RuntimeError"))
            self.assertEqual({}, cr_p._active_evidence)
            self.assertEqual({(gr_p, running_p)}, cr_p._unconfirmed_evidence)
            self.assertEqual("RELEASE_PENDING", self.read_ro(db_p)[0]["state"])
        self.outcome = "atomic_handoff_zero_gap_verified_across_all_failure_modes"

    def test_F05_11_start_entry_paths_and_valid_release_first(self):
        # 1) Pre-acquisition StartUnknown (in_flight) leaves _unconfirmed_evidence empty; drain+reconcile+release succeeds.
        db_a, st_a, fk_a, cr_a, gr_a, sd_a, _ = self.make_isolated_core("start-inflight", launch=False)
        fk_a.configure(self.intent.dispatch_id, mode="in_flight")
        pm_a = cr_a.consume(gr_a, sd_a, self.checks)
        with self.assertRaises(StartUnknown):
            cr_a.start(pm_a, self.checks)
        self.assertEqual({}, cr_a._active_evidence)
        self.assertEqual(set(), cr_a._unconfirmed_evidence)
        cr_a.request_release(gr_a)
        cr_a.fence(gr_a)
        fk_a.drain(self.intent.dispatch_id, delivers=False)
        self.assertEqual("NOT_STARTED_CONFIRMED", cr_a.reconcile_external(gr_a).outcome)
        cr_a.release(gr_a, "dec-f05-11-a")
        self.assertEqual("RELEASED", self.read_ro(db_a)[0]["state"])

        # 2) before_submit hook fenced/released -> Denied without polluting _unconfirmed_evidence
        db_b, _, fk_b, cr_b, gr_b, sd_b, _ = self.make_isolated_core("start-before-hook", launch=False)
        pm_b = cr_b.consume(gr_b, sd_b, self.checks)

        def hook_fences():
            cr_b.request_release(gr_b)
            cr_b.fence(gr_b)
            self.assertEqual("NOT_STARTED_CONFIRMED", cr_b.reconcile_external(gr_b).outcome)
            cr_b.release(gr_b, "dec-f05-11-b-release-first")

        with self.assertRaises(Denied):
            cr_b.start(pm_b, self.checks, before_submit=hook_fences)
        self.assertEqual({}, cr_b._active_evidence)
        self.assertEqual(set(), cr_b._unconfirmed_evidence)
        self.assertEqual((1, 0), fk_b.counts())

        # 3) Post-submit RuntimeError in store._observe preserves acquired Observation -> exact reconcile recovers
        db_c, st_c, fk_c, cr_c, gr_c, sd_c, _ = self.make_isolated_core("start-post-submit-err", launch=False)
        pm_c = cr_c.consume(gr_c, sd_c, self.checks)
        with patch.object(st_c, "_observe", side_effect=RuntimeError("start post-submit observe error")):
            with self.assertRaises(RuntimeError):
                cr_c.start(pm_c, self.checks)
        self.assertEqual({}, cr_c._active_evidence)
        self.assertEqual(1, len(cr_c._unconfirmed_evidence))
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            cr_c.release(gr_c, "dec-f05-11-c-while-unresolved")
        self.assertEqual("MATCHED", cr_c.reconcile_external(gr_c).outcome)
        self.assertEqual(set(), cr_c._unconfirmed_evidence)
        self.stop_and_drain_for(cr_c, fk_c, gr_c)
        cr_c.release(gr_c, "dec-f05-11-c-clean")
        self.assertEqual("RELEASED", self.read_ro(db_c)[0]["state"])

        # 4) Committed RUN_BINDING_CONFLICT in start (persisted=False -> StartUnknown) does NOT leave _unconfirmed_evidence
        db_d, st_d, fk_d, cr_d, gr_d, sd_d, _ = self.make_isolated_core("start-conflict-disposed", launch=False)
        pm_d = cr_d.consume(gr_d, sd_d, self.checks)
        orig_obs_d = st_d._observe

        def force_binding_conflict(gr_arg, obs_arg):
            self.assertTrue(orig_obs_d(gr_arg, replace(obs_arg, sender="forged-sender")) is False)
            return False

        with patch.object(st_d, "_observe", side_effect=force_binding_conflict):
            with self.assertRaisesRegex(StartUnknown, "conflicts with the persisted binding"):
                cr_d.start(pm_d, self.checks)
        self.assertEqual({}, cr_d._active_evidence)
        self.assertEqual(set(), cr_d._unconfirmed_evidence)
        self.assertEqual(1, self.read_ro(db_d)[1]["blocked"])
        with self.assertRaises(Denied):
            cr_d.release(gr_d, "dec-f05-11-d-blocked")

        # 5) Valid release-first on main self.core + successor
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        self.core.release(self.grant, "dec-f05-11-main-1")
        with patch.object(self.fake, "observe", wraps=self.fake.observe) as obs_spy, \
             patch.object(self.fake, "cancel", wraps=self.fake.cancel) as can_spy:
            with self.assertRaises(Denied):
                self.core.reconcile_external(self.grant)
            with self.assertRaises(Denied):
                self.core.cancel(self.grant)
            self.assertEqual(0, obs_spy.call_count)
            self.assertEqual(0, can_spy.call_count)
        intent2 = replace(self.intent, attempt=2, dispatch_id="dispatch-2")
        grant2 = self.core.claim(intent2, 1, self.checks)
        sender2 = self.fake.new_sender("engineer", "codex-mock")
        self.core.start(self.core.consume(grant2, sender2, self.checks), self.checks)
        self.expected_counts = (2, 2)
        self.stop_and_drain_for(self.core, self.fake, grant2, dispatch_id="dispatch-2")
        self.core.release(grant2, "dec-f05-11-main-2")
        self.outcome = "start_entry_all_paths_and_release_first_verified"

    def test_F05_12_historical_wrong_instance_cross_task_and_multi_token_isolation(self):
        # Part A: Cross-task isolation (grant_A unresolved + active token does NOT block grant_B release)
        self.stop_and_drain_for(self.core, self.fake, self.grant)
        intent_b = replace(self.intent, task=Task("project", "task-b"), dispatch_id="dispatch-b", pool="shared")
        grant_b = self.core.claim(intent_b, 0, self.checks)
        sender_b = self.fake.new_sender("engineer", "codex-mock")
        self.core.start(self.core.consume(grant_b, sender_b, self.checks), self.checks)
        self.stop_and_drain_for(self.core, self.fake, grant_b, dispatch_id="dispatch-b")
        self.expected_counts = (2, 2)

        with patch.object(self.store, "_observe", side_effect=RuntimeError("task A unresolved failure")):
            with self.assertRaises(RuntimeError):
                self.core.reconcile_external(self.grant)
        self.assertEqual(1, len(self.core._unconfirmed_evidence))

        in_obs_a = Signal()
        rel_obs_a = Signal()
        orig_obs = self.fake.observe
        box_a = {}

        def hold_a(gr):
            if gr == self.grant:
                in_obs_a.set()
                if not rel_obs_a.wait(10):
                    raise TimeoutError("timed out in grant_A hold")
            return orig_obs(gr)

        with patch.object(self.fake, "observe", side_effect=hold_a):
            th_a = Thread(target=lambda: self._capture(lambda: self.core.reconcile_external(self.grant), box_a))
            th_a.start()
            try:
                self.assertTrue(in_obs_a.wait(10))
                self.assertEqual("MATCHED", self.core.reconcile_external(grant_b).outcome)
                self.core.release(grant_b, "dec-f05-12-task-b")
                self.assertEqual("RELEASED", self.read_ro(self.path, task_name="task-b", dispatch_id="dispatch-b")[0]["state"])
                with self.assertRaises(Denied):
                    self.core.release(self.grant, "dec-f05-12-task-a")
            finally:
                rel_obs_a.set()
            th_a.join(timeout=10)
            self.assertFalse(th_a.is_alive())
        # Retry of clean MATCHED clears its key cleanly, then release(self.grant) -> RELEASED.
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.core.release(self.grant, "dec-f05-12-task-a-done")

        # Part B: Stale old grant & wrong-instance event failure recovery via STALE proving inapplicability
        intent2 = replace(self.intent, attempt=2, dispatch_id="dispatch-a2")
        grant2 = self.core.claim(intent2, 1, self.checks)
        sender2 = self.fake.new_sender("engineer", "codex-mock")
        self.core.start(self.core.consume(grant2, sender2, self.checks), self.checks)
        self.expected_counts = (3, 3)
        self.stop_and_drain_for(self.core, self.fake, grant2, dispatch_id="dispatch-a2")

        stale_old = Event(self.grant, self.run1, "ev-stale-old-grant", 9, "FAILED")
        with patch.object(self.store, "_event", side_effect=RuntimeError("stale old grant failure")):
            with self.assertRaises(RuntimeError):
                self.core.record_event(stale_old)
        # Old grant unresolved entry MUST NOT block grant2 release! Wait first check wrong-instance on grant2:
        wrong_inst = Event(grant2, self.run1, "ev-wrong-inst", 9, "FAILED")
        with patch.object(self.store, "_event", side_effect=RuntimeError("wrong instance failure")):
            with self.assertRaises(RuntimeError):
                self.core.record_event(wrong_inst)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            self.core.release(grant2, "dec-f05-12-g2-blocked")
        # Retrying wrong_inst proves STALE_INSTANCE ("STALE"), clearing grant2 unresolved entry while old grant stays isolated:
        self.assertEqual("STALE", self.core.record_event(wrong_inst))
        self.core.release(grant2, "dec-f05-12-g2-released")
        self.assertEqual("RELEASED", self.read_ro(self.path, dispatch_id="dispatch-a2")[0]["state"])
        # Retrying stale_old clears old key too:
        self.assertEqual("STALE", self.core.record_event(stale_old))
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.outcome = "historical_wrong_instance_cross_task_and_multi_token_isolated"

    def test_F05_13_completed_disposition_cleanup(self):
        complete = self.stop_and_drain_for(self.core, self.fake, self.grant)
        ev1 = Event(self.grant, self.run1, "ev-f05-13-ok", 6, "SUCCEEDED")
        self.assertEqual("APPLIED", self.core.record_event(ev1))
        self.assertEqual("DUPLICATE", self.core.record_event(ev1))
        self.assertEqual("IGNORED", self.core.record_event(Event(self.grant, self.run1, "ev-f05-13-old", 2, "RUNNING")))
        self.assertEqual("MATCHED", self.core.reconcile_external(self.grant).outcome)
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        self.core.release(self.grant, "dec-f05-13-clean")
        self.assertEqual("STALE", self.core.record_event(Event(self.grant, self.run1, "ev-f05-13-stale", 8, "FAILED")))
        self.assertEqual({}, self.core._active_evidence)
        self.assertEqual(set(), self.core._unconfirmed_evidence)
        acq = self.core._evidence_lock.acquire(blocking=False)
        self.assertTrue(acq)
        if acq:
            self.core._evidence_lock.release()
        self.assertEqual("RELEASED", self.read_ro(self.path)[0]["state"])
        self.outcome = "completed_dispositions_clean_and_nonblocking"

    def test_F05_14_concurrent_mixed_exception_and_release_barrier(self):
        for i in range(6):
            db_p, st_p, fk_p, cr_p, gr_p, _, r1_p = self.make_isolated_core(f"stress-{i}")
            comp_p = self.stop_and_drain_for(cr_p, fk_p, gr_p)
            running_p = replace(comp_p, execution="RUNNING", stop=None, closed_and_drained=False)
            fail_block = (i % 2 == 0)

            gate = Barrier(5)
            trace = []
            trace_lock = Lock()
            errs = []
            outcomes = {}
            orig_obs = fk_p.observe
            orig_rel = st_p._release
            orig_blk = st_p._block

            def log(step):
                with trace_lock:
                    trace.append(step)

            def traced_obs(gr):
                log("observe_returned_running")
                return running_p

            def traced_rel(gr, dec_ref, *, fault=None):
                res = orig_rel(gr, dec_ref, fault=fault)
                log("release_committed")
                return res

            def maybe_fail_block(db, did, kind, detail=""):
                orig_blk(db, did, kind, detail)
                if fail_block:
                    log(f"block_raised_{kind}")
                    raise RuntimeError(f"barrier block fault on {kind}")

            def run_op(name, fn):
                gate.wait(timeout=10)
                try:
                    val = fn()
                    outcomes[name] = ("OK", val)
                except (Denied, RuntimeError, ValueError) as exc:
                    outcomes[name] = ("ERR", type(exc).__name__)
                except Exception as exc:
                    with trace_lock:
                        errs.append((name, exc))

            with patch.object(fk_p, "observe", side_effect=traced_obs), \
                 patch.object(st_p, "_release", side_effect=traced_rel), \
                 patch.object(st_p, "_block", side_effect=maybe_fail_block):
                threads = [
                    Thread(target=run_op, args=("reconcile", lambda: cr_p.reconcile_external(gr_p))),
                    Thread(target=run_op, args=("cancel", lambda: cr_p.cancel(gr_p))),
                    Thread(target=run_op, args=("event", lambda: cr_p.record_event(Event(gr_p, r1_p, f"ev-f05-14-{i}", 6, "FAILED")))),
                    Thread(target=run_op, args=("fence", lambda: cr_p.fence(gr_p))),
                    Thread(target=run_op, args=("release", lambda: cr_p.release(gr_p, f"dec-f05-14-{i}"))),
                ]
                for th in threads:
                    th.start()
                for th in threads:
                    th.join(timeout=10)
                    self.assertFalse(th.is_alive())

            self.assertEqual([], errs)
            self.assertEqual({}, cr_p._active_evidence)
            owner_p, intent_p, kinds_p = self.read_ro(db_p)
            if outcomes.get("release") == ("OK", None):
                # Only legal when release won BEFORE any active/event entered protected region
                self.assertEqual("RELEASED", owner_p["state"])
                self.assertEqual(0, intent_p["blocked"])
                self.assertNotIn("observe_returned_running", trace)
                self.assertEqual(set(), cr_p._unconfirmed_evidence)
            else:
                self.assertEqual("RELEASE_PENDING", owner_p["state"])
                self.assertEqual("Denied", outcomes["release"][1])
                self.assert_no_successor(cr_p)
                if fail_block:
                    # Either unconfirmed entries hold release or no unconfirmed was needed if release denied in-flight before retry
                    self.assertNotIn("RELEASED", kinds_p)
                else:
                    self.assertEqual(1, intent_p["blocked"])
            self.assertEqual((1, 1), fk_p.counts())
        self.outcome = "concurrent_mixed_exception_and_release_barrier_zero_leak"


if __name__ == "__main__":
    unittest.main(verbosity=2)
