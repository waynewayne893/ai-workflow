import collections
import hashlib
import json
import pathlib
import re

root = pathlib.Path(__file__).resolve().parents[1]
ev = root / 'evidence'
counts = ['start_request_count','created_instance_count','active_instance_count',
          'blocked_operation_count','journal_recovery_count','side_effect_count']

def parse(path):
    content = path.read_text()
    rows = [
        json.loads(re.sub(r'\\([\\#])', r'\1', line.split('B2_RESULT ', 1)[1]))
        for line in content.splitlines() if line.startswith('# B2_RESULT ')
    ]
    summary = {k: int(re.search(r'^# '+k+r' (\d+)$',content,re.M).group(1))
               for k in ['tests','pass','fail','cancelled','skipped','todo']}
    groups = collections.Counter(x['name'].split()[0] for x in rows)
    assert set(groups) == {f'B2-T{i:02}' for i in range(1,20)}
    assert summary == dict(tests=len(rows), **{'pass':len(rows),'fail':0,'cancelled':0,'skipped':0,'todo':0})
    aggregate = {k:sum(x['counters'][k] for x in rows) for k in counts}
    aggregate['max_concurrent_instances'] = max(x['counters']['max_concurrent_instances'] for x in rows)
    return dict(summary=summary, groups=dict(sorted(groups.items())), aggregate=aggregate, cases=rows)

def put(name,data):
    (ev/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')

one,two = [parse(ev/f'repro-{n}.tap') for n in (1,2)]
assert one == two, 'reproductions disagree'
sha = hashlib.sha256((root/'WF5-BR-B2-001.patch').read_bytes()).hexdigest()
put('test-results.json', dict(patch_sha256=sha,node_version='v24.22.3',rounds_identical=True,
    scope='Per scenario, per isolated ledger and journal. Total sums independent scenarios, maximum is per key.',
    rounds=[dict(run=n,raw_report=f'repro-{n}.tap',**v) for n,v in [(1,one),(2,two)]]))
put('restart-evidence.json', {'rounds':[dict(run=n,cases=[x for x in v['cases'] if x['name'].startswith('B2-T15')])
    for n,v in [(1,one),(2,two)]],
    'classification':{'T15':'actual child process exit plus parent readback',
                      'T02/T05':'same process reopen of persistent state'}})
put('fault-evidence.json', {'first_failure': {'log':'initial.tap','tests':42,'pass':40,'fail':2,
  'corrections':{'T05':'Expect one request and zero instantiated runs on in-flight injection.',
                 'T11':'Expect reconciliation conflict to persist after independently observed stop.'}},
  'fault_scenarios':[x for x in one['cases'] if x['name'].split()[0] in
     ['B2-T02','B2-T03','B2-T05','B2-T06','B2-T07','B2-T11','B2-T13','B2-T15','B2-T16','B2-T18']],
  'counts_per_round':one['aggregate']})
print(sha)
print(json.dumps(one['aggregate']))
print(json.dumps(one['groups']))
