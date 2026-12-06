"""FIX02 safety assertions on real local SQLite and a synthetic runtime."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Event as Signal
import unittest
from unittest.mock import patch

from atomic_state import AtomicState, CommitUnknown, Denied, Event, Intent, StoreUnavailable, Task
from mock import Checks, Core, FakeStarter


class Fix02Tests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(prefix="wf5-fix02-")
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "state.db"
        self.state = AtomicState.create(self.path, {"slot": 1})
        self.fake = FakeStarter()
        self.core = Core(self.state, self.fake)
        self.intent = Intent(Task("project", "task"), "implementation", 1, "synth/repo#1",
                             "codex-mock", "core", "engineer", "dispatch-1", "synthetic-input",
                             "synthetic-fingerprint", "synthetic-auth", "synthetic-criteria", "slot")
        self.checks = Checks("synthetic-auth", checkpoint_verified=True)
        self.sender = self.fake.new_sender("engineer", "codex-mock")
        self.counts = (1, 1)
        self.outcome = None
        self.sequence = []
        self.grant = self.core.claim(self.intent, 0, self.checks)
        self.run = self.core.start(self.core.consume(self.grant, self.sender, self.checks), self.checks)

    def tearDown(self):
        owner, intent = self.state.snapshot(self.intent.task)
        calls, launches = self.fake.counts()
        with self.fake._lock:
            currently_active = sum(not (r.parent_stopped and r.children_stopped) for r in self.fake._runs)
        kinds = [j["kind"] for j in self.state.journal()]
        data = {"test": self._testMethodName, "calls": calls, "launches": launches,
                "active_at_readback": currently_active, "max_active_at_observed_boundaries":
                max([1, currently_active, *self.sequence]), "scope": "one task, one synthetic Fake",
                "owner": owner["state"], "dispatch_id": owner["dispatch_id"],
                "execution": intent["execution"], "stop": intent["stop"], "resolution": intent["resolution"],
                "blocked": intent["blocked"], "reconciliation_outcome": self.outcome, "journal_kinds": kinds}
        print("FIX02_CASE " + json.dumps(data, sort_keys=True), flush=True)
        self.assertEqual(self.counts, (calls, launches))
        self.assertLessEqual(data["max_active_at_observed_boundaries"], 1)

    def stop(self, execution="SUCCEEDED", *, children_stopped=True):
        self.core.request_release(self.grant)
        self.core.fence(self.grant)
        self.fake.finish(self.intent.dispatch_id, execution=execution, children_stopped=children_stopped)
        return self.observe()

    def observe(self, obs=None, *, core=None):
        core = core or self.core
        if obs is None:
            result = core.reconcile_external(self.grant)
        else:
            with patch.object(self.fake, "observe", return_value=obs):
                result = core.reconcile_external(self.grant)
        self.outcome = result.outcome
        return result

    def event(self, execution, seq, id, *, grant=None, instance=None):
        return self.core.record_event(Event(grant or self.grant, instance or self.run, id, seq, execution))

    def assert_held(self, *, blocked, execution, stop=None):
        owner, intent = self.state.snapshot(self.intent.task)
        self.assertEqual(("dispatch-1", "RELEASE_PENDING"), (owner["dispatch_id"], owner["state"]))
        self.assertEqual((blocked, execution), (intent["blocked"], intent["execution"]))
        if stop is not None:
            self.assertEqual(stop, intent["stop"])

    def next_intent(self, **overrides):
        return replace(self.intent, **{"dispatch_id": "dispatch-2", "attempt": 2, **overrides})

    def no_takeover(self):
        with self.assertRaises(Denied):
            self.core.claim(self.next_intent(), 1, self.checks)

    def conflicts(self, kind="CROSS_SOURCE_TERMINAL_CONFLICT"):
        return [json.loads(j["detail"]) for j in self.state.journal() if j["kind"] == kind]

    def start_successor(self):
        self.assertEqual(0, sum(not (r.parent_stopped and r.children_stopped) for r in self.fake._runs))
        self.sequence.append(0)
        g2 = self.core.claim(self.next_intent(), 1, self.checks)
        self.assertEqual("run-2", self.core.start(self.core.consume(g2, self.sender, self.checks), self.checks))
        self.counts = (2, 2)
        return g2

    def low_event_then_runtime(self, earlier, later):
        self.assertEqual("APPLIED", self.event("RUNNING", 5, "latest-running"))
        self.assertEqual("IGNORED", self.event(earlier, 3, "retained-terminal"))
        self.assertEqual("CONFLICT", self.stop(later).outcome)
        self.assert_held(blocked=1, execution="RUNNING", stop="STOP_CONFIRMED")
        conflict, = self.conflicts()
        self.assertEqual(("dispatch-1", self.grant.runtime_epoch, self.run, 1, 1, "implementation"),
                         tuple(conflict[k] for k in ("dispatch_id","runtime_epoch","instance",
                                                     "ownership_version","attempt","stage")))
        self.assertEqual({"project_id":"project","logical_task_id":"task"}, conflict["global_ownership_key"])
        self.assertEqual({"source":"EVENT","event_id":"retained-terminal","sequence":3,"execution":earlier},
                         conflict["previous"])
        self.assertEqual(("RUNTIME", later), (conflict["incoming"]["source"],conflict["incoming"]["execution"]))
        journal = {j["sequence"]: j for j in self.state.journal()}
        self.assertEqual(later, json.loads(journal[conflict["incoming"]["journal_sequence"]]["detail"])["execution"])
        with self.assertRaises(Denied):
            self.core.release(self.grant, "complete-but-disputed")
        self.no_takeover()

    def test_T01_historical_failed_then_runtime_succeeded(self):
        self.low_event_then_runtime("FAILED", "SUCCEEDED")

    def test_T02_historical_succeeded_then_runtime_failed(self):
        self.low_event_then_runtime("SUCCEEDED", "FAILED")

    def test_T03_historical_cancelled_then_runtime_succeeded(self):
        self.low_event_then_runtime("CANCELLED", "SUCCEEDED")

    def test_T04_T05_T19_same_terminal_late_running_and_legal_successor(self):
        self.assertEqual("APPLIED", self.event("RUNNING", 5, "running"))
        self.assertEqual("IGNORED", self.event("SUCCEEDED", 3, "terminal"))
        self.assertEqual("MATCHED", self.stop().outcome)
        self.assertEqual("IGNORED", self.event("RUNNING", 2, "late-running"))
        self.assert_held(blocked=0, execution="SUCCEEDED")
        self.core.release(self.grant, "complete")
        self.start_successor()

    def test_T06_old_epoch_instance_and_attempt_do_not_pollute_successor(self):
        self.stop()
        self.core.release(self.grant, "complete")
        new = self.start_successor()
        self.assertEqual("STALE", self.event("FAILED", 7, "old-attempt"))
        self.assertEqual("STALE", self.event("FAILED", 7, "old-epoch",
                         grant=replace(new, runtime_epoch="wrong-epoch"), instance="run-2"))
        self.assertEqual("STALE", self.event("FAILED", 7, "old-version",
                         grant=replace(new, version=1), instance="run-2"))
        self.assertEqual("STALE", self.event("FAILED", 7, "old-instance", grant=new))
        self.assertEqual(0, self.state.snapshot(new.intent.task)[1]["blocked"])

    def test_T07_T08_T09_runtime_then_event_and_duplicates_preserve_stop_and_block(self):
        proof = self.stop()
        self.assertEqual("CONFLICT", self.event("FAILED", 1, "late-failure"))
        self.assertEqual("DUPLICATE", self.event("FAILED", 1, "late-failure"))
        self.assertEqual("CONFLICT", self.observe(proof).outcome)
        evidence = self.conflicts()[0]
        self.assertEqual(("RUNTIME", "EVENT", "EVENT"),
                         (evidence["previous"]["source"], evidence["incoming"]["source"], evidence["phase"]))
        self.assert_held(blocked=1, execution="SUCCEEDED", stop="STOP_CONFIRMED")
        with self.assertRaises(Denied):
            self.core.release(self.grant, "complete-but-disputed")
        self.no_takeover()

    def seed_retained_receipt(self):
        # Simulate legacy evidence already committed without conflict projection.
        with sqlite3.connect(self.path) as db:
            db.execute("INSERT INTO event_receipt VALUES (?, ?, ?, ?, ?)",
                       ("dispatch-1", self.run, "retained-legacy-event", 2, "FAILED"))

    def test_T10_release_guard_durable_conflict_survives_denial(self):
        self.stop()
        self.seed_retained_receipt()
        self.assert_held(blocked=0, execution="SUCCEEDED")
        with self.assertRaisesRegex(Denied, "contradictory terminal"):
            self.core.release(self.grant, "detect-in-transaction")
        self.assert_held(blocked=1, execution="SUCCEEDED", stop="STOP_CONFIRMED")
        self.assertEqual("RELEASE", self.conflicts()[0]["phase"])
        self.assertFalse(any(j["kind"] == "RELEASED" for j in self.state.journal()))
        self.no_takeover()

    def test_T11_conflict_journal_failure_rolls_back_then_guard_can_record(self):
        self.stop()
        self.seed_retained_receipt()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER block_evidence BEFORE INSERT ON journal "
                       "WHEN NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT,'fault-conflict'); END")
        with self.assertRaisesRegex(StoreUnavailable, "fault-conflict"):
            self.core.release(self.grant, "cannot-log")
        self.assert_held(blocked=0, execution="SUCCEEDED")
        self.assertEqual([], self.conflicts())
        self.no_takeover()
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER block_evidence")
        with self.assertRaises(Denied):
            self.core.release(self.grant, "retry-discover-conflict")
        self.assert_held(blocked=1, execution="SUCCEEDED")

    def test_T11_failed_live_observation_cannot_authorize_release(self):
        proof = self.stop()
        active = replace(proof, execution="RUNNING", stop="STOP_UNKNOWN", closed_and_drained=False)
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER active_failure BEFORE INSERT ON journal "
                       "WHEN NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT,'fault-active'); END")
        with self.assertRaisesRegex(StoreUnavailable, "fault-active"):
            self.observe(active)
        self.assert_held(blocked=0, execution="SUCCEEDED")
        with self.assertRaisesRegex(Denied, "write needs reconciliation"):
            self.core.release(self.grant, "old-proof")
        self.no_takeover()
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER active_failure")
        self.assertEqual("CONFLICT", self.observe(active).outcome)
        self.assert_held(blocked=1, execution="SUCCEEDED")

    def test_T11_release_write_failure_and_commit_unknown_have_separate_outcomes(self):
        self.stop()
        with sqlite3.connect(self.path) as db:
            db.execute("CREATE TRIGGER stop_release BEFORE INSERT ON journal "
                       "WHEN NEW.kind='RELEASED' BEGIN SELECT RAISE(ABORT,'fault-release'); END")
        with self.assertRaisesRegex(StoreUnavailable, "fault-release"):
            self.core.release(self.grant, "will-roll-back")
        self.assert_held(blocked=0, execution="SUCCEEDED")
        self.no_takeover()
        with sqlite3.connect(self.path) as db:
            db.execute("DROP TRIGGER stop_release")

        def lose_ack(point):
            if point == "after_commit":
                raise CommitUnknown("synthetic release acknowledgement lost")

        with self.assertRaises(CommitUnknown):
            self.core.release(self.grant, "will-commit", fault=lose_ack)
        self.assertFalse(self.core._permits)
        self.assertEqual((1, 1), self.fake.counts())
        self.assertEqual("RELEASED", AtomicState(self.path).snapshot(self.intent.task)[0]["state"])
        with self.assertRaises(Denied):
            self.core.consume(self.grant, self.sender, self.checks)

    def test_T12_new_process_reads_durable_conflict_and_rejects_release(self):
        self.stop()
        self.assertEqual("CONFLICT", self.event("FAILED", 3, "persisted-conflict"))
        child = """
