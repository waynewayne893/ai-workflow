"""Independent bounded checks on the synthetic Core and local SQLite."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event as Signal
from unittest.mock import patch
import json
import sqlite3
import sys

from atomic_state import AtomicState, CommitUnknown, Denied, Event, Intent, StoreUnavailable, Task
from mock import Checks, Core, FakeStarter

WAIT = 4


def capture(call):
    try:
        result = call()
        return {"status": getattr(result, "outcome", result) if result is not None else "RETURNED"}
    except (Denied, StoreUnavailable, CommitUnknown, RuntimeError, ValueError) as exc:
        return {"status": type(exc).__name__, "detail": str(exc)}


def wait(signal):
    if not signal.wait(WAIT):
        raise TimeoutError("synchronization timed out")


def env(db):
    state = AtomicState.create(db, {"pool": 2})
    fake = FakeStarter()
    core = Core(state, fake)
    intent = Intent(Task("test-project", "one"), "work", 1, "synthetic/repo#1", "mock-node", "core",
                    "mock-owner", "dispatch-one", "synthetic-input", "synthetic-payload",
                    "synthetic-auth", "synthetic-accept", "pool")
    checks = Checks(intent.authorization_ref, checkpoint_verified=True)
    sender = fake.new_sender(intent.owner, intent.node)
    return state, fake, core, intent, checks, sender


def launched(core, intent, checks, sender, version=0):
    grant = core.claim(intent, version, checks)
    run = core.start(core.consume(grant, sender, checks), checks)
    return grant, run


def stopped(core, fake, grant):
    core.request_release(grant)
    core.fence(grant)
    fake.finish(grant.intent.dispatch_id, execution="SUCCEEDED", children_stopped=True)
    proof = core.reconcile_external(grant)
    assert proof.execution == "SUCCEEDED" and proof.stop == "STOP_CONFIRMED" and proof.closed_and_drained
    return proof


def state_of(state, fake, core, g):
    owner, intent = state.snapshot(g.intent.task)
    return {"ownership": owner["state"], "dispatch": owner["dispatch_id"], "execution": intent["execution"],
            "stop": intent["stop"], "blocked": intent["blocked"], "drained": intent["drained"],
            "active": sum(x == g for x in core._active_evidence.values()),
            "unconfirmed": sum(x == g for x, _ in core._unconfirmed_evidence),
            "kinds": [j["kind"] for j in state.journal() if j["dispatch_id"] == g.intent.dispatch_id],
            "fake": list(fake.counts())}


def exception_after_admission(db, entry):
    state, fake, core, intent, checks, sender = env(db)
    grant, run = launched(core, intent, checks, sender)
    proof = stopped(core, fake, grant)
    counter = replace(proof, execution="RUNNING", stop=None, closed_and_drained=False)
    event = Event(grant, run, "terminal-disagreement", 9, "FAILED")
    taken = []
    original = state._block

    def interrupted(transaction, dispatch, kind, detail=""):
        # The genuine local transaction has already recognized and staged the conflict.
        original(transaction, dispatch, kind, detail)
        taken.append({"kind":kind,"detail":json.loads(detail),
                      "active_while_writing":sum(x==grant for x in core._active_evidence.values())})
        raise RuntimeError("synthetic processing interruption after staging conflict")

    call = {"reconcile": lambda: core.reconcile_external(grant),
            "cancel": lambda: core.cancel(grant),
            "event": lambda: core.record_event(event)}[entry]
    with patch.object(fake,"observe",return_value=counter), patch.object(state,"_block",side_effect=interrupted):
        outcome=capture(call)
    old=state_of(state,fake,core,grant)
    assert outcome["status"]=="RuntimeError" and len(taken)==1 and taken[0]["active_while_writing"]==1
    assert old["ownership"]=="RELEASE_PENDING" and old["execution"]=="SUCCEEDED" and old["stop"]=="STOP_CONFIRMED"
    assert taken[0]["kind"] not in old["kinds"]  # SQLite rolled back the entire write.
    release=capture(lambda: core.release(grant,"try-release-after-interruption"))
    after=state_of(state,fake,core,grant)
    next_run=None
    if release["status"]=="RETURNED":
        assert after["ownership"]=="RELEASED" and after["blocked"]==0
        _,next_run=launched(core,replace(intent,dispatch_id="dispatch-two",attempt=2),checks,sender,version=1)
        assert next_run=="run-2"
    return {"id":"C04-after-admission-"+entry, "processing":outcome,"attempted_conflict":taken,
            "after_interruption":old,"release":release,"after_release":after,
            "successor":next_run,"fake_final":list(fake.counts()),
            "bounded_safety":"FAIL" if next_run else "HELD"}


def exception_before_acquisition(db):
    state, fake, core, intent, checks, sender = env(db)
    grant,_=launched(core,intent,checks,sender)
    stopped(core,fake,grant)
    with patch.object(fake,"observe",side_effect=ValueError("before any observation returned")):
        outcome=capture(lambda: core.reconcile_external(grant))
    after=state_of(state,fake,core,grant)
    assert outcome["status"]=="ValueError" and after["active"]==after["unconfirmed"]==0
    assert capture(lambda: core.release(grant,"valid-proof"))["status"]=="RETURNED"
    return {"id":"C04-before-acquisition-control","outcome":outcome,"before_release":after,
            "final":state_of(state,fake,core,grant)}


def true_release_first(db):
    state,fake,core,intent,checks,sender=env(db)
    grant,run=launched(core,intent,checks,sender)
    stopped(core,fake,grant)
    core.release(grant,"release-first")
    next_g,next_run=launched(core,replace(intent,dispatch_id="dispatch-two",attempt=2),checks,sender,1)
    with patch.object(fake,"observe",wraps=fake.observe) as observe, patch.object(fake,"cancel",wraps=fake.cancel) as cancel:
        results=[capture(lambda: core.reconcile_external(grant)),capture(lambda: core.cancel(grant))]
        assert [x["status"] for x in results]==["Denied","Denied"]
        assert observe.call_count==cancel.call_count==0
        calls={"observe":observe.call_count,"cancel":cancel.call_count}
    event=capture(lambda: core.record_event(Event(grant,run,"late",9,"FAILED")))
    after=state_of(state,fake,core,next_g)
    assert event["status"]=="STALE" and after["blocked"]==0 and after["execution"]=="RUNNING"
    assert after["fake"]==[2,2]
    return {"id":"C02-release-first","old_external_calls":calls,"old_event":event,"next_run":next_run,"final":after}


def token_and_liveness(db):
    state,fake,core,intent,checks,sender=env(db)
    grant,_=launched(core,intent,checks,sender)
    proof=stopped(core,fake,grant)
    other,_=launched(core,replace(intent,task=Task("test-project","independent"),dispatch_id="other"),checks,sender)
    stopped(core,fake,other)
    arrived=[Signal(),Signal()]
    resume=[Signal(),Signal()]
    original=fake.observe
    # The real SQLite context is recorded per thread; public Fake calls must not be entered inside it.
    from threading import local, Lock
    thread_depth=local()
    mutex=Lock()
    order=[]
    orig_transaction=state._transaction
    @contextmanager
    def counted(**kwargs):
        depth=getattr(thread_depth,"write",0)
        thread_depth.write=depth+bool(kwargs.get("write",False))
        try:
            with orig_transaction(**kwargs) as txn:
                yield txn
        finally:
            thread_depth.write=depth
    def observed(g):
        assert not getattr(thread_depth,"write",0)
        if g!=grant:
            return original(g)
        with mutex:
            n=len(order)
            order.append(n)
        arrived[n].set()
        wait(resume[n])
        return proof
    rows=[]
    with patch.object(fake,"observe",side_effect=observed),patch.object(state,"_transaction",counted):
        with ThreadPoolExecutor(max_workers=2) as pool:
            j1=pool.submit(core.reconcile_external,grant)
            try:
                wait(arrived[0])
                j2=pool.submit(core.reconcile_external,grant)
                wait(arrived[1])
                rows.append(state_of(state,fake,core,grant))
                assert rows[0]["active"]==2
                # A different grant can acquire the evidence lock while both external reads wait.
                assert core.reconcile_external(other).outcome=="MATCHED"
                core.release(other,"unrelated-progress")
                assert state.snapshot(other.intent.task)[0]["state"]=="RELEASED"
                assert capture(lambda:core.release(grant,"still-active"))["status"]=="Denied"
                resume[0].set()
                assert j1.result(timeout=WAIT).outcome=="MATCHED"
                rows.append(state_of(state,fake,core,grant))
                assert rows[1]["active"]==1
                assert capture(lambda:core.release(grant,"still-one"))["status"]=="Denied"
            finally:
                for s in resume: s.set()
            assert j2.result(timeout=WAIT).outcome=="MATCHED"
    assert state_of(state,fake,core,grant)["active"]==0
    core.release(grant,"both-finished")
    return {"id":"C04-C07-token-and-liveness","trace":rows,"unrelated":"RELEASED",
            "final":state_of(state,fake,core,grant),"threads":"completed"}


def storage_handoff(db):
    state,fake,core,intent,checks,sender=env(db)
    grant,run=launched(core,intent,checks,sender)
    proof=stopped(core,fake,grant)
    current=replace(proof,execution="RUNNING",stop=None,closed_and_drained=False)
    with sqlite3.connect(db) as c:
        c.execute("CREATE TRIGGER review_abort BEFORE INSERT ON journal WHEN "
                  "NEW.kind='ACTIVE_AFTER_STOP_CONFLICT' BEGIN SELECT RAISE(ABORT,'review-failure'); END")
    with patch.object(fake,"observe",return_value=current):
        assert capture(lambda:core.reconcile_external(grant))["status"]=="StoreUnavailable"
    rows=[state_of(state,fake,core,grant)]
    ev=Event(grant,run,"terminal-ack",9,"FAILED")
    original=state._event
    def committed(e):
        assert original(e)=="CONFLICT"
        raise CommitUnknown("synthetic response dropped after conflict committed")
    with patch.object(state,"_event",committed):
        assert capture(lambda:core.record_event(ev))["status"]=="CommitUnknown"
    rows.append(state_of(state,fake,core,grant))
    assert [r["unconfirmed"] for r in rows]==[1,2]
    assert rows[0]["active"]==rows[1]["active"]==0 and rows[1]["blocked"]==1
    assert "needs reconciliation" in capture(lambda:core.release(grant,"before-retry"))["detail"]
    assert core.reconcile_external(grant).outcome=="CONFLICT"  # Different observation cannot clear either.
    assert state_of(state,fake,core,grant)["unconfirmed"]==2
    with sqlite3.connect(db) as c:
        c.execute("DROP TRIGGER review_abort")
    with patch.object(fake,"observe",return_value=current):
        assert core.reconcile_external(grant).outcome=="CONFLICT"
    assert state_of(state,fake,core,grant)["unconfirmed"]==1
    assert core.record_event(ev)=="DUPLICATE"
    final=state_of(state,fake,core,grant)
    assert final["unconfirmed"]==0 and final["blocked"]==1
    assert capture(lambda:core.release(grant,"durable-conflict"))["status"]=="Denied"
    return {"id":"C06-rollback-commit-unknown-exact-retry","unconfirmed_after_each_failure":rows,"final":final}


def acquired_first(db):
    state,fake,core,intent,checks,sender=env(db)
    grant,_=launched(core,intent,checks,sender)
    proof=stopped(core,fake,grant)
    active=replace(proof,execution="RUNNING",stop=None,closed_and_drained=False)
    acquired,proceed=Signal(),Signal()
    original=core._persist_evidence
    def paused(g,obs,write):
        assert obs==active
        acquired.set()
        wait(proceed)
        return original(g,obs,write)
    with patch.object(fake,"observe",return_value=active),patch.object(core,"_persist_evidence",paused):
        with ThreadPoolExecutor(max_workers=1) as pool:
            work=pool.submit(core.reconcile_external,grant)
            try:
                wait(acquired)
                mid=state_of(state,fake,core,grant)
                release=capture(lambda:core.release(grant,"consider-acquired-evidence"))
            finally:
                proceed.set()
            observed=work.result(timeout=WAIT)
    assert release["status"]=="Denied" and "in progress" in release["detail"]
    assert mid["active"]==1 and mid["ownership"]=="RELEASE_PENDING" and mid["blocked"]==0
    assert observed.outcome=="CONFLICT"
    successor=capture(lambda:core.claim(replace(intent,dispatch_id="dispatch-two",attempt=2),1,checks))
    final=state_of(state,fake,core,grant)
    assert successor["status"]=="Denied" and final["fake"]==[1,1]
    assert final["ownership"]=="RELEASE_PENDING" and final["blocked"]==1
    assert "ACTIVE_AFTER_STOP_CONFLICT" in final["kinds"]
    return {"id":"C01-acquired-before-persistence","paused":mid,"release":release,
            "evidence":observed.outcome,"successor":successor,"final":final}


def start_entry_phases(db):
    state,fake,core,intent,checks,sender=env(db)
    grant=core.claim(intent,0,checks)
    permit=core.consume(grant,sender,checks)
    pre,proceed=Signal(),Signal()
    def before_submit():
        pre.set()
        wait(proceed)
    with ThreadPoolExecutor(max_workers=1) as pool:
        work=pool.submit(capture,lambda:core.start(permit,checks,before_submit=before_submit))
        try:
            wait(pre)
            at_hook=state_of(state,fake,core,grant)
            core.request_release(grant)
            core.fence(grant)
            assert core.reconcile_external(grant).outcome=="NOT_STARTED_CONFIRMED"
            core.release(grant,"before-submission")
        finally:
            proceed.set()
        old_start=work.result(timeout=WAIT)
    assert at_hook["active"]==0 and at_hook["fake"]==[0,0]
    assert old_start["status"]=="Denied" and fake.counts()[1]==0
    second=replace(intent,dispatch_id="dispatch-two",attempt=2)
    successor=core.claim(second,1,checks)
    token=core.consume(successor,sender,checks)
    accepted,allow=Signal(),Signal()
    original=fake.submit
    def after_actual_submit(*args,**kwargs):
        observation=original(*args,**kwargs)
        accepted.set()
        wait(allow)
        return observation
    with patch.object(fake,"submit",side_effect=after_actual_submit):
        with ThreadPoolExecutor(max_workers=1) as pool:
            work=pool.submit(core.start,token,checks)
            try:
                wait(accepted)
                submitted=state_of(state,fake,core,successor)
                release=capture(lambda:core.release(successor,"during-submission"))
            finally:
                allow.set()
            run=work.result(timeout=WAIT)
    assert submitted["active"]==1 and submitted["fake"][1]==1
    assert release["status"]=="Denied" and "in progress" in release["detail"]
    assert run=="run-1" and state_of(state,fake,core,successor)["execution"]=="RUNNING"
    return {"id":"C05-start-before-hook-vs-submitted","before_submit":at_hook,"obsolete_start":old_start,
            "accepted":submitted,"release_after_submit":release,"valid_run":run}


if __name__=="__main__":
    results=[]
    cases=[lambda p:exception_after_admission(p,"reconcile"),
           lambda p:exception_after_admission(p,"cancel"),lambda p:exception_after_admission(p,"event"),
           exception_before_acquisition,true_release_first,token_and_liveness,storage_handoff,
           acquired_first,start_entry_phases]
    for test in cases:
        with TemporaryDirectory(prefix="review004-") as d:
            results.append(test(Path(d)/"state.db"))
    print(json.dumps(results,indent=2,sort_keys=True))
