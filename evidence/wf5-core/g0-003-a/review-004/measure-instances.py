"""Regression measurement for trusted in-process Fake boundaries."""
from collections import Counter
import json
from pathlib import Path
import sys
from threading import Lock
import unittest
from unittest.mock import patch
from mock import FakeStarter

gate=Lock()
summary={}
touched=set()
constructed=set()
counts=Counter()
peak=Counter()
by_fake_peak={}
by_task_peak={}
submit,start,finish,construct=FakeStarter.submit,FakeStarter._start,FakeStarter.finish,FakeStarter.__init__

def created_fake(self,*args,**kwargs):
    construct(self,*args,**kwargs)
    with gate:
        constructed.add(self)

def submit_count(self,*args,**kwargs):
    with gate:
        counts["submit"]+=1
        touched.add(self)
    return submit(self,*args,**kwargs)

def sample(fake, point):
    # Caller has the Fake's own lock. Active includes unresolved descendants.
    active=Counter(r.request.grant.intent.task for r in fake._runs if not(r.parent_stopped and r.children_stopped))
    with gate:
        counts[point]+=1
        total=sum(active.values())
        peak["per_fake"]=max(peak["per_fake"],total)
        by_fake_peak[fake]=max(by_fake_peak.get(fake,0),total)
        for task,n in active.items():
            key=(fake,task)
            by_task_peak[key]=max(by_task_peak.get(key,0),n)
            peak["per_task_per_fake"]=max(peak["per_task_per_fake"],n)

def start_count(self,*args,**kwargs):
    run=start(self,*args,**kwargs)
    with gate:
        counts["created"]+=1
        touched.add(self)
    sample(self,"creation_samples")
    return run

def finish_sample(self,*args,**kwargs):
    result=finish(self,*args,**kwargs)
    with self._lock:
        sample(self,"finish_samples")
    return result

class Result(unittest.TextTestResult):
    def startTest(self,test):
        with gate:
            for obj in (touched,constructed,counts,peak,by_fake_peak,by_task_peak): obj.clear()
        super().startTest(test)
    def stopTest(self,test):
        with gate:
            summary[test.id()]={**counts,"fake_instances_touched":len(touched),"fake_constructed":len(constructed),
                                  "max_active_per_fake":peak["per_fake"],
                                  "max_active_per_task_per_fake":peak["per_task_per_fake"]}
        super().stopTest(test)

with patch.object(FakeStarter,"__init__",created_fake),patch.object(FakeStarter,"submit",submit_count), \
     patch.object(FakeStarter,"_start",start_count),patch.object(FakeStarter,"finish",finish_sample):
    result=unittest.TextTestRunner(resultclass=Result,verbosity=2).run(unittest.defaultTestLoader.discover("."))
totals={k:sum(x.get(k,0) for x in summary.values()) for k in
        ("submit","created","fake_instances_touched","fake_constructed","creation_samples","finish_samples")}
control=[x for n,x in summary.items() if ".test_N0" not in n]
maxima={key:max(v[key] for v in control) for key in ("max_active_per_fake","max_active_per_task_per_fake")}
output={"tests":result.testsRun,"totals":totals,"controlled_maxima":maxima,"cases":summary,
        "scope":"single process; nested fixtures; actual create and finish samples; partitioned by Fake and Task"}
Path(sys.argv[1]).write_text(json.dumps(output,indent=2)+"\n")
sys.exit(0 if result.wasSuccessful() else 1)
