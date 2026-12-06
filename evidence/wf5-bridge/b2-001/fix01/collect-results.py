import json
import re
from pathlib import Path

root = Path(__file__).resolve().parent

def cases(name, prefixes):
    rows = []
    for line in (root/name).read_text().splitlines():
        for prefix in prefixes:
            marker = '# ' + prefix + ' '
            if line.startswith(marker):
                rows.append(json.loads(re.sub(r'\\([\\#])',r'\1',line[len(marker):])))
    return rows

old = cases('original-42.tap',['B2_RESULT'])
runs = [cases(f'repro-{n}.tap',['B2_RESULT','FIX01_RESULT']) for n in (1,2)]
assert len(old)==42 and all(len(rows)==67 for rows in runs)
assert len({x['name'] for x in runs[0]})==67 and runs[0]==runs[1]
original_counts = {x['name']:x['counters'] for x in old}
assert original_counts == {x['name']:x['counters'] for x in runs[0] if x['name'].startswith('B2-')}
for n in (1,2):
    assert (root/f'repro-{n}.exit').read_text().strip()=='0'
    raw = (root/f'repro-{n}.tap').read_text()
    assert re.search(r'^# tests 67$',raw,re.M) and re.search(r'^# fail 0$',raw,re.M)
    assert len(re.findall(r'child_process_exit":(?:71|72)',raw))==3
assert json.loads((root/'baseline-exit.json').read_text())=={'b2_original':0,'agy_counterexamples':0}
fields = ('start_request_count','created_instance_count','blocked_operation_count','journal_recovery_count','side_effect_count')
totals = {key:sum(x['counters'][key] for x in runs[0]) for key in fields}
totals['max_concurrent_instances'] = max(x['counters']['max_concurrent_instances'] for x in runs[0])
report = {'node':'v24.22.3','original_b2':{'tests':42,'passed':42},'original_agy':{'tests':10,'passed':10,
    'meaning':'original defect reproduction, not safety acceptance'},
    'original_42_counts_unchanged':True,'per_round_totals':totals,'rounds_equal':True,
    'rounds':[{'tap':f'repro-{n}.tap','stderr':f'repro-{n}.stderr','exit_code':0,'cases':r} for n,r in enumerate(runs,1)]}
(root/'test-results.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(totals))
