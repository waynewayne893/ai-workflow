from collections import Counter
import json
from pathlib import Path
import re
import sys

root=Path(__file__).resolve().parent
fix02=Path(sys.argv[1])
def load(path):
    return json.loads(path.read_text())
def raw(name):
    return (root/name).read_text()

def counts(name):
    text=raw(name)
    old=re.findall(r'^FAKE_STARTER test=(\S+) calls=(\d+) launches=(\d+) class=(\S+)$',text,re.M)
    new=[json.loads(x.split(' ',1)[1]) for x in text.splitlines() if x.startswith(('FIX02_CASE ', 'FIX03_CASE '))]
    return ({a:{'calls':int(b),'launches':int(c),'class':d} for a,b,c,d in old},new)

first,second=[counts(f'repro-{n}.stdout') for n in (1,2)]
assert first==second
old=first[0]
base=load(fix02/'test-results.json')
assert old==base['original_tests'] and len(old)==50
new02,new03=[[r for r in first[1] if r['test'].startswith(prefix)] for prefix in ('test_T','test_F03_')]
assert (len(new02),len(new03))==(18,8)
assert new02==base['rounds'][0]['new_cases']
for n in (1,2):
    assert raw(f'repro-{n}.exit').strip()=='0'
    stderr=raw(f'repro-{n}.stderr')
    assert re.search(r'^Ran 76 tests',stderr,re.M) and re.search(r'^OK$',stderr,re.M)
    assert 'Exception in thread' not in stderr and 'timed out' not in stderr
rows=load(root/'all-nested-counts.json')['cases']
measured={}
for group,logs,by_module in [('original',list(old.values()),'test_atomic_state'),('fix02',new02,'test_fix02'),('fix03',new03,'test_fix03')]:
    cases=[v for name,v in rows.items() if name.startswith(by_module+'.')]
    assert len(logs)==len(cases)
    measured[group]=dict(tests=len(logs),logged_calls=sum(x["calls"] for x in logs),
        logged_launches=sum(x["launches"] for x in logs),
        measured_calls=sum(x.get("submit",0) for x in cases),
        measured_launches=sum(x.get("created",0) for x in cases))

def scrub(x):
    if isinstance(x,dict): return {k:scrub(v) for k,v in x.items() if k not in {'epoch','elapsed_seconds','runtime_epoch','sender','admission_id','observed_at'}}
    if isinstance(x,list): return [scrub(v) for v in x]
    return re.sub(r'\b[a-f0-9]{32}\b','<synthetic-id>',x) if isinstance(x,str) else x

a,b=[{x['id']:x for x in load(path)['scenarios']} for path in (fix02/'agy-after.json',root/'agy001-fix03.json')]
assert len(a)==len(b)==28 and list(a)==list(b)
history=[dict(id=k,summary_matches=(scrub(a[k]['summary'])==scrub(b[k]['summary'])),
              fix02=scrub(a[k]['summary']),fix03=scrub(b[k]['summary'])) for k in a]
assert all(x['summary_matches'] for x in history)
for k in ('D05-02','D05-03','D05-04'):
    s=b[k]['state']
    assert (s['fake_intake_calls'],s['created_synthetic_instances'])==(1,1)
    v=s['snapshots']['project:task']
    assert v['owner']['state']=='RELEASE_PENDING' and v['owner']['dispatch_id']=='dispatch-1'
    assert v['intent']['blocked']==1
assert all(not row['release_ok'] for row in b['D06-C2']['summary'].values())

mutation={}
for k in ('base-fix02','unindent-release','unindent-release-repeat'):
    stderr=raw(f'mutation-{k}.stderr')
    mutation[k]={'exit':int(raw(f'mutation-{k}.exit')),'failed':re.findall(r'^FAIL: (test_F03_\d+)',stderr,re.M),
                 'uncaught_thread_exception':'Exception in thread' in stderr}
report={'runs':[{ 'round':n,'exit':0,'tests':76,'pass':76 } for n in (1,2)],
        'counts':measured,'AGY001_semantic_summary_matches':sum(x['summary_matches'] for x in history),
        'mutation':mutation,'focus':[{k:v for k,v in row.items() if k in {'id','trace','bounded_safety_assertion'}}
                                     for row in load(root/'same-core-results.json')]}
(root/'run-results.json').write_text(json.dumps(report,indent=2)+'\n')
(root/'agy001-comparison.json').write_text(json.dumps(history,indent=2,ensure_ascii=False)+'\n')
print(json.dumps(report['counts'],indent=2))
