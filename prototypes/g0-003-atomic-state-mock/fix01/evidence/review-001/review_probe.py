
from tempfile import TemporaryDirectory
from pathlib import Path
from dataclasses import replace
from atomic_state import AtomicState, Intent, Task, Event, Denied
from mock import Core, FakeStarter, Checks

def setup(path):
    s=AtomicState.create(Path(path)/"s.db",{"slot":2})
    f=FakeStarter(); c=Core(s,f)
    i=Intent(Task("project","task"),"implementation",1,"synth#1","codex-mock","core","engineer","d1","input","fingerprint","auth","criteria","slot")
    k=Checks("auth"); g=c.claim(i,0,k); sender=f.new_sender("engineer","codex-mock")
    return s,f,c,i,k,g,sender
def attempt(fn):
    try: return fn()
    except Exception as e: return type(e).__name__+": "+str(e)
def snapshot(s,i):
    o,r=s.snapshot(i.task)
    return {k:r[k] for k in ["blocked","execution","resolution","stop","drained"]}|{"owner":o["state"]}
for case in ["F01-cross-key","F01-wrong-version","F02-lower-terminal","F02-lower-running","F03-unknown-after-proof","F04-conflict-after-send-check"]:
    with TemporaryDirectory() as t:
        s,f,c,i,k,g,sender=setup(t)
        print("\n",case)
        if case.startswith("F01"):
            changed=replace(i,request_fingerprint="different",task=Task("project","other")) if case.endswith("key") else replace(i,request_fingerprint="different")
            print("claim collision:",attempt(lambda:c.claim(changed,0 if case.endswith("key") else 99,k)))
            print("original",snapshot(s,i))
            print("original start",attempt(lambda:c.start(c.consume(g,sender,k),k)))
            print("journal",[r["kind"] for r in s.journal()])
        elif case.startswith("F02"):
            run=c.start(c.consume(g,sender,k),k)
            print("first",c.record_event(Event(g,run,"e5",5,"SUCCEEDED")))
            print("second",c.record_event(Event(g,run,"e3",3,"FAILED" if case.endswith("terminal") else "RUNNING")))
            print("after event",snapshot(s,i))
            c.request_release(g); c.fence(g); f.finish("d1",execution="SUCCEEDED",children_stopped=True)
            print("observe",c.reconcile_external(g))
            print("release",attempt(lambda:c.release(g,"decision")))
            print("final",snapshot(s,i))
            print("next claim",attempt(lambda:c.claim(replace(i,attempt=2,dispatch_id="d2"),1,replace(k,checkpoint_verified=True))))
        elif case.startswith("F03"):
            run=c.start(c.consume(g,sender,k),k)
            c.request_release(g); c.fence(g); f.finish("d1",execution="SUCCEEDED",children_stopped=True)
            print("prior verified",c.reconcile_external(g))
            new=Core(s,FakeStarter())
            print("new epoch query",new.reconcile_external(g))
            print("release",attempt(lambda:new.release(g,"decision")),snapshot(s,i))
        else:
            permit=c.consume(g,sender,k)
            def collide():
                print("collision",attempt(lambda:c.claim(replace(i,request_fingerprint="different"),0,k)),snapshot(s,i))
            print("start",attempt(lambda:c.start(permit,k,before_submit=collide)))
            print("final",snapshot(s,i))
        print("fake counts",f.counts())
