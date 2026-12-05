"""Deterministic protocol tests using temporary SQLite files and a fake starter."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
import pickle
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Barrier, Event as Signal
import unittest

from atomic_state import AtomicState, CommitUnknown, Denied, Event, Intent, StoreUnavailable, Task
from mock import Checks, Core, FakeStarter, Sender, StartUnknown


def lose_ack(point):
    if point == "after_commit":
        raise CommitUnknown("test discarded the response after SQLite commit")


def race(function, values):
    gate = Barrier(len(values))

    def run(value):
        gate.wait(timeout=10)
        return function(value)

    with ThreadPoolExecutor(max_workers=len(values)) as workers:
        return list(workers.map(run, values))


CHILD = """
import os
import pickle
import sys
from atomic_state import AtomicState

store = AtomicState(sys.argv[1])
operation, crash_point = sys.argv[2:]
args = pickle.loads(sys.stdin.buffer.read())

def crash(point):
    if point == crash_point:
        os._exit(73)

if operation == "claim":
    store._claim(*args, checkpoint_verified=False, fault=crash)
else:
    store._consume(*args, fault=crash)
os._exit(74)
"""


class AtomicMockTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="wf5-atomic-")
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "state.db"
        self.store = AtomicState.create(self.path, {"slot": 1, "shared": 2})
        self.fake = FakeStarter()
        self.core = Core(self.store, self.fake)
        self.intent = Intent(Task("project", "task"), "implementation", 1, "synth/repo#1",
                             "codex-mock", "core", "engineer", "dispatch-1",
                             "synthetic-input-v1", "synthetic-content-v1",
                             "synthetic-auth", "synthetic-criteria", "slot")
        self.checks = Checks("synthetic-auth")
        self.owner = self.fake.new_sender("engineer", "codex-mock")
        self.expected_counts = (0, 0)
        self.classification = "sqlite"

    def tearDown(self):
        calls, launches = self.fake.counts()
        print(f"FAKE_STARTER test={self._testMethodName} calls={calls} launches={launches} "
              f"class={self.classification}", flush=True)
        self.assertEqual((calls, launches), self.expected_counts)

    def claim(self, intent=None, version=0, **kwargs):
        return self.core.claim(intent or self.intent, version, self.checks, **kwargs)

    def start(self, grant, sender=None):
        permit = self.core.consume(grant, sender or self.owner, self.checks)
        return self.core.start(permit, self.checks)

    def restart(self):
        self.store = AtomicState(self.path)
        self.core = Core(self.store, self.fake)

    def successor(self, **changes):
        values = {"dispatch_id": "dispatch-2", "attempt": 2}
        values.update(changes)
        return replace(self.intent, **values)

    def snapshot(self):
        return self.store.snapshot(self.intent.task)

    def assert_held(self, state="HELD"):
        self.assertEqual(self.snapshot()[0]["state"], state)

    def prove_no_start_and_release(self, grant):
        self.core.request_release(grant)
        self.core.fence(grant)
        self.assertEqual("NOT_STARTED_CONFIRMED", self.core.reconcile_external(grant).outcome)
        self.core.release(grant, "synthetic-release")

    def child_crash(self, operation, point, *args):
        proc = subprocess.run([sys.executable, "-B", "-c", CHILD, str(self.path), operation, point],
                              input=pickle.dumps(args), capture_output=True, timeout=10)
        self.assertEqual(proc.returncode, 73, proc.stderr.decode())

    def race_claims(self, *intents):
        def contend(intent):
            try:
                return self.claim(intent)
            except Denied:
                return None

        return [result for result in race(contend, intents) if result is not None]

    def test_A01_cross_issue_owner_node_and_track_compete(self):
        self.classification = "sqlite_concurrent"
        self.expected_counts = (1, 1)
        other = self.successor(attempt=1, issue="synth/other#2", owner="other",
                               node="bridge-mock", track="bridge")
        winner, = self.race_claims(self.intent, other)
        sender = self.fake.new_sender(winner.intent.owner, winner.intent.node)
        self.assertEqual("run-1", self.start(winner, sender))
        self.assertEqual(winner.intent.dispatch_id, self.snapshot()[0]["dispatch_id"])
        self.assertEqual(1, sum(row["kind"] == "CLAIM_COMMITTED" for row in self.store.journal()))

    def test_A02_cross_stage_competes_and_release_pending_keeps_slot(self):
        self.classification = "sqlite_concurrent"
        self.expected_counts = (1, 1)
        different_stage = self.successor(stage="recovery", attempt=1)
        winner, = self.race_claims(self.intent, different_stage)
        loser = different_stage if winner.intent == self.intent else self.intent
        self.core.request_release(winner)
        with self.assertRaises(Denied):
            self.claim(loser, version=1)
        self.assert_held("RELEASE_PENDING")
        self.prove_no_start_and_release(winner)
        self.start(self.claim(loser, version=1))

    def test_A03_stale_expected_version_even_after_release(self):
        grant = self.claim()
        self.prove_no_start_and_release(grant)
        with self.assertRaises(Denied):
            self.claim(self.successor(), version=0)
        self.assertEqual("RELEASED", self.snapshot()[0]["state"])
        self.assertEqual(2, self.claim(self.successor(), version=1).version)

    def test_A04_ownership_intent_and_journal_commit_together(self):
        self.classification = "sqlite_concurrent_injected"
        reader_has_sample = Signal()
        writer_is_partial = Signal()

        def pause(point):
            if point == "after_ownership":
                writer_is_partial.set()
                self.assertTrue(reader_has_sample.wait(10))

        with ThreadPoolExecutor(max_workers=1) as writer:
            claim = writer.submit(self.claim, fault=pause)
            try:
                self.assertTrue(writer_is_partial.wait(10))
                separate_reader = AtomicState(self.path)
                self.assertIsNone(separate_reader.snapshot(self.intent.task))
                self.assertEqual([], separate_reader.journal())
            finally:
                reader_has_sample.set()
            grant = claim.result(timeout=10)
        owner, intent = self.snapshot()
        self.assertEqual((grant.version, "dispatch-1"), (owner["version"], intent["dispatch_id"]))
        self.assertEqual(["CLAIM_COMMITTED"], [row["kind"] for row in self.store.journal()])

    def test_A05_claim_commit_response_lost_then_independently_read_back(self):
        self.classification = "sqlite_injected"
        self.expected_counts = (1, 1)
        with self.assertRaises(CommitUnknown):
            self.claim(fault=lose_ack)
        self.assertEqual((0, 0), self.fake.counts())
        self.restart()
        outcome, grant = self.core.reconcile_claim(self.intent, 0)
        self.assertEqual("COMMITTED", outcome)
        self.assertEqual(("UNKNOWN", None), self.core.reconcile_claim(self.successor(), 1))
        self.assertEqual("run-1", self.start(grant))

    def test_A06_process_exits_after_intent_persists_before_consume(self):
        self.classification = "sqlite_process_crash"
        self.expected_counts = (1, 1)
        self.child_crash("claim", "after_commit", self.intent, 0, self.fake.epoch)
        self.restart()
        outcome, grant = self.core.reconcile_claim(self.intent, 0)
        self.assertEqual("COMMITTED", outcome)
        self.assertEqual("UNKNOWN", self.store.reconcile_admission(grant)[0])
        self.assertEqual((0, 0), self.fake.counts())
        self.assertEqual("run-1", self.start(grant))

    def test_A07_fake_started_response_lost_lookup_lags_then_reconciles(self):
        self.classification = "sqlite_fake_fault"
        self.expected_counts = (1, 1)
        grant = self.claim()
        self.fake.configure("dispatch-1", mode="lost_response", hidden=True)
        with self.assertRaises(StartUnknown):
            self.start(grant)
        self.restart()
        self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
        self.assert_held()
        with self.assertRaises(Denied):
            self.start(grant)
        self.fake.configure("dispatch-1")
        self.assertEqual("run-1", self.core.reconcile_external(grant).instance)
        self.assertEqual("RUNNING", self.snapshot()[1]["execution"])

    def test_A08_old_ownership_attempt_and_instance_cannot_mutate_current(self):
        self.expected_counts = (2, 2)
        old = self.claim()
        old_run = self.start(old)
        self.core.request_release(old)
        self.core.fence(old)
        self.fake.finish("dispatch-1", execution="SUCCEEDED", children_stopped=True)
        self.core.reconcile_external(old)
        self.core.release(old, "release-old")
        with self.assertRaises(Denied):
            self.claim(self.successor(), version=1)
        new = self.core.claim(self.successor(), 1, replace(self.checks, checkpoint_verified=True))
        current = self.start(new)
        with self.assertRaises(Denied):
            self.core.request_release(old)
        with self.assertRaises(Denied):
            self.core.release(old, "stale-release")
        with self.assertRaises(Denied):
            self.core.fence(old)
        with self.assertRaises(Denied):
            self.core.reconcile_external(old)
        with self.assertRaises(Denied):
            self.core.consume(old, self.owner, self.checks)
        with self.assertRaises(Denied):
            self.claim(self.intent, version=1)
        self.assertEqual("STALE", self.core.record_event(Event(old, old_run, "late", 99, "FAILED")))
        stale_attempt = replace(new, intent=replace(new.intent, attempt=1))
        self.assertEqual("STALE", self.core.record_event(Event(stale_attempt, current, "old", 99, "FAILED")))
        self.assertEqual("STALE", self.core.record_event(Event(new, old_run, "wrong", 99, "FAILED")))
        self.assertEqual(0, self.snapshot()[1]["blocked"])
        self.assertEqual("RUNNING", self.snapshot()[1]["execution"])

    def test_A09_duplicate_out_of_order_and_terminal_regression(self):
        self.expected_counts = (1, 1)
        grant = self.claim()
        run = self.start(grant)
        event = Event(grant, run, "terminal", 5, "SUCCEEDED")
        self.assertEqual("APPLIED", self.core.record_event(event))
        self.assertEqual("DUPLICATE", self.core.record_event(event))
        self.assertEqual("IGNORED", self.core.record_event(Event(grant, run, "old", 3, "RUNNING")))
        self.assertEqual("IGNORED", self.core.record_event(Event(grant, run, "late", 6, "RUNNING")))
        self.assertEqual("CONFLICT", self.core.record_event(replace(event, execution="FAILED")))
        self.assertEqual(("SUCCEEDED", 5, 1), tuple(self.snapshot()[1][key] for key in
                         ("execution", "last_seq", "blocked")))
        self.assert_held()
        self.assertEqual("CONFLICT", self.core.reconcile_external(grant).outcome)

    def test_A10_cancel_terminal_and_unknown_descendants_cannot_release(self):
        self.expected_counts = (1, 1)
        grant = self.claim()
        self.start(grant)
        self.assertEqual("CANCEL_REQUESTED", self.core.cancel(grant).stop)
        self.assert_held()
        self.fake.finish("dispatch-1", execution="CANCELLED", children_stopped=False)
        self.core.request_release(grant)
        self.core.fence(grant)
        self.assertEqual("STOP_UNKNOWN", self.core.reconcile_external(grant).stop)
        self.assertEqual("CANCELLED", self.snapshot()[1]["execution"])
        with self.assertRaises(Denied):
            self.core.release(grant, "early-release")
        with self.assertRaises(Denied):
            self.claim(self.successor(), version=1)
        self.fake.finish("dispatch-1", execution="CANCELLED", children_stopped=True)
        self.assertEqual("STOP_CONFIRMED", self.core.reconcile_external(grant).stop)
        self.assert_held("RELEASE_PENDING")
        with self.assertRaises(Denied):
            self.core.release(grant, "")
        self.core.release(grant, "reviewed-release")
        self.assert_held("RELEASED")

    def test_A11_missing_sqlite_file_fails_closed_before_and_after_admission(self):
        self.classification = "sqlite_maintenance_fault"
        grant = self.claim()
        permit = self.core.consume(grant, self.owner, self.checks)
        offline = self.path.rename(self.path.with_suffix(".offline"))
        try:
            with self.assertRaises(StoreUnavailable):
                self.claim(self.successor(), version=1)
            with self.assertRaises(StoreUnavailable):
                self.core.consume(grant, self.owner, self.checks)
            with self.assertRaises(StoreUnavailable):
                self.core.start(permit, self.checks)
            self.assertFalse(self.path.exists())
        finally:
            offline.rename(self.path)
        self.assertEqual("CONSUMED", self.store.reconcile_admission(grant)[0])
        with self.assertRaises(Denied):
            self.core.start(permit, self.checks)
        self.assert_held()

    def test_A12_distinct_projects_and_tasks_share_synthetic_capacity(self):
        self.classification = "sqlite_concurrent"
        self.expected_counts = (1, 1)
        # Same logical ID in another project still requires its own reservation.
        other = self.successor(task=Task("another-project", "task"), attempt=1)
        winner, = self.race_claims(self.intent, other)
        loser = other if winner.intent == self.intent else self.intent
        self.core.request_release(winner)
        with self.assertRaises(Denied):
            self.claim(loser)
        self.assertIsNone(self.store.snapshot(loser.task))
        self.prove_no_start_and_release(winner)
        self.start(self.claim(loser))

    def test_S01_same_identity_two_sessions_consume_and_only_one_sends(self):
        self.classification = "sqlite_concurrent"
        self.expected_counts = (1, 1)
        grant = self.claim()
        same_identity = self.fake.new_sender(self.owner.identity, self.owner.node)

        def compete(sender):
            try:
                return self.core.consume(grant, sender, self.checks)
            except Denied:
                return None

        permit, = [value for value in race(compete, [self.owner, same_identity]) if value is not None]
        consumed = self.store.reconcile_admission(grant)
        self.assertEqual(("CONSUMED", permit.sender.instance, permit.admission_id), consumed)
        self.assertEqual("run-1", self.core.start(permit, self.checks))
        with self.assertRaises(Denied):
            self.core.start(permit, self.checks)

    def test_S02_admission_response_lost_cannot_recover_permit(self):
        self.classification = "sqlite_injected"
        grant = self.claim()
        with self.assertRaises(CommitUnknown):
            self.core.consume(grant, self.owner, self.checks, fault=lose_ack)
        status, instance, admission_id = self.store.reconcile_admission(grant)
        self.assertEqual(("CONSUMED", self.owner.instance), (status, instance))
        self.assertTrue(admission_id)
        for _ in range(2):
            with self.assertRaises(Denied):
                self.core.consume(grant, self.owner, self.checks)
        self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
        self.assert_held()

    def test_S03_actual_process_exit_after_admission_commit_before_send(self):
        self.classification = "sqlite_process_crash"
        grant = self.claim()
        self.child_crash("consume", "after_commit", grant, self.owner.instance, "crash-transaction")
        self.restart()
        self.assertEqual(("CONSUMED", self.owner.instance, "crash-transaction"),
                         self.store.reconcile_admission(grant))
        with self.assertRaises(Denied):
            self.start(grant)
        self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
        self.prove_no_start_and_release(grant)
        self.assertEqual("CONSUMED", self.store.reconcile_admission(grant)[0])

    def test_S04_reopen_same_db_never_reconstructs_acknowledged_permit(self):
        grant = self.claim()
        old_permit = self.core.consume(grant, self.owner, self.checks)
        self.restart()
        self.assertEqual(grant, self.core.reconcile_claim(self.intent, 0)[1])
        self.assertEqual("CONSUMED", self.store.reconcile_admission(grant)[0])
        with self.assertRaises(Denied):
            self.core.start(old_permit, self.checks)
        with self.assertRaises(Denied):
            self.start(grant, self.fake.new_sender(self.owner.identity, self.owner.node))
        self.assert_held()

    def test_S05_paused_sender_can_resume_when_only_lookup_found_nothing(self):
        self.classification = "sqlite_concurrent_injected"
        self.expected_counts = (1, 1)
        grant = self.claim()
        permit = self.core.consume(grant, self.owner, self.checks)
        paused, resume = Signal(), Signal()

        def pause():
            paused.set()
            self.assertTrue(resume.wait(10))

        with ThreadPoolExecutor(max_workers=1) as worker:
            start = worker.submit(self.core.start, permit, self.checks, before_submit=pause)
            try:
                self.assertTrue(paused.wait(10))
                self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
                with self.assertRaises(Denied):
                    self.claim(self.successor(), version=1)
            finally:
                resume.set()
            self.assertEqual("run-1", start.result(timeout=10))

    def test_S06_paused_sender_resumes_after_fence_and_cannot_launch(self):
        self.classification = "sqlite_concurrent_injected"
        self.expected_counts = (2, 1)
        grant = self.claim()
        permit = self.core.consume(grant, self.owner, self.checks)
        paused, resume = Signal(), Signal()

        def pause():
            paused.set()
            self.assertTrue(resume.wait(10))

        with ThreadPoolExecutor(max_workers=1) as worker:
            start = worker.submit(self.core.start, permit, self.checks, before_submit=pause)
            try:
                self.assertTrue(paused.wait(10))
                self.prove_no_start_and_release(grant)
                new = self.claim(self.successor(), version=1)
                self.start(new)
            finally:
                resume.set()
            with self.assertRaisesRegex(Denied, "fenced"):
                start.result(timeout=10)
        self.assertEqual("dispatch-2", self.snapshot()[0]["dispatch_id"])

    def test_S07_fenced_in_flight_remains_unknown_until_dropped(self):
        self.classification = "sqlite_fake_fault"
        self.expected_counts = (1, 0)
        grant = self.claim()
        self.fake.configure("dispatch-1", mode="in_flight")
        with self.assertRaises(StartUnknown):
            self.start(grant)
        self.core.request_release(grant)
        self.core.fence(grant)
        self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
        with self.assertRaises(Denied):
            self.core.release(grant, "early")
        self.fake.drain("dispatch-1", delivers=False)
        self.assertEqual("NOT_STARTED_CONFIRMED", self.core.reconcile_external(grant).outcome)
        self.core.release(grant, "proved-not-started")

    def test_S08_fenced_in_flight_can_start_then_needs_stop(self):
        self.classification = "sqlite_fake_fault"
        self.expected_counts = (1, 1)
        grant = self.claim()
        self.fake.configure("dispatch-1", mode="in_flight")
        with self.assertRaises(StartUnknown):
            self.start(grant)
        self.core.request_release(grant)
        self.core.fence(grant)
        self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
        self.fake.drain("dispatch-1", delivers=True)
        self.assertEqual("MATCHED", self.core.reconcile_external(grant).outcome)
        with self.assertRaises(Denied):
            self.core.release(grant, "drain-does-not-stop")
        self.fake.finish("dispatch-1", execution="FAILED", children_stopped=True)
        self.core.reconcile_external(grant)
        self.core.release(grant, "verified-stop")

    def test_S09_real_sql_error_rolls_back_owner_intent_and_journal(self):
        self.classification = "sqlite_injected_sql_error"
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER test_abort BEFORE INSERT ON journal WHEN "
                       "NEW.kind='CLAIM_COMMITTED' BEGIN SELECT RAISE(ABORT, 'injected'); END")
        with self.assertRaisesRegex(StoreUnavailable, "injected"):
            self.claim()
        self.assertIsNone(self.snapshot())
        self.assertEqual([], self.store.journal())
        with sqlite3.connect(self.path) as db:
            self.assertEqual(0, db.execute("SELECT count(*) FROM intent").fetchone()[0])
            self.assertEqual(0, db.execute("SELECT count(*) FROM ownership").fetchone()[0])
            db.execute("DROP TRIGGER test_abort")
        self.assertEqual("UNKNOWN", self.core.reconcile_claim(self.intent, 0)[0])
        self.claim()

    def test_S10_uncommitted_process_exit_during_claim_rolls_back(self):
        self.classification = "sqlite_process_crash"
        self.child_crash("claim", "after_ownership", self.intent, 0, self.fake.epoch)
        self.restart()
        self.assertIsNone(self.snapshot())
        self.assertEqual([], self.store.journal())
        self.assertEqual("UNKNOWN", self.core.reconcile_claim(self.intent, 0)[0])
        self.claim()

    def test_S11_uncommitted_process_exit_during_consumption_rolls_back(self):
        self.classification = "sqlite_process_crash"
        self.expected_counts = (1, 1)
        grant = self.claim()
        self.child_crash("consume", "after_consumption", grant, self.owner.instance, "uncommitted")
        self.restart()
        self.assertEqual("UNKNOWN", self.store.reconcile_admission(grant)[0])
        self.assertEqual("UNSUBMITTED", self.snapshot()[1]["resolution"])
        self.assertEqual("run-1", self.start(grant))

    def test_S12_mock_bridge_only_consumes_current_bound_core_grant(self):
        self.expected_counts = (1, 1)
        intent = replace(self.intent, track="bridge", node="bridge-mock")
        grant = self.claim(intent)
        bridge = self.fake.new_sender("engineer", "bridge-mock")
        impostor = Sender(bridge.identity, bridge.node, bridge.instance)
        candidates = [(grant, self.owner), (grant, impostor),
                      (replace(grant, version=2), bridge),
                      (replace(grant, intent=replace(intent, stage="recovery")), bridge)]
        for candidate, sender in candidates:
            with self.subTest(candidate=candidate, sender=sender), self.assertRaises(Denied):
                self.start(candidate, sender)
        self.assertEqual((0, 0), self.fake.counts())
        self.assertEqual("run-1", self.start(grant, bridge))
        self.assertFalse(hasattr(bridge, "release"))

    def test_S13_same_dispatch_changed_content_blocks_and_preserves_original(self):
        grant = self.claim()
        changed = replace(self.intent, request_fingerprint="different")
        with self.assertRaises(Denied):
            self.claim(changed)
        self.assertEqual(("CONFLICT", None), self.core.reconcile_claim(self.intent, 0))
        with self.assertRaises(Denied):
            self.start(grant)
        self.assertEqual(self.intent.serialized(), self.snapshot()[1]["content"])
        self.assert_held()

    def test_S14_lost_state_write_after_fake_started_requires_external_reconcile(self):
        self.classification = "sqlite_fake_fault"
        self.expected_counts = (1, 1)
        grant = self.claim()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER test_abort BEFORE UPDATE OF instance ON intent BEGIN "
                       "SELECT RAISE(ABORT, 'instance-write-failed'); END")
        with self.assertRaisesRegex(StoreUnavailable, "instance-write-failed"):
            self.start(grant)
        self.assertEqual((1, 1), self.fake.counts())
        self.assertIsNone(self.snapshot()[1]["instance"])
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER test_abort")
        self.restart()
        with self.assertRaises(Denied):
            self.start(grant)
        self.assertEqual("run-1", self.core.reconcile_external(grant).instance)

    def test_S15_lost_fake_runtime_memory_cannot_certify_original_absence(self):
        self.classification = "sqlite_fake_fault"
        self.expected_counts = (1, 1)
        grant = self.claim()
        self.fake.configure("dispatch-1", mode="lost_response")
        with self.assertRaises(StartUnknown):
            self.start(grant)
        replacement = FakeStarter()
        new_core = Core(AtomicState(self.path), replacement)
        self.assertEqual("UNKNOWN", new_core.reconcile_external(grant).outcome)
        self.assertEqual("CONSUMED", new_core.state.reconcile_admission(grant)[0])
        with self.assertRaises(Denied):
            new_core.fence(grant)
        with self.assertRaises(Denied):
            new_core.consume(grant, replacement.new_sender("engineer", "codex-mock"), self.checks)
        self.assertEqual((0, 0), replacement.counts())
        self.assert_held()

    def test_S16_gate_revalidation_and_unknown_capacity(self):
        unknown = replace(self.intent, pool="unknown")
        with self.assertRaises(Denied):
            self.claim(unknown)
        with self.assertRaises(Denied):
            self.core.claim(self.intent, 0, replace(self.checks, dependencies_ready=False))
        grant = self.claim()
        with self.assertRaises(Denied):
            self.core.consume(grant, self.owner, replace(self.checks, data_eligible=False))
        permit = self.core.consume(grant, self.owner, self.checks)
        with self.assertRaises(Denied):
            self.core.start(permit, replace(self.checks, authorized=False))
        with self.assertRaises(Denied):
            self.start(grant)
        self.assert_held()

    def test_S17_dispatch_ttl_or_elapsed_observation_has_no_state_transition(self):
        self.classification = "pure_logic_with_sqlite_readback"
        grant = self.claim()
        self.core.consume(grant, self.owner, self.checks)
        # There is no expiry input to the ownership or admission transition.
        # Simulate arbitrarily old observation metadata, with no clock sleep.
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE journal SET observed_at='2000-01-01T00:00:00Z'")
        self.restart()
        self.assertEqual("UNKNOWN", self.core.reconcile_external(grant).outcome)
        with self.assertRaises(Denied):
            self.claim(self.successor(), version=1)
        with self.assertRaises(Denied):
            self.start(grant)
        self.assert_held()

    def test_S18_sqlite_busy_blocks_claim_and_consumption(self):
        self.classification = "sqlite_real_lock_contention"
        immediate = Core(AtomicState(self.path, timeout=0), self.fake)
        with sqlite3.connect(self.path) as locker:
            locker.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(StoreUnavailable, "database is locked"):
                immediate.claim(self.intent, 0, self.checks)
        self.assertIsNone(self.snapshot())
        grant = self.claim()
        with sqlite3.connect(self.path) as locker:
            locker.execute("BEGIN IMMEDIATE")
            with self.assertRaisesRegex(StoreUnavailable, "database is locked"):
                immediate.consume(grant, self.owner, self.checks)
        self.assertEqual("UNKNOWN", self.store.reconcile_admission(grant)[0])
        self.assert_held()

    def test_N01_split_check_and_unconditional_claim_issues_two_grants(self):
        self.classification = "negative_sqlite_concurrent"
        barrier = Barrier(2)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TABLE unsafe_owner (project TEXT, task TEXT, owner TEXT, "
                       "PRIMARY KEY (project, task))")
            db.execute("CREATE TABLE unsafe_grant (owner TEXT, dispatch_id TEXT)")
        key = ("project", "task")

        def broken_claim(identity):
            with sqlite3.connect(self.path, timeout=5) as db:
                precheck = db.execute("SELECT owner FROM unsafe_owner WHERE project=? AND task=?",
                                      key).fetchone()
                barrier.wait(timeout=10)
                self.assertIsNone(precheck)
                db.execute("INSERT OR REPLACE INTO unsafe_owner VALUES (?, ?, ?)", (*key, identity))
                db.execute("INSERT INTO unsafe_grant VALUES (?, ?)", (identity, f"unsafe-{identity}"))
                return identity

        self.assertCountEqual(["first", "second"], race(broken_claim, ["first", "second"]))
        with sqlite3.connect(self.path) as db:
            issued = db.execute("SELECT dispatch_id FROM unsafe_grant").fetchall()
            self.assertCountEqual([("unsafe-first",), ("unsafe-second",)], issued)
            self.assertEqual(1, db.execute("SELECT count(*) FROM unsafe_owner").fetchone()[0])
        print("NEGATIVE_CONTROL duplicate_claims=2 surviving_owner_rows=1", flush=True)

    def test_N02_split_check_and_unconditional_admission_double_starts(self):
        self.classification = "negative_sqlite_concurrent"
        self.expected_counts = (2, 2)
        grant = self.claim()
        other = self.fake.new_sender(self.owner.identity, self.owner.node)
        barrier = Barrier(2)

        def broken_send(sender):
            self.assertEqual("UNKNOWN", self.store.reconcile_admission(grant)[0])
            barrier.wait(timeout=10)
            admission_id = f"unsafe-{sender.instance}"
            with sqlite3.connect(self.path, timeout=5) as db:
                db.execute("UPDATE intent SET sender=?, admission_id=? WHERE dispatch_id=?",
                           (sender.instance, admission_id, grant.intent.dispatch_id))
            return self.fake.submit(grant, sender, admission_id).instance

        self.assertCountEqual(["run-1", "run-2"], race(broken_send, [self.owner, other]))
        self.assertEqual("CONFLICT", self.core.reconcile_external(grant).outcome)
        self.assert_held()
        print("NEGATIVE_CONTROL duplicate_admissions=2 duplicate_starts=2", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