import json, sys
from atomic_state import AtomicState, Denied, Grant, Intent, Task
state = AtomicState(sys.argv[1])
owner, record = state.snapshot(Task("project", "task"))
content = json.loads(record["content"])
content["task"] = Task(**content["task"])
grant = Grant(Intent(**content), record["version"], record["runtime_epoch"])
try:
    state._release(grant, "new-process")
except Denied:
    print(json.dumps({"blocked": record["blocked"], "ownership": owner["state"],
                     "journal": [x["kind"] for x in state.journal()]}))
else:
    sys.exit(71)
"""
        proc = subprocess.run([sys.executable, "-B", "-c", child, str(self.path)],
                              cwd=Path(__file__).resolve().parent, capture_output=True, text=True, timeout=10)
        self.assertEqual(0, proc.returncode, proc.stderr)
        row = json.loads(proc.stdout)
        self.assertEqual((1, "RELEASE_PENDING"), (row["blocked"],row["ownership"]))
        self.assertIn("CROSS_SOURCE_TERMINAL_CONFLICT", row["journal"])

    def test_T13_new_dispatch_attempt_and_node_cannot_bypass(self):
        self.stop()
        self.assertEqual("CONFLICT", self.event("FAILED", 1, "conflict"))
        for overrides in ({}, {"node":"different"}, {"dispatch_id":"alternate"}, {"stage":"review","attempt":1}):
            with self.assertRaises(Denied):
                self.core.claim(self.next_intent(**overrides), 1, self.checks)
        self.assert_held(blocked=1, execution="SUCCEEDED")

    def test_T14_T15_query_unknown_does_not_revoke_or_fill_missing_evidence(self):
        proof = self.stop(children_stopped=False)
        replacement = Core(AtomicState(self.path), FakeStarter())
        self.assertEqual("STOP_UNKNOWN", proof.stop)
        self.assertEqual("UNKNOWN", self.observe(core=replacement).outcome)
        with self.assertRaises(Denied):
            replacement.release(self.grant, "incomplete")
        self.no_takeover()
        self.fake.finish(self.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
        self.assertEqual("STOP_CONFIRMED", self.observe().stop)
        self.assertEqual("UNKNOWN", self.observe(core=replacement).outcome)
        replacement.release(self.grant, "historically-complete")
        self.assertEqual("RELEASED", self.state.snapshot(self.intent.task)[0]["state"])

    def test_T16_explicit_active_counterevidence_sticks_even_after_complete_query(self):
        proof = self.stop()
        active = replace(proof, execution="RUNNING", stop="STOP_UNKNOWN", closed_and_drained=False)
        self.assertEqual("CONFLICT", self.observe(active).outcome)
        self.assertEqual("CONFLICT", self.observe(proof).outcome)
        self.assert_held(blocked=1, execution="SUCCEEDED", stop="STOP_CONFIRMED")
        conflict, = self.conflicts("ACTIVE_AFTER_STOP_CONFLICT")
        self.assertEqual("RUNNING", conflict["incoming"]["execution"])
        self.assertEqual("STOP_CONFIRMED", conflict["previous_stop"])
        with self.assertRaises(Denied):
            self.core.release(self.grant, "active-counterevidence")
        self.no_takeover()

    def test_T17_incomplete_same_terminal_distinct_from_activity_and_reconfirmed(self):
        proof = self.stop()
        partial = replace(proof, stop="STOP_UNKNOWN", closed_and_drained=False)
        self.assertEqual("MATCHED", self.observe(partial).outcome)
        self.assert_held(blocked=0, execution="SUCCEEDED", stop="STOP_CONFIRMED")
        replacement = Core(AtomicState(self.path), FakeStarter())
        self.assertEqual("UNKNOWN", self.observe(core=replacement).outcome)
        with self.assertRaisesRegex(Denied, "still applies"):
            replacement.release(self.grant, "applicability-unknown")
        self.no_takeover()
        self.assertFalse(self.conflicts("ACTIVE_AFTER_STOP_CONFLICT"))
        self.assertEqual("MATCHED", self.observe(proof).outcome)
        self.core.release(self.grant, "fresh-complete-proof")
        self.assertEqual("RELEASED", self.state.snapshot(self.intent.task)[0]["state"])

    def test_T18_event_transaction_first_prevents_release(self):
        self.stop()
        writer_holds = Signal()
        proceed = Signal()
        original = self.state._block

        def hold_writer(*args):
            original(*args)
            writer_holds.set()
            if not proceed.wait(5):
                raise TimeoutError("test barrier")

        contender = Core(AtomicState(self.path, timeout=0.05), self.fake)
        with ThreadPoolExecutor(max_workers=1) as pool:
            with patch.object(self.state, "_block", side_effect=hold_writer):
                pending = pool.submit(self.event, "FAILED", 1, "first-writer")
                try:
                    self.assertTrue(writer_holds.wait(5))
                    self.assert_held(blocked=0, execution="SUCCEEDED")
                    with self.assertRaises(StoreUnavailable):
                        contender.release(self.grant, "waits-for-event")
                finally:
                    proceed.set()
                self.assertEqual("CONFLICT", pending.result(timeout=5))
        with self.assertRaises(Denied):
            contender.release(self.grant, "conflict-committed")
        self.assert_held(blocked=1, execution="SUCCEEDED")

    def test_T18_release_transaction_first_late_event_is_historical(self):
        self.stop()
        release_holds = Signal()
        proceed = Signal()

        def hold_release(point):
            if point == "after_release_write":
                release_holds.set()
                if not proceed.wait(5):
                    raise TimeoutError("test barrier")

        contender = Core(AtomicState(self.path, timeout=0.05), self.fake)
        late = Event(self.grant, self.run, "late-after-release", 1, "FAILED")
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(self.core.release, self.grant, "release-first", fault=hold_release)
            try:
                self.assertTrue(release_holds.wait(5))
                self.assert_held(blocked=0, execution="SUCCEEDED")
                with self.assertRaises(StoreUnavailable):
                    contender.record_event(late)
            finally:
                proceed.set()
            pending.result(timeout=5)
        self.assertEqual("STALE", contender.record_event(late))
        self.assertEqual("RELEASED", self.state.snapshot(self.intent.task)[0]["state"])
        self.assertEqual([], self.conflicts())

    def test_T10_T16_release_guard_detects_retained_activity_without_projection(self):
        proof = self.stop()
        active = replace(proof, execution="RUNNING", stop="STOP_UNKNOWN", closed_and_drained=False)
        # Simulate a legacy observation committed before the block existed.
        with self.state._transaction(write=True) as db:
            seq = self.state._log(db, "dispatch-1", "EXTERNAL_MATCHED", json.dumps(asdict(active)))
        self.assert_held(blocked=0, execution="SUCCEEDED")
        with self.assertRaisesRegex(Denied, "credible current activity"):
            self.core.release(self.grant, "release-revalidates-proof")
        item, = self.conflicts("ACTIVE_AFTER_STOP_CONFLICT")
        self.assertEqual(("RELEASE", seq), (item["phase"], item["incoming"]["journal_sequence"]))
        self.assert_held(blocked=1, execution="SUCCEEDED", stop="STOP_CONFIRMED")
        self.no_takeover()
