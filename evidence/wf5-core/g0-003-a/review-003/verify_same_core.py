"""Bounded independent scheduling tests for the local Fake and SQLite."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
from threading import Event as Signal
from unittest.mock import patch

from atomic_state import AtomicState, Denied, Event, Intent, StoreUnavailable, Task
from mock import Checks, Core, FakeStarter

WAIT = 4


def wait(signal):
    if not signal.wait(WAIT):
        raise TimeoutError("review synchronization signal did not arrive")


def result(fn):
    try:
        value = fn()
        return {"status": getattr(value, "outcome", value) if value is not None else "RETURNED"}
    except (Denied, StoreUnavailable, ValueError) as exc:
        return {"status": type(exc).__name__, "detail": str(exc)}


def setup(path):
    state = AtomicState.create(path, {"slot": 1})
    fake = FakeStarter()
    core = Core(state, fake)
    intent = Intent(Task("project", "task"), "implement", 1, "synthetic/repo#1", "mock-node",
                    "core", "mock-owner", "d1", "synthetic-input", "synthetic-fp",
                    "synthetic-auth", "synthetic-acceptance", "slot")
    checks = Checks(intent.authorization_ref)
    grant = core.claim(intent, 0, checks)
    sender = fake.new_sender(intent.owner, intent.node)
    run = core.start(core.consume(grant, sender, checks), checks)
    core.request_release(grant)
    core.fence(grant)
    fake.finish(intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
    proof = core.reconcile_external(grant)
    assert proof.stop == "STOP_CONFIRMED" and proof.closed_and_drained
    active = replace(proof, execution="RUNNING", stop=None, closed_and_drained=False)
    return state, fake, core, grant, run, active


def snapshot(state, fake, core, grant):
    owner, intent = state.snapshot(grant.intent.task)
    return {"owner": owner["state"], "blocked": intent["blocked"], "execution": intent["execution"],
            "stop": intent["stop"], "drained": intent["drained"],
            "kinds": [row["kind"] for row in state.journal()],
            "unconfirmed": len(core._unconfirmed_evidence), "fake_counts": list(fake.counts())}


def acquired_before_release(path):
    state, fake, core, grant, _, active = setup(path)
    reached, unblock = Signal(), Signal()
    trace = []
    original = core._persist_evidence

    def staged(g, observation, write):
        # Python has already returned from FakeStarter.observe when this hook runs.
        assert observation == active
        trace.append("bound_running_returned_to_core")
        reached.set()
        wait(unblock)
        trace.append("enter_original_evidence_processing")
        return original(g, observation, write)

    with patch.object(fake, "observe", return_value=active), patch.object(core, "_persist_evidence", staged):
        with ThreadPoolExecutor(max_workers=1) as pool:
            job = pool.submit(result, lambda: core.reconcile_external(grant))
            try:
                wait(reached)
                middle = snapshot(state, fake, core, grant)
                release = result(lambda: core.release(grant, "release-during-intake"))
                trace.append("release_returned_" + str(release["status"]))
                after_release = snapshot(state, fake, core, grant)
            finally:
                unblock.set()
            evidence = job.result(timeout=WAIT)
            trace.append("evidence_returned_" + str(evidence["status"]))
    final = snapshot(state, fake, core, grant)
    lost = (release["status"] == "RETURNED" and evidence["status"] == "Denied"
            and final["owner"] == "RELEASED" and "ACTIVE_AFTER_STOP_CONFLICT" not in final["kinds"])
    assert middle["owner"] == "RELEASE_PENDING" and middle["unconfirmed"] == 0
    assert middle["fake_counts"] == final["fake_counts"] == [1, 1]
    return {"id":"R03-T06-ACQUIRED", "trace":trace, "before":middle, "after_release":after_release,
            "final":final,"release":release,"evidence":evidence,
            "bounded_safety_assertion":"FAIL" if lost else "NOT_REPRODUCED"}


def controls(path, release_first):
    state, fake, core, grant, _, active = setup(path)
    with patch.object(fake, "observe", return_value=active) as entry:
        if release_first:
            release = result(lambda: core.release(grant, "released-before-observation"))
            evidence = result(lambda: core.reconcile_external(grant))
            assert release["status"] == "RETURNED" and evidence["status"] == "Denied"
            assert entry.call_count == 0
        else:
            evidence = result(lambda: core.reconcile_external(grant))
            release = result(lambda: core.release(grant, "evidence-completed-first"))
            assert evidence["status"] == "CONFLICT" and release["status"] == "Denied"
            assert entry.call_count == 1
    final = snapshot(state, fake, core, grant)
    assert final["owner"] == ("RELEASED" if release_first else "RELEASE_PENDING")
    assert final["blocked"] == (0 if release_first else 1)
    return {"id":"CONTROL-RELEASE-FIRST" if release_first else "CONTROL-EVIDENCE-FIRST",
            "evidence":evidence,"release":release,"observe_calls":entry.call_count,"final":final}


def p01(path):
    state, fake, core, grant, run, _ = setup(path)
    with sqlite3.connect(path) as db:
        db.execute("CREATE TRIGGER test_rollback BEFORE INSERT ON journal WHEN "
                   "NEW.kind='CROSS_SOURCE_TERMINAL_CONFLICT' BEGIN SELECT RAISE(ABORT,'review-rollback'); END")
    rollback, allow_exception, release_called = Signal(), Signal(), Signal()
    event = Event(grant, run, "p01", 2, "FAILED")
    original = state._event

    def paused(event):
        try:
            return original(event)
        except StoreUnavailable:
            rollback.set()
            wait(allow_exception)
            raise

    def release_op():
        release_called.set()
        return result(lambda: core.release(grant, "competing-release"))

    with patch.object(state, "_event", paused):
        with ThreadPoolExecutor(max_workers=2) as pool:
            evidence_job = pool.submit(result, lambda: core.record_event(event))
            try:
                wait(rollback)
                mid = snapshot(state, fake, core, grant)
                release_job = pool.submit(release_op)
                wait(release_called)
            finally:
                allow_exception.set()
            evidence = evidence_job.result(timeout=WAIT)
            release = release_job.result(timeout=WAIT)
    after = snapshot(state, fake, core, grant)
    assert mid["unconfirmed"] == 0 and mid["owner"] == "RELEASE_PENDING"
    assert evidence["status"] == "StoreUnavailable" and release["status"] == "Denied"
    assert "needs reconciliation" in release["detail"] and after["unconfirmed"] == 1
    assert after["owner"] == "RELEASE_PENDING" and after["blocked"] == 0
    assert "RELEASED" not in after["kinds"]
    with sqlite3.connect(path) as db:
        db.execute("DROP TRIGGER test_rollback")
    assert core.record_event(event) == "CONFLICT"
    exact_retry = snapshot(state, fake, core, grant)
    assert exact_retry["blocked"] == 1 and exact_retry["unconfirmed"] == 0
    return {"id":"AGY2-P01-INDEPENDENT","during_rollback":mid,"release":release,
            "evidence":evidence,"after":after,"after_exact_retry":exact_retry}


def p02_ordering(path):
    state, fake, core, grant, run, _ = setup(path)
    before_transaction, evidence_requested, return_from_release = Signal(), Signal(), Signal()
    event = Event(grant, run, "p02", 2, "FAILED")
    original = state._release
    original_event = state._event
    trace = []

    def paused(g, decision, *, fault=None):
        trace.append("release_entered_store_transaction_boundary")
        before_transaction.set()
        wait(return_from_release)
        original(g, decision, fault=fault)
        trace.append("release_committed")

    def event_path(ev):
        trace.append("event_requested")
        evidence_requested.set()
        return result(lambda: core.record_event(ev))

    def observed_event(ev):
        trace.append("evidence_entered_store")
        return original_event(ev)

    with patch.object(state, "_release", paused), patch.object(state, "_event", observed_event):
        with ThreadPoolExecutor(max_workers=2) as pool:
            release_job = pool.submit(result, lambda: core.release(grant, "release-orders-first"))
            try:
                wait(before_transaction)
                event_job = pool.submit(event_path, event)
                wait(evidence_requested)
            finally:
                return_from_release.set()
            release, evidence = release_job.result(timeout=WAIT), event_job.result(timeout=WAIT)
    assert trace.index("release_committed") < trace.index("evidence_entered_store")
    assert release["status"] == "RETURNED" and evidence["status"] == "STALE"
    final = snapshot(state, fake, core, grant)
    assert final["owner"] == "RELEASED" and final["unconfirmed"] == 0
    return {"id":"AGY2-P02-ORDERING","trace":trace,"release":release,"evidence":evidence,"final":final}


def nonstorage_exception(path):
    state, fake, core, grant, run, _ = setup(path)
    event = Event(grant, run, "error-propagation", 2, "FAILED")
    with patch.object(state, "_event", side_effect=ValueError("synthetic unexpected callback error")):
        evidence = result(lambda: core.record_event(event))
    after = snapshot(state, fake, core, grant)
    assert evidence["status"] == "ValueError" and after["unconfirmed"] == 0
    release = result(lambda: core.release(grant, "no-storage-error"))
    assert release["status"] == "RETURNED"
    return {"id":"NONSTORAGE-EXCEPTION","evidence":evidence,"release":release,
            "final":snapshot(state, fake, core, grant)}


if __name__ == "__main__":
    cases = [acquired_before_release, lambda p: controls(p, True), lambda p: controls(p, False),
             p01, p02_ordering, nonstorage_exception]
    output = []
    for case in cases:
        with TemporaryDirectory(prefix="review003-") as directory:
            output.append(case(Path(directory) / "state.db"))
    print(json.dumps(output, indent=2))
