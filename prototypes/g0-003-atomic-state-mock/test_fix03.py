"""Deterministic same-Core concurrency tests for FIX03 (maintained in FIX04 · EXECUTOR SELF-TEST)."""

from dataclasses import replace
import json
from pathlib import Path
import sqlite3
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Event as Signal, Lock, Thread
import unittest
from unittest.mock import patch

from atomic_state import AtomicState, CommitUnknown, Denied, Event, Intent, StoreUnavailable, Task
from mock import Checks, Core, FakeStarter


class Fix03Tests(unittest.TestCase):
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

    def setUp(self):
        temp = TemporaryDirectory(prefix="wf5-fix03-")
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
        print("FIX03_CASE " + json.dumps(row, sort_keys=True), flush=True)

    def stop_and_drain(self, execution="SUCCEEDED", children_stopped=True):
        self.core.request_release(self.grant)
        self.core.fence(self.grant)
        self.fake.finish(self.intent.dispatch_id, execution=execution, children_stopped=children_stopped)
        obs = self.core.reconcile_external(self.grant)
        self.assertEqual("STOP_CONFIRMED", obs.stop)
        self.assertTrue(obs.closed_and_drained)
        return obs

    @staticmethod
    def exec_sql(db_path: Path, sql: str):
        conn = sqlite3.connect(str(db_path))
        try:
            conn.execute(sql)
            conn.commit()
        finally:
            conn.close()

    @staticmethod
    def read_ro(db_path: Path):
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            owner = dict(conn.execute("SELECT * FROM ownership WHERE project='project' AND task='task'").fetchone())
            intent = dict(conn.execute("SELECT * FROM intent WHERE dispatch_id='dispatch-1'").fetchone())
            journal_kinds = [r["kind"] for r in conn.execute("SELECT kind FROM journal ORDER BY sequence")]
            return owner, intent, journal_kinds
        finally:
            conn.close()

    def assert_no_successor(self, core=None):
        target = core or self.core
        with self.assertRaises(Denied):
            target.claim(replace(self.intent, dispatch_id="dispatch-2", attempt=2), 1, self.checks)

    def test_F03_01_p01_concurrent_active_after_stop_failure_blocks_release(self):
        complete = self.stop_and_drain()
        self.exec_sql(
            self.path,
            "CREATE TRIGGER abort_active BEFORE INSERT ON journal "
            "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'f03-abort-active'); END",
        )
        active_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        in_write = Signal()
        saw_lock = Signal()
        orig_observe = self.store._observe
        t1_err = {}
        t2_err = {}
        lock_observed_held = {}

        def wrapped_observe(grant, obs):
            in_write.set()
            if not saw_lock.wait(10):
                raise TimeoutError("timed out waiting for t2 lock check")
            return orig_observe(grant, obs)

        def t1():
            with patch.object(self.fake, "observe", return_value=active_obs), \
                 patch.object(self.store, "_observe", side_effect=wrapped_observe):
                try:
                    self.core.reconcile_external(self.grant)
                except Exception as exc:
                    t1_err["exc"] = exc

        def t2():
            try:
                lock_observed_held["in_write_ok"] = in_write.wait(10)
                acquired = self.core._evidence_lock.acquire(blocking=False)
                lock_observed_held["held"] = not acquired
                if acquired:
                    self.core._evidence_lock.release()
            finally:
                saw_lock.set()
            try:
                self.core.release(self.grant, "dec-f03-01")
            except Exception as exc:
                t2_err["exc"] = exc

        th1, th2 = Thread(target=t1), Thread(target=t2)
        th1.start(); th2.start()
        th1.join(timeout=10); th2.join(timeout=10)
        self.assertFalse(th1.is_alive() or th2.is_alive())
        self.assertTrue(lock_observed_held.get("in_write_ok"))
        self.assertTrue(lock_observed_held.get("held"))
        self.assertIsInstance(t1_err.get("exc"), StoreUnavailable)
        self.assertIsInstance(t2_err.get("exc"), Denied)
        self.assertIn("needs reconciliation", str(t2_err["exc"]))
        self.assertEqual(1, len(self.core._unconfirmed_evidence))

        owner, intent, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertNotIn("RELEASED", kinds)
        self.assertEqual(0, intent["blocked"])
        self.assert_no_successor()

        self.exec_sql(self.path, "DROP TRIGGER abort_active")
        with patch.object(self.fake, "observe", return_value=active_obs):
            obs = self.core.reconcile_external(self.grant)
        self.assertEqual("CONFLICT", obs.outcome)
        self.assertEqual(0, len(self.core._unconfirmed_evidence))
        with self.assertRaises(Denied):
            self.core.release(self.grant, "dec-f03-01-after-retry")
        self.outcome = "active_after_stop_failure_blocked_concurrent_release"

    def test_F03_02_p01_concurrent_terminal_event_failure_blocks_release(self):
        self.stop_and_drain()
        self.exec_sql(
            self.path,
            "CREATE TRIGGER abort_terminal BEFORE INSERT ON journal "
            "WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, 'f03-abort-terminal'); END",
        )
        ev = Event(self.grant, self.run1, "ev-fail-f03-02", 6, "FAILED")
        in_write = Signal()
        saw_lock = Signal()
        orig_event = self.store._event
        t1_err = {}
        t2_err = {}
        lock_observed_held = {}

        def wrapped_event(event):
            in_write.set()
            if not saw_lock.wait(10):
                raise TimeoutError("timed out waiting for t2 lock check")
            return orig_event(event)

        def t1():
            with patch.object(self.store, "_event", side_effect=wrapped_event):
                try:
                    self.core.record_event(ev)
                except Exception as exc:
                    t1_err["exc"] = exc

        def t2():
            try:
                lock_observed_held["in_write_ok"] = in_write.wait(10)
                acquired = self.core._evidence_lock.acquire(blocking=False)
                lock_observed_held["held"] = not acquired
                if acquired:
                    self.core._evidence_lock.release()
            finally:
                saw_lock.set()
            try:
                self.core.release(self.grant, "dec-f03-02")
            except Exception as exc:
                t2_err["exc"] = exc

        th1, th2 = Thread(target=t1), Thread(target=t2)
        th1.start(); th2.start()
        th1.join(timeout=10); th2.join(timeout=10)
        self.assertFalse(th1.is_alive() or th2.is_alive())
        self.assertTrue(lock_observed_held.get("in_write_ok"))
        self.assertTrue(lock_observed_held.get("held"))
        self.assertIsInstance(t1_err.get("exc"), StoreUnavailable)
        self.assertIsInstance(t2_err.get("exc"), Denied)
        self.assertIn("needs reconciliation", str(t2_err["exc"]))
        self.assertEqual(1, len(self.core._unconfirmed_evidence))

        owner, _, kinds = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner["state"])
        self.assertNotIn("RELEASED", kinds)
        self.assert_no_successor()

        self.exec_sql(self.path, "DROP TRIGGER abort_terminal")
        self.assertEqual("CONFLICT", self.core.record_event(ev))
        self.assertEqual(0, len(self.core._unconfirmed_evidence))
        with self.assertRaises(Denied):
            self.core.release(self.grant, "dec-f03-02-after-retry")
        self.outcome = "terminal_event_failure_blocked_concurrent_release"

    def test_F03_03_p02_order_a_concurrent_reconcile_retry_prevents_stale_release(self):
        # Part A: Distinguish observation acquisition vs processing start — release inside _release holds _evidence_lock
        # so concurrent reconcile_external blocks at _begin_evidence BEFORE FakeStarter.observe ever executes.
        complete = self.stop_and_drain()
        self.exec_sql(
            self.path,
            "CREATE TRIGGER abort_active BEFORE INSERT ON journal "
            "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'f03-p02-a-active'); END",
        )
        active_obs = replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
        in_state_release = Signal()
        t1_at_begin = Signal()
        allow_release_commit = Signal()
        trace = []
        lock_held_in_release = {}
        t1_out = {}
        t2_out = {}
        orig_release = self.store._release
        orig_observe = self.store._observe
        orig_begin = self.core._begin_evidence

        def wrapped_release(g, dec_ref, *, fault=None):
            in_state_release.set()
            if not allow_release_commit.wait(10):
                raise TimeoutError("timed out waiting to commit release")
            res = orig_release(g, dec_ref, fault=fault)
            trace.append("t2_release_committed")
            return res

        def wrapped_begin(g, *, require_current=True):
            trace.append("t1_enter_begin_evidence")
            t1_at_begin.set()
            return orig_begin(g, require_current=require_current)

        def wrapped_store_observe(g, obs):
            trace.append("t1_enter_store_observe")
            return orig_observe(g, obs)

        def t2():
            with patch.object(self.store, "_release", side_effect=wrapped_release):
                try:
                    self.core.release(self.grant, "dec-f03-03-order-a")
                    t2_out["ok"] = True
                except Exception as exc:
                    t2_out["ok"] = False
                    t2_out["exc"] = exc

        with patch.object(self.fake, "observe", return_value=active_obs) as obs_spy, \
             patch.object(self.core, "_begin_evidence", side_effect=wrapped_begin), \
             patch.object(self.store, "_observe", side_effect=wrapped_store_observe):
            def t1():
                try:
                    t1_out["obs"] = self.core.reconcile_external(self.grant)
                except Exception as exc:
                    trace.append("t1_reconcile_denied")
                    t1_out["exc"] = exc

            th2 = Thread(target=t2)
            th2.start()
            self.assertTrue(in_state_release.wait(10), "timed out waiting for t2 inside state._release")
            acq = self.core._evidence_lock.acquire(blocking=False)
            lock_held_in_release["held"] = not acq
            if acq:
                self.core._evidence_lock.release()
            th1 = Thread(target=t1)
            th1.start()
            try:
                self.assertTrue(t1_at_begin.wait(10), "timed out waiting for t1 to enter _begin_evidence")
            finally:
                allow_release_commit.set()
            th2.join(timeout=10); th1.join(timeout=10)
            self.assertFalse(th1.is_alive() or th2.is_alive())
            self.assertEqual(0, obs_spy.call_count)
        self.assertTrue(lock_held_in_release.get("held"), "Core.release did not hold _evidence_lock over state._release")
        self.assertTrue(t2_out.get("ok"), f"release failed unexpectedly: {t2_out}")
        self.assertIsInstance(t1_out.get("exc"), Denied)
        self.assertNotIsInstance(t1_out.get("exc"), StoreUnavailable)
        self.assertEqual(0, len(self.core._unconfirmed_evidence))
        self.assertEqual(0, len(self.core._active_evidence))
        self.assertEqual("RELEASED", self.read_ro(self.path)[0]["state"])
        self.assertLess(trace.index("t2_release_committed"), trace.index("t1_reconcile_denied"))
        self.assertNotIn("t1_enter_store_observe", trace)

        # Part B: Concurrent reconcile retry holds _evidence_lock across SQLite commit, blocking concurrent release.
        sub = self.temp_root / "retry-partb"
        sub.mkdir()
        db_b = sub / "state.db"
        store_b = AtomicState.create(db_b, {"slot": 1, "shared": 2})
        fake_b = self.track_fake(FakeStarter())
        core_b = Core(store_b, fake_b)
        sender_b = fake_b.new_sender("engineer", "codex-mock")
        grant_b = core_b.claim(self.intent, 0, self.checks)
        core_b.start(core_b.consume(grant_b, sender_b, self.checks), self.checks)
        core_b.request_release(grant_b)
        core_b.fence(grant_b)
        fake_b.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        complete_b = core_b.reconcile_external(grant_b)
        self.exec_sql(
            db_b,
            "CREATE TRIGGER abort_active_b BEFORE INSERT ON journal "
            "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'f03-p02-b-active'); END",
        )
        active_b = replace(complete_b, execution="RUNNING", stop=None, closed_and_drained=False)
        with patch.object(fake_b, "observe", return_value=active_b):
            with self.assertRaises(StoreUnavailable):
                core_b.reconcile_external(grant_b)
        self.assertEqual(1, len(core_b._unconfirmed_evidence))
        self.exec_sql(db_b, "DROP TRIGGER abort_active_b")

        in_retry_write = Signal()
        saw_lock = Signal()
        orig_obs_b = store_b._observe
        b_t1_out = {}
        b_t2_out = {}
        lock_held_for_retry = {}

        def wrapped_obs_b(g, obs):
            in_retry_write.set()
            if not saw_lock.wait(10):
                raise TimeoutError("timed out waiting for t2 lock check")
            return orig_obs_b(g, obs)

        def b_t1():
            with patch.object(fake_b, "observe", return_value=active_b), \
                 patch.object(store_b, "_observe", side_effect=wrapped_obs_b):
                b_t1_out["obs"] = core_b.reconcile_external(grant_b)

        def b_t2():
            try:
                lock_held_for_retry["in_write_ok"] = in_retry_write.wait(10)
                acquired = core_b._evidence_lock.acquire(blocking=False)
                lock_held_for_retry["held"] = not acquired
                if acquired:
                    core_b._evidence_lock.release()
            finally:
                saw_lock.set()
            try:
                core_b.release(grant_b, "dec-f03-03-partb")
            except Exception as exc:
                b_t2_out["exc"] = exc

        b_th1, b_th2 = Thread(target=b_t1), Thread(target=b_t2)
        b_th1.start(); b_th2.start()
        b_th1.join(timeout=10); b_th2.join(timeout=10)
        self.assertFalse(b_th1.is_alive() or b_th2.is_alive())
        self.assertTrue(lock_held_for_retry.get("in_write_ok"))
        self.assertTrue(lock_held_for_retry.get("held"))
        self.assertEqual("CONFLICT", b_t1_out["obs"].outcome)
        self.assertIsInstance(b_t2_out.get("exc"), Denied)
        self.assertEqual(0, len(core_b._unconfirmed_evidence))

        owner_b, intent_b, kinds_b = self.read_ro(db_b)
        self.assertEqual("RELEASE_PENDING", owner_b["state"])
        self.assertEqual(1, intent_b["blocked"])
        self.assertIn("ACTIVE_AFTER_STOP_CONFLICT", kinds_b)
        self.assertNotIn("RELEASED", kinds_b)
        self.assert_no_successor(core_b)
        self.outcome = "order_a_reconcile_release_and_retry_serialized"

    def test_F03_04_p02_order_a_concurrent_event_retry_prevents_stale_release(self):
        # Part A: Primary AGY2-P02 Order A guard — Core.release holds _evidence_lock across state._release vs record_event.
        self.stop_and_drain()
        self.exec_sql(
            self.path,
            "CREATE TRIGGER abort_terminal BEFORE INSERT ON journal "
            "WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, 'f03-p02-a-term'); END",
        )
        ev = Event(self.grant, self.run1, "ev-fail-f03-04", 6, "FAILED")
        in_state_release = Signal()
        t1_probed = Signal()
        trace = []
        lock_held_in_release = {}
        t1_out = {}
        t2_out = {}
        orig_release = self.store._release
        orig_event = self.store._event

        def wrapped_release(g, dec_ref, *, fault=None):
            in_state_release.set()
            if not t1_probed.wait(10):
                raise TimeoutError("timed out waiting for t1 lock probe")
            res = orig_release(g, dec_ref, fault=fault)
            trace.append("t2_release_committed")
            return res

        def wrapped_store_event(event):
            trace.append("t1_enter_store_event")
            return orig_event(event)

        def t2():
            with patch.object(self.store, "_release", side_effect=wrapped_release):
                try:
                    self.core.release(self.grant, "dec-f03-04-order-a")
                    t2_out["ok"] = True
                except Exception as exc:
                    t2_out["ok"] = False
                    t2_out["exc"] = exc

        def t1():
            try:
                lock_held_in_release["in_release_ok"] = in_state_release.wait(10)
                acq = self.core._evidence_lock.acquire(blocking=False)
                lock_held_in_release["held"] = not acq
                if acq:
                    self.core._evidence_lock.release()
            finally:
                t1_probed.set()
            with patch.object(self.store, "_event", side_effect=wrapped_store_event):
                try:
                    t1_out["res"] = self.core.record_event(ev)
                except Exception as exc:
                    t1_out["exc"] = exc

        th2, th1 = Thread(target=t2), Thread(target=t1)
        th2.start(); th1.start()
        th2.join(timeout=10); th1.join(timeout=10)
        self.assertFalse(th1.is_alive() or th2.is_alive())
        self.assertTrue(lock_held_in_release.get("in_release_ok"))
        self.assertTrue(lock_held_in_release.get("held"), "Core.release did not hold _evidence_lock over state._release")
        self.assertTrue(t2_out.get("ok"), f"release failed unexpectedly: {t2_out}")
        self.assertEqual("STALE", t1_out.get("res"))
        self.assertNotIn("exc", t1_out)
        self.assertEqual(0, len(self.core._unconfirmed_evidence))
        self.assertEqual("RELEASED", self.read_ro(self.path)[0]["state"])
        self.assertIn("t2_release_committed", trace)
        self.assertIn("t1_enter_store_event", trace)
        self.assertLess(trace.index("t2_release_committed"), trace.index("t1_enter_store_event"))

        # Part B: Concurrent event retry holds _evidence_lock across SQLite commit, blocking concurrent release.
        sub = self.temp_root / "retry-partb"
        sub.mkdir()
        db_b = sub / "state.db"
        store_b = AtomicState.create(db_b, {"slot": 1, "shared": 2})
        fake_b = self.track_fake(FakeStarter())
        core_b = Core(store_b, fake_b)
        sender_b = fake_b.new_sender("engineer", "codex-mock")
        grant_b = core_b.claim(self.intent, 0, self.checks)
        run1_b = core_b.start(core_b.consume(grant_b, sender_b, self.checks), self.checks)
        core_b.request_release(grant_b)
        core_b.fence(grant_b)
        fake_b.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        core_b.reconcile_external(grant_b)
        self.exec_sql(
            db_b,
            "CREATE TRIGGER abort_terminal_b BEFORE INSERT ON journal "
            "WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT, 'f03-p02-b-term'); END",
        )
        ev_b = Event(grant_b, run1_b, "ev-fail-f03-04-b", 6, "FAILED")
        with self.assertRaises(StoreUnavailable):
            core_b.record_event(ev_b)
        self.assertEqual(1, len(core_b._unconfirmed_evidence))
        self.exec_sql(db_b, "DROP TRIGGER abort_terminal_b")

        in_retry_write = Signal()
        saw_lock = Signal()
        orig_event_b = store_b._event
        b_t1_out = {}
        b_t2_out = {}
        lock_held_for_retry = {}

        def wrapped_event_b(event):
            in_retry_write.set()
            if not saw_lock.wait(10):
                raise TimeoutError("timed out waiting for t2 lock check")
            return orig_event_b(event)

        def b_t1():
            with patch.object(store_b, "_event", side_effect=wrapped_event_b):
                b_t1_out["res"] = core_b.record_event(ev_b)

        def b_t2():
            try:
                lock_held_for_retry["in_write_ok"] = in_retry_write.wait(10)
                acquired = core_b._evidence_lock.acquire(blocking=False)
                lock_held_for_retry["held"] = not acquired
                if acquired:
                    core_b._evidence_lock.release()
            finally:
                saw_lock.set()
            try:
                core_b.release(grant_b, "dec-f03-04-partb")
            except Exception as exc:
                b_t2_out["exc"] = exc

        b_th1, b_th2 = Thread(target=b_t1), Thread(target=b_t2)
        b_th1.start(); b_th2.start()
        b_th1.join(timeout=10); b_th2.join(timeout=10)
        self.assertFalse(b_th1.is_alive() or b_th2.is_alive())
        self.assertTrue(lock_held_for_retry.get("in_write_ok"))
        self.assertTrue(lock_held_for_retry.get("held"))
        self.assertEqual("CONFLICT", b_t1_out["res"])
        self.assertIsInstance(b_t2_out.get("exc"), Denied)
        self.assertEqual(0, len(core_b._unconfirmed_evidence))

        owner_b, intent_b, kinds_b = self.read_ro(db_b)
        self.assertEqual("RELEASE_PENDING", owner_b["state"])
        self.assertEqual(1, intent_b["blocked"])
        self.assertIn("CROSS_SOURCE_TERMINAL_CONFLICT", kinds_b)
        self.assertNotIn("RELEASED", kinds_b)
        self.assert_no_successor(core_b)
        self.outcome = "order_a_event_release_and_retry_serialized"

    def test_F03_05_commit_unknown_on_evidence_blocks_concurrent_release_and_recovers(self):
        # Part A: CommitUnknown after SQLite conflict write blocks concurrent release; retry clears lock key while DB stays blocked.
        self.stop_and_drain()
        ev = Event(self.grant, self.run1, "ev-ack-lost-f03-05", 6, "FAILED")
        in_write = Signal()
        saw_lock = Signal()
        orig_event = self.store._event
        t1_err = {}
        t2_err = {}
        lock_held = {}

        def commit_unknown_event(event):
            in_write.set()
            if not saw_lock.wait(10):
                raise TimeoutError("timed out waiting for t2 lock check")
            orig_event(event)
            raise CommitUnknown("synthetic lost commit ack after conflict persisted")

        def t1():
            with patch.object(self.store, "_event", side_effect=commit_unknown_event):
                try:
                    self.core.record_event(ev)
                except Exception as exc:
                    t1_err["exc"] = exc

        def t2():
            try:
                lock_held["in_write_ok"] = in_write.wait(10)
                acquired = self.core._evidence_lock.acquire(blocking=False)
                lock_held["held"] = not acquired
                if acquired:
                    self.core._evidence_lock.release()
            finally:
                saw_lock.set()
            try:
                self.core.release(self.grant, "dec-f03-05a")
            except Exception as exc:
                t2_err["exc"] = exc

        th1, th2 = Thread(target=t1), Thread(target=t2)
        th1.start(); th2.start()
        th1.join(timeout=10); th2.join(timeout=10)
        self.assertFalse(th1.is_alive() or th2.is_alive())
        self.assertTrue(lock_held.get("in_write_ok"))
        self.assertTrue(lock_held.get("held"))
        self.assertIsInstance(t1_err.get("exc"), CommitUnknown)
        self.assertIsInstance(t2_err.get("exc"), Denied)
        self.assertIn("needs reconciliation", str(t2_err["exc"]))
        self.assertEqual(1, len(self.core._unconfirmed_evidence))

        self.assertEqual("DUPLICATE", self.core.record_event(ev))
        self.assertEqual(0, len(self.core._unconfirmed_evidence))
        with self.assertRaisesRegex(Denied, "complete reconciled evidence"):
            self.core.release(self.grant, "dec-f03-05a-retry")
        owner_a, intent_a, kinds_a = self.read_ro(self.path)
        self.assertEqual("RELEASE_PENDING", owner_a["state"])
        self.assertEqual(1, intent_a["blocked"])
        self.assertIn("CROSS_SOURCE_TERMINAL_CONFLICT", kinds_a)

        # Part B: Clean STOP_CONFIRMED reconcile raising CommitUnknown blocks release until retried, then releases cleanly.
        sub_dir = self.temp_root / "partb"
        sub_dir.mkdir()
        db_b = sub_dir / "state.db"
        store_b = AtomicState.create(db_b, {"slot": 1})
        fake_b = self.track_fake(FakeStarter())
        core_b = Core(store_b, fake_b)
        sender_b = fake_b.new_sender("engineer", "codex-mock")
        grant_b = core_b.claim(self.intent, 0, self.checks)
        core_b.start(core_b.consume(grant_b, sender_b, self.checks), self.checks)
        core_b.request_release(grant_b)
        core_b.fence(grant_b)
        fake_b.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)

        orig_obs_b = store_b._observe
        def commit_unknown_obs(g, o):
            orig_obs_b(g, o)
            raise CommitUnknown("lost ack on clean stop proof")

        with patch.object(store_b, "_observe", side_effect=commit_unknown_obs):
            with self.assertRaises(CommitUnknown):
                core_b.reconcile_external(grant_b)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            core_b.release(grant_b, "dec-f03-05b-before-retry")
        obs_b = core_b.reconcile_external(grant_b)
        self.assertEqual("MATCHED", obs_b.outcome)
        core_b.release(grant_b, "dec-f03-05b-after-retry")
        owner_b, _, _ = self.read_ro(db_b)
        self.assertEqual("RELEASED", owner_b["state"])
        self.outcome = "commit_unknown_blocks_until_reconciled"

    def test_F03_06_multi_thread_barrier_stress_evidence_vs_release(self):
        # 6 counterevidence barrier races + 4 clean stop retry barrier races with explicit operation ordering traces.
        for i in range(6):
            sub = self.temp_root / f"stress-conflict-{i}"
            sub.mkdir()
            db_p = sub / "state.db"
            st = AtomicState.create(db_p, {"slot": 1})
            fk = self.track_fake(FakeStarter())
            cr = Core(st, fk)
            sd = fk.new_sender("engineer", "codex-mock")
            g = cr.claim(self.intent, 0, self.checks)
            r = cr.start(cr.consume(g, sd, self.checks), self.checks)
            cr.request_release(g)
            cr.fence(g)
            fk.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
            complete = cr.reconcile_external(g)

            if i % 2 == 0:
                self.exec_sql(
                    db_p,
                    "CREATE TRIGGER abort_st BEFORE INSERT ON journal "
                    "WHEN NEW.kind IN ('ACTIVE_AFTER_STOP_CONFLICT','CROSS_SOURCE_TERMINAL_CONFLICT') "
                    "BEGIN SELECT RAISE(ABORT, 'stress-abort'); END",
                )

            gate = Barrier(2)
            trace = []
            trace_lock = Lock()
            t1_res = {}
            t2_res = {}
            orig_fk_observe = fk.observe
            orig_st_event = st._event
            orig_st_release = st._release

            def log_step(step):
                with trace_lock:
                    trace.append(step)

            def traced_fk_observe(gr):
                log_step("t1_observe_called")
                if i % 3 == 0:
                    return replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)
                return orig_fk_observe(gr)

            def traced_st_event(ev_arg):
                log_step("t1_enter_store_event")
                return orig_st_event(ev_arg)

            def traced_st_release(gr, dec_ref, *, fault=None):
                res = orig_st_release(gr, dec_ref, fault=fault)
                log_step("t2_release_committed")
                return res

            def worker_ev(idx=i, cr_l=cr, fk_l=fk, st_l=st, g_l=g, r_l=r):
                gate.wait(timeout=10)
                try:
                    if idx % 3 == 0:
                        with patch.object(fk_l, "observe", side_effect=traced_fk_observe):
                            t1_res["val"] = cr_l.reconcile_external(g_l).outcome
                    else:
                        with patch.object(st_l, "_event", side_effect=traced_st_event):
                            t1_res["val"] = cr_l.record_event(Event(g_l, r_l, f"ev-st-{idx}", 6, "FAILED"))
                    t1_res["ok"] = True
                except Exception as exc:
                    t1_res["ok"] = False
                    t1_res["exc"] = exc

            def worker_rel(idx=i, cr_l=cr, st_l=st, g_l=g):
                gate.wait(timeout=10)
                try:
                    with patch.object(st_l, "_release", side_effect=traced_st_release):
                        cr_l.release(g_l, f"dec-st-{idx}")
                    t2_res["ok"] = True
                except Exception as exc:
                    log_step("t2_release_denied")
                    t2_res["ok"] = False
                    t2_res["exc"] = exc

            a, b = Thread(target=worker_ev), Thread(target=worker_rel)
            a.start(); b.start()
            a.join(timeout=10); b.join(timeout=10)
            self.assertFalse(a.is_alive() or b.is_alive())

            owner, intent, kinds = self.read_ro(db_p)
            self.assertEqual(0, len(cr._active_evidence))
            if t2_res["ok"]:
                # True release-first linearization: release committed before observation or store event execution.
                self.assertEqual("RELEASED", owner["state"])
                self.assertEqual(0, intent["blocked"])
                self.assertEqual(0, len(cr._unconfirmed_evidence))
                self.assertIn("t2_release_committed", trace)
                if i % 3 == 0:
                    self.assertFalse(t1_res["ok"])
                    self.assertIsInstance(t1_res["exc"], Denied)
                    self.assertNotIn("t1_observe_called", trace)
                else:
                    self.assertTrue(t1_res["ok"])
                    self.assertEqual("STALE", t1_res["val"])
                    self.assertLess(trace.index("t2_release_committed"), trace.index("t1_enter_store_event"))
            else:
                self.assertEqual("RELEASE_PENDING", owner["state"])
                self.assertNotIn("RELEASED", kinds)
                self.assertIsInstance(t2_res["exc"], Denied)
                self.assertIn("t2_release_denied", trace)
                self.assert_no_successor(cr)
            self.assertEqual((1, 1), fk.counts())

        for i in range(4):
            sub = self.temp_root / f"stress-clean-{i}"
            sub.mkdir()
            db_p = sub / "state.db"
            st = AtomicState.create(db_p, {"slot": 1})
            fk = self.track_fake(FakeStarter())
            cr = Core(st, fk)
            sd = fk.new_sender("engineer", "codex-mock")
            g = cr.claim(self.intent, 0, self.checks)
            cr.start(cr.consume(g, sd, self.checks), self.checks)
            cr.request_release(g)
            cr.fence(g)
            fk.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
            cr.reconcile_external(g)

            gate = Barrier(2)
            trace = []
            trace_lock = Lock()
            t1_res = {}
            t2_res = {}
            orig_fk_observe = fk.observe
            orig_st_release = st._release

            def traced_clean_observe(gr):
                with trace_lock:
                    trace.append("t1_observe_called")
                return orig_fk_observe(gr)

            def traced_clean_release(gr, dec_ref, *, fault=None):
                res = orig_st_release(gr, dec_ref, fault=fault)
                with trace_lock:
                    trace.append("t2_release_committed")
                return res

            def worker_rec(cr_l=cr, fk_l=fk, g_l=g):
                gate.wait(timeout=10)
                try:
                    with patch.object(fk_l, "observe", side_effect=traced_clean_observe):
                        t1_res["val"] = cr_l.reconcile_external(g_l).outcome
                    t1_res["ok"] = True
                except Exception as exc:
                    t1_res["ok"] = False
                    t1_res["exc"] = exc

            def worker_rel(idx=i, cr_l=cr, st_l=st, g_l=g):
                gate.wait(timeout=10)
                try:
                    with patch.object(st_l, "_release", side_effect=traced_clean_release):
                        cr_l.release(g_l, f"dec-clean-{idx}")
                    t2_res["ok"] = True
                except Exception as exc:
                    with trace_lock:
                        trace.append("t2_release_denied")
                    t2_res["ok"] = False
                    t2_res["exc"] = exc

            a, b = Thread(target=worker_rec), Thread(target=worker_rel)
            a.start(); b.start()
            a.join(timeout=10); b.join(timeout=10)
            self.assertFalse(a.is_alive() or b.is_alive())
            self.assertEqual(0, len(cr._active_evidence))
            if t2_res["ok"]:
                self.assertIn("t2_release_committed", trace)
                self.assertNotIn("t1_observe_called", trace)
                self.assertFalse(t1_res["ok"])
                self.assertIsInstance(t1_res["exc"], Denied)
                self.assertEqual("RELEASED", self.read_ro(db_p)[0]["state"])
            else:
                # Fail-closed Denial while clean reconcile_external held in-flight token; subsequent release succeeds cleanly.
                self.assertIsInstance(t2_res["exc"], Denied)
                self.assertTrue(t1_res["ok"])
                self.assertEqual("MATCHED", t1_res["val"])
                self.assertIn("t2_release_denied", trace)
                cr.release(g, f"dec-clean-after-{i}")
                self.assertEqual("RELEASED", self.read_ro(db_p)[0]["state"])
            self.assertEqual((1, 1), fk.counts())
        self.outcome = "multi_thread_barrier_invariants_and_traces_preserved"

    def test_F03_07_no_lock_order_cycle_and_order_b_control(self):
        complete = self.stop_and_drain()

        # Cross-task isolation & liveness: while grant_A is paused inside FakeStarter.observe,
        # unrelated grant_B reconciles and releases cleanly without blocking, while grant_A release fails closed.
        intent_b = replace(self.intent, task=Task("project", "task-b"), dispatch_id="dispatch-b", pool="shared")
        grant_b = self.core.claim(intent_b, 0, self.checks)
        sender_b = self.fake.new_sender("engineer", "codex-mock")
        self.core.start(self.core.consume(grant_b, sender_b, self.checks), self.checks)
        self.core.request_release(grant_b)
        self.core.fence(grant_b)
        self.fake.finish("dispatch-b", execution="SUCCEEDED", children_stopped=True)
        self.expected_counts = (2, 2)

        in_obs = Signal()
        release_obs = Signal()
        orig_observe = self.fake.observe
        lock_free = {}

        def slow_observe_a(gr):
            if gr == self.grant:
                acq = self.core._evidence_lock.acquire(blocking=False)
                lock_free["free"] = acq
                if acq:
                    self.core._evidence_lock.release()
                in_obs.set()
                if not release_obs.wait(10):
                    raise TimeoutError("timed out waiting in task A observe")
            return orig_observe(gr)

        with patch.object(self.fake, "observe", side_effect=slow_observe_a):
            with ThreadPoolExecutor_compat() as runner:
                fut_a = runner(lambda: self.core.reconcile_external(self.grant))
                try:
                    self.assertTrue(in_obs.wait(10))
                    # Unrelated task B must complete reconcile + release while task A is in FakeStarter.observe.
                    self.assertEqual("MATCHED", self.core.reconcile_external(grant_b).outcome)
                    self.core.release(grant_b, "dec-task-b-isolated")
                    # Task A itself must fail closed while active evidence is in progress.
                    with self.assertRaisesRegex(Denied, "in progress"):
                        self.core.release(self.grant, "dec-task-a-in-progress")
                finally:
                    release_obs.set()
                self.assertEqual("MATCHED", fut_a.result(timeout=10).outcome)
        self.assertTrue(lock_free.get("free"), "_evidence_lock must not be held across FakeStarter.observe")

        # Concurrent cancel / fence / reconcile_external / record_event / release must never deadlock.
        gate = Barrier(5)
        errs = []

        def run_op(fn):
            gate.wait(timeout=10)
            try:
                fn()
            except (Denied, ValueError):
                pass
            except Exception as exc:
                errs.append(exc)

        ops = [
            lambda: self.core.reconcile_external(self.grant),
            lambda: self.core.record_event(Event(self.grant, self.run1, "ev-benign-run", 5, "RUNNING")),
            lambda: self.core.cancel(self.grant),
            lambda: self.core.fence(self.grant),
            lambda: self.core.release(self.grant, "dec-f03-07"),
        ]
        threads = [Thread(target=run_op, args=(op,)) for op in ops]
        for th in threads:
            th.start()
        for th in threads:
            th.join(timeout=10)
            self.assertFalse(th.is_alive())
        self.assertEqual([], errs)
        self.assertEqual(0, len(self.core._active_evidence))

        # If release in the 5-way barrier was transiently denied due to active in-flight evidence, complete sequentially.
        if self.read_ro(self.path)[0]["state"] != "RELEASED":
            self.core.reconcile_external(self.grant)
            self.core.release(self.grant, "dec-f03-07-post-barrier")

        # Order B control: after clean RELEASED, post-release counterevidence is rejected with 0 Fake calls / STALE.
        owner, _, _ = self.read_ro(self.path)
        self.assertEqual("RELEASED", owner["state"])
        with patch.object(self.fake, "observe", return_value=replace(complete, execution="RUNNING", stop=None, closed_and_drained=False)) as spy:
            with self.assertRaises(Denied):
                self.core.reconcile_external(self.grant)
            self.assertEqual(0, spy.call_count)
        self.assertEqual("STALE", self.core.record_event(Event(self.grant, self.run1, "ev-order-b", 6, "FAILED")))
        self.assertIn("STALE_EVENT", self.read_ro(self.path)[2])
        self.outcome = "cross_task_liveness_cancel_barrier_and_order_b_clean"

    def test_F03_08_preserved_external_boundaries_p03_to_p05(self):
        # AGY2-P03 boundary: distinct Core instances still do not share process-local _unconfirmed_evidence.
        sub_p03 = self.temp_root / "p03"
        sub_p03.mkdir()
        db_p03 = sub_p03 / "state.db"
        st1 = AtomicState.create(db_p03, {"slot": 1})
        fk1 = self.track_fake(FakeStarter())
        c1 = Core(st1, fk1)
        s1 = fk1.new_sender("engineer", "codex-mock")
        g1 = c1.claim(self.intent, 0, self.checks)
        c1.start(c1.consume(g1, s1, self.checks), self.checks)
        c1.request_release(g1)
        c1.fence(g1)
        fk1.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        comp = c1.reconcile_external(g1)
        self.exec_sql(
            db_p03,
            "CREATE TRIGGER p03_ab BEFORE INSERT ON journal "
            "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT, 'p03'); END",
        )
        with patch.object(fk1, "observe", return_value=replace(comp, execution="RUNNING", stop=None, closed_and_drained=False)):
            with self.assertRaises(StoreUnavailable):
                c1.reconcile_external(g1)
        with self.assertRaisesRegex(Denied, "needs reconciliation"):
            c1.release(g1, "dec-c1")
        c2 = Core(AtomicState(db_p03), fk1)
        c2.release(g1, "dec-c2")
        self.assertEqual("RELEASED", self.read_ro(db_p03)[0]["state"])

        # AGY2-P04 + P05 boundary: committed conflict survives restart; post-release late event does not pollute successor.
        complete = self.stop_and_drain()
        self.assertEqual("CONFLICT", self.core.record_event(Event(self.grant, self.run1, "ev-dur-f03", 6, "FAILED")))
        restarted = Core(AtomicState(self.path), self.fake)
        with self.assertRaises(Denied):
            restarted.release(self.grant, "dec-after-restart")
        self.assertEqual(1, self.read_ro(self.path)[1]["blocked"])

        sub_p05 = self.temp_root / "p05"
        sub_p05.mkdir()
        db_p05 = sub_p05 / "state.db"
        st5 = AtomicState.create(db_p05, {"slot": 1})
        fk5 = self.track_fake(FakeStarter())
        c5 = Core(st5, fk5)
        s5 = fk5.new_sender("engineer", "codex-mock")
        g5 = c5.claim(self.intent, 0, self.checks)
        r5 = c5.start(c5.consume(g5, s5, self.checks), self.checks)
        c5.request_release(g5)
        c5.fence(g5)
        fk5.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        c5.reconcile_external(g5)
        c5.release(g5, "dec-p05")
        succ = c5.claim(replace(self.intent, dispatch_id="dispatch-2", attempt=2), 1, self.checks)
        c5.start(c5.consume(succ, s5, self.checks), self.checks)
        self.assertEqual("STALE", c5.record_event(Event(g5, r5, "ev-late-p05", 6, "FAILED")))
        fk5.finish("dispatch-2", execution="SUCCEEDED", children_stopped=True)
        self.assertEqual(0, st5.snapshot(self.intent.task)[1]["blocked"])
        self.assertEqual((2, 2), fk5.counts())
        self.outcome = "external_boundaries_p03_to_p05_preserved"


class ThreadPoolExecutor_compat:
    """Small deterministic 1-worker thread runner with bounded join."""

    def __enter__(self):
        self._threads = []
        return self

    def __call__(self, fn):
        box = {}
        done = Signal()

        def run():
            try:
                box["val"] = fn()
            except Exception as exc:
                box["exc"] = exc
            finally:
                done.set()

        th = Thread(target=run)
        th.start()
        self._threads.append(th)

        class _Fut:
            def result(self_f, timeout=10):
                if not done.wait(timeout):
                    raise TimeoutError("worker did not finish")
                if "exc" in box:
                    raise box["exc"]
                return box["val"]

        return _Fut()

    def __exit__(self, *args):
        for th in self._threads:
            th.join(timeout=10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
