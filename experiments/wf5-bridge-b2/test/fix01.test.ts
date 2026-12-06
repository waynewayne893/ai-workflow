import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { INPUT_SHA, normalize } from '../src/capabilities.ts';
import { validateDescriptor, validateEnvelope, validateFixture } from '../src/interfaces.ts';
import { digest, globalKey } from '../src/model.ts';
import type { Authorization, Task } from '../src/model.ts';
import type { NativeEvent } from '../src/events.ts';
import { checkpoint, descriptor, fixture, idem, nativeEvent, stopped, successor, task, trustCandidate } from './fixtures.ts';

type Fixture = ReturnType<typeof fixture>;
const original = Buffer.from('synthetic candidate patch');
const replaced = Buffer.from('synthetic replacement artifact');
const actions: Authorization['actions'] = ['START','RESUME','CHECKPOINT','REPLAY','CANCEL','RELEASE'];

function check(name: string, requests: number, instances: number, fn: (x: Fixture) => void) {
  test(name, () => {
    const x = fixture();
    fn(x);
    const counters = x.bridge.metrics();
    assert.equal(counters.start_request_count,requests);
    assert.equal(counters.created_instance_count,instances);
    assert.equal(counters.side_effect_count,instances);
    assert.ok(counters.max_concurrent_instances <= 1);
    assert.equal(new Set(counters.dispatch_instances).size,counters.dispatch_instances.length);
    console.log('FIX01_RESULT ' + JSON.stringify({name,counters,
      entries:x.bridge.journal.read().entries, events:x.bridge.journal.read().events.map(e =>
        ({disposition:e.disposition,source_ref:e.source_ref,event_id:e.event?.native_event_id ?? null}))}));
  });
}

function start(x: Fixture,t: Task) {
  x.approve(t);
  assert.ok(x.core.claim(t));
  const result = x.start(t);
  assert.equal(result.status,'RUNNING');
  assert.ok(result.instance_id);
  return result.instance_id;
}
function stoppedExecution(x: Fixture,t: Task,instance: string, status = 'MATCHED') {
  x.runtime.observe(instance,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,status);
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
}

function handoff(x: Fixture, register = true, commit = false) {
  const identity = commit ? {candidate_commit_sha:'a'.repeat(40)} : {};
  const first = task(identity);
  const instance = start(x,first);
  stoppedExecution(x,first,instance);
  assert.equal(x.release(first),true);
  const next = successor(identity);
  x.approve(next);
  assert.ok(x.core.claim(next));
  if (register) trustCandidate(x,first,next);
  return {first,next,cp:checkpoint(first,next),instance};
}
function noNewIntent(x: Fixture,next: Task) {
  assert.equal(x.bridge.find(next.dispatch_id),null);
  assert.equal(x.core.current(globalKey(next))?.state,'HELD');
}

check('FIX01-A01 altered bytes with original digest',1,1,x => {
  const {next,cp} = handoff(x);
  assert.equal(x.bridge.resume(next,x.projection(next),cp,() => replaced).status,'CHECKPOINT_HASH');
  noNewIntent(x,next);
});
check('FIX01-A02 paired bytes and self-declared patch digest tamper',1,1,x => {
  const {next,cp} = handoff(x);
  const changed = {...cp,candidate_digest:digest(replaced),candidate_patch_sha256:digest(replaced)};
  assert.equal(x.bridge.resume(next,x.projection(next),changed,() => assert.fail('untrusted read')).status,'CHECKPOINT_BINDING');
  noNewIntent(x,next);
});
check('FIX01-A03 fixed commit and swapped ref/digest',1,1,x => {
  const {next,cp} = handoff(x,true,true);
  const changed = {...cp,artifact_ref:'fixture:swapped',candidate_digest:digest(replaced)};
  assert.equal(x.bridge.resume(next,x.projection(next),changed,() => assert.fail('untrusted read')).status,'CHECKPOINT_BINDING');
  noNewIntent(x,next);
});
check('FIX01-A04 missing trust and self-reported verification',1,1,x => {
  const {next,cp} = handoff(x,false);
  assert.equal(x.bridge.resume(next,x.projection(next),{...cp,verified:true} as typeof cp,
    () => assert.fail('untrusted read')).status,'CHECKPOINT_TRUST_MISSING');
  noNewIntent(x,next);
});
check('FIX01-A05 wrong trusted source bound independently',1,1,x => {
  const {first,next,cp} = handoff(x,false);
  trustCandidate(x,{...first,stage:'unrelated-stage'},next);
  assert.equal(x.bridge.resume(next,x.projection(next),cp,() => assert.fail('untrusted read')).status,'CHECKPOINT_TRUST_BINDING');
  noNewIntent(x,next);
});
check('FIX01-A06 legitimate trust/claim/read and immutable record after reopen',2,2,x => {
  const {first,next,cp} = handoff(x);
  assert.throws(() => trustCandidate(x,first,next,replaced),/CANDIDATE_ALREADY_REGISTERED/);
  assert.equal(x.bridge.resume(next,x.projection(next),{...cp,authorization_ref:'other'},
    () => assert.fail('wrong approval')).status,'CHECKPOINT_BINDING');
  const reopened = x.reopen();
  const calls: string[][] = [];
  assert.equal(reopened.resume(next,x.projection(next),cp,(...args) => {calls.push(args);return original;}).status,'RUNNING');
  assert.deepEqual(calls,[[cp.artifact_ref,next.node,next.workspace]]);
  assert.equal(x.start(next).status,'DUPLICATE');
});

check('FIX01-B01 current conflict is authenticated; other task can still release',2,2,x => {
  const first = task();
  const other = task({logical_task_id:'other-task',issue_ref:'fixture/repo#202',
    dispatch_id:'dispatch-other',authorization_ref:'auth-other'});
  const id = start(x,first);
  const otherId = start(x,other);
  const e = nativeEvent(first,id,{identity_correlation:'CONFLICT',native_sequence:null});
  for (const source of [null,{...x.source}]) {
    assert.equal(x.bridge.consume(e,source).status,'HISTORY_UNVERIFIED_SOURCE');
  }
  assert.equal(x.bridge.consume({...e,observation:{...e.observation,source_ref:'claimed:other'}},x.source).status,
    'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume({...e,identity_correlation:'UNKNOWN'},x.source).status,'HISTORY_UNCORRELATED');
  assert.equal(x.bridge.consume({...e,binding:{...e.binding!,logical_task_id:other.logical_task_id}},x.source).status,'HISTORY_STALE');
  assert.equal(x.bridge.consume({...e,execution_instance_id:otherId},x.source).status,'HISTORY_STALE');
  assert.equal(x.bridge.consume({...e,runtime_epoch:'old-epoch'},x.source).status,'HISTORY_STALE');
  assert.equal(x.bridge.receipt(first.dispatch_id)?.conflict,false);
  assert.equal(x.bridge.consume(e,x.source).status,'TRUSTED_IDENTITY_CONFLICT');
  const audit = x.bridge.journal.read().events.at(-1)!;
  assert.deepEqual(audit.event,e);
  assert.equal(audit.source_ref,'fixture:event-ingress');
  assert.equal(x.bridge.receipt(first.dispatch_id)?.conflict,true);
  assert.equal(x.bridge.replay(first,x.projection(first),null).status,'REPLAY_BINDING_OR_STATE');
  stoppedExecution(x,first,id,'RECONCILIATION_CONFLICT');
  assert.equal(x.release(first),false);
  assert.equal(x.core.claim(successor()),null);
  assert.equal(x.core.current(globalKey(first))?.state,'HELD');
  assert.equal(x.bridge.receipt(other.dispatch_id)?.conflict,false);
  stoppedExecution(x,other,otherId);
  assert.equal(x.release(other),true);
});
check('FIX01-B02 authenticated old Attempt conflict does not poison successor',2,2,x => {
  const {first,next,cp,instance} = handoff(x);
  const started = x.bridge.resume(next,x.projection(next),cp,() => original);
  assert.equal(started.status,'RUNNING');
  assert.equal(x.bridge.consume(nativeEvent(first,instance,{identity_correlation:'CONFLICT'}),x.source).status,'HISTORY_STALE');
  assert.equal(x.bridge.receipt(first.dispatch_id)?.conflict,false);
  assert.equal(x.bridge.receipt(next.dispatch_id)?.conflict,false);
});
check('FIX01-B03 reconciled identity blocks replay after initial response was lost',1,1,x => {
  const t = task();
  x.approve(t);
  assert.ok(x.core.claim(t));
  assert.equal(x.bridge.start(t,x.projection(t),{launch:'response-lost'}).status,'RUNTIME_RESULT_UNKNOWN');
  const observed = x.runtime.reconcile(t);
  assert.equal(observed.kind,'MATCHED');
  if (observed.kind !== 'MATCHED') assert.fail('runtime identity required');
  assert.equal(x.bridge.consume(nativeEvent(t,observed.instance.id,{identity_correlation:'CONFLICT'}),x.source).status,
    'TRUSTED_IDENTITY_CONFLICT');
  const proof = idem(t);
  x.runtime.registerIdempotency(proof);
  assert.equal(x.bridge.replay(t,x.projection(t),proof,true).status,'REPLAY_BINDING_OR_STATE');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.ownership,'HELD');
});

for (const revoke of [['RESUME'],['CHECKPOINT'],['RESUME','CHECKPOINT'],['START'],['all']] as const) {
  check('FIX01-C after read: revoke '+revoke.join('+'),1,1,x => {
    const {next,cp} = handoff(x);
    let reads = 0;
    const result = x.bridge.resume(next,x.projection(next),cp,() => {
      reads++;
      x.approve(next,{actions:actions.filter(a => !(revoke as readonly string[]).includes(a)),
        revoked:revoke[0]==='all'});
      return original;
    });
    assert.equal(result.status,'AUTHORIZATION_OR_DEPENDENCY');
    assert.equal(reads,1);
    noNewIntent(x,next);
    assert.ok(x.bridge.journal.read().entries.some(e => e.type==='BLOCKED'
      && e.dispatch_id===next.dispatch_id && e.detail==='AUTHORIZATION_OR_DEPENDENCY'));
    assert.ok(x.bridge.journal.read().entries.some(e => e.type==='AUTHORIZATION_BOUNDARY'
      && e.dispatch_id===next.dispatch_id && (e.detail as {phase?:string})?.phase==='BEFORE_INTENT'));
  });
}
check('FIX01-C before read: START is required even when checkpoint rights exist',1,1,x => {
  const {next,cp} = handoff(x);
  x.approve(next,{actions:actions.filter(a => a!=='START')});
  assert.equal(x.bridge.resume(next,x.projection(next),cp,() => assert.fail('unauthorized read')).status,
    'AUTHORIZATION_OR_DEPENDENCY');
  noNewIntent(x,next);
});
for (const [tag,expected] of [['data','DATA_POLICY'],['dependencies','AUTHORIZATION_OR_DEPENDENCY'],
  ['ownership','PROJECTION_STALE'],['resources','RESOURCE_UNKNOWN']] as const) {
  check('FIX01-C after read: revalidate '+tag,1,1,x => {
    const first = task();
    stoppedExecution(x,first,start(x,first));
    assert.equal(x.release(first),true);
    const next = successor({quota_required:tag==='resources'});
    x.approve(next);
    assert.ok(x.core.claim(next));
    trustCandidate(x,first,next);
    if (next.quota_required) x.options.quota = {value:1,scope:JSON.stringify([next.provider,next.node,next.workspace]),
      unit:'slots',source:'fixture',observed_at:90,expires_at:120,reliable:true};
    const outcome = x.bridge.resume(next,x.projection(next),checkpoint(first,next),() => {
      if (tag==='data') x.approve(next,{model_process:false});
      if (tag==='dependencies') x.approve(next,{dependencies_ready:false});
      if (tag==='ownership') x.core.markReleasePending(next);
      if (tag==='resources') x.options.quota = null;
      return original;
    });
    assert.equal(outcome.status,expected);
    assert.equal(x.bridge.find(next.dispatch_id),null);
    assert.equal(x.core.current(globalKey(next))?.state,tag==='ownership'?'RELEASE_PENDING':'HELD');
  });
}
for (const revoke of ['RESUME','CHECKPOINT','START'] as const) {
  check('FIX01-C durable Intent then revoke '+revoke+' before Runtime; replay cannot evade',1,1,x => {
    const {next,cp} = handoff(x);
    const update = x.bridge.journal.update.bind(x.bridge.journal);
    x.bridge.journal.update = (change,fault) => {
      update(change,fault);
      if (x.bridge.find(next.dispatch_id)) x.approve(next,{actions:actions.filter(a => a!==revoke)});
    };
    assert.equal(x.bridge.resume(next,x.projection(next),cp,() => original).status,'AUTHORIZATION_OR_DEPENDENCY');
    x.bridge.journal.update = update;
    const row = x.bridge.find(next.dispatch_id);
    assert.ok(row);
    assert.equal(row.execution,'UNKNOWN');
    assert.equal(row.instance,null);
    assert.ok(x.bridge.receipt(next.dispatch_id)?.evidence.some(e => e.type==='AUTHORIZATION_BOUNDARY'
      && (e.detail as { phase?:string;action?:string })?.phase==='BEFORE_RUNTIME_SUBMIT'
      && (e.detail as { action?:string }).action===revoke));
    assert.equal(x.start(next).status,revoke==='START'?'AUTHORIZATION_OR_DEPENDENCY':'DUPLICATE');
    assert.equal(x.runtime.sealUnstarted(next,true),true);
    assert.equal(x.bridge.replay(next,x.projection(next),null).status,'AUTHORIZATION_OR_DEPENDENCY');
    assert.equal(x.core.current(globalKey(next))?.state,'HELD');
  });
}

check('FIX01-D01 descriptor structure, versions, blank strings and empty arrays',0,0,() => {
  const d = descriptor();
  assert.equal(validateDescriptor(d),true);
  for (const altered of [
    {...d,provider_id:' \t\n'}, {...d,observed_at:-1}, {...d,host_os:{name:'synthetic'}},
    {...d,input_sha:'a'.repeat(40)}, {...d,interface_version:'0.2.0-experimental.2'},
    {...d,operations:{...d.operations,start:{...d.operations.start,field_sources:[]}}},
    {...d,operations:{...d.operations,start:{...d.operations.start,limits:[] ,unexpected:true}}},
  ]) {
    assert.equal(validateDescriptor(altered),false);
    assert.ok(normalize(altered).every(row => row.admission==='BLOCKED' && row.availability==='UNKNOWN'));
  }
  const permitted = {...d,operations:{...d.operations,start:{...d.operations.start,limits:[]}}};
  assert.equal(validateDescriptor(permitted),true);
  assert.equal(normalize(permitted).find(row => row.operation==='start')?.admission,'PENDING');
});
check('FIX01-D02 vendor IDs, strict binding structure and stop observation isolation',1,1,x => {
  const t = task();
  const id = start(x,t);
  const base = nativeEvent(t,id);
  const valid = nativeEvent(t,id,{native_event_id:'vendor@evt #1=é',native_sequence:2,
    launch_observation:'ACK_LOST',stop_observation:{scopes:{...stopped,child_agents:'UNKNOWN',remote_runs:null},
      evidence_refs:['source @ team #1']}});
  assert.equal(validateEnvelope(valid),true);
  assert.equal(x.bridge.consume(valid,x.source).status,'APPLIED');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.stop_observation,'NOT_REQUESTED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_UNKNOWN');
  assert.equal(x.bridge.consume({...base,native_event_id:'e'.repeat(129),native_sequence:3},x.source).status,'APPLIED');
  const {raw_status: _raw,...withoutRaw} = base;
  for (const bad of [
    {...base,native_event_id:'   '}, {...base,evidence_refs:[]}, {...base,session_id:3},
    {...base,lineage:[{kind:'parent',id:'x',extra:true}]}, {...base,binding:{...base.binding!,attempt:0}},
    {...base,binding:{...base.binding!,dispatch_id:'contains internal space'}}, {...base,input_sha:'wrong'},
    {...base,observed_at:0.5}, {...base,extra:true}, withoutRaw,
    {...base,stop_observation:{scopes:{instance:'STOPPED'},evidence_refs:['partial']}},
    {...base,interface_version:'0.2.0-experimental.2'},
  ]) {
    assert.equal(validateEnvelope(bad),false);
    assert.equal(x.bridge.consume(bad as NativeEvent,x.source).status,'HISTORY_UNCORRELATED');
  }
  assert.equal(x.bridge.consume({...base,semantics:'SUCCEEDED'},null).status,'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution,'RUNNING');
});
check('FIX01-D03 Adapter Fixture separates native observation and decision, fails closed',0,0,() => {
  const base = JSON.parse(readFileSync(new URL('../interfaces/example-fixture.json',import.meta.url),'utf8'));
  assert.equal(validateFixture(base),true);
  const native = { kind:'NATIVE',source:'HOST_OS_PROCESS_TREE',fact:'child status unresolved',
    evidence_ref:'evidence:user-facing-reference',observed_at:103 };
  const decision = {...native,kind:'CONTROL_DECISION',source:'synthetic-control',decision_ref:'fixture:decision'};
  assert.equal(validateFixture({...base,observations:[native,decision]}),true);
  for (const invalid of [{...base,native_inputs:[]},{...base,observations:[]},{...base,formal_assertion_refs:[]},
    {...base,observations:[{...native,source:'  '}]},{...base,observations:[{...native,kind:'CONTROL_DECISION'}]},
    {...base,observations:[{...native,decision_ref:'self-grant'}]},{...base,observed_at:null},
    {...base,input_sha:INPUT_SHA+'extra'},{...base,host_os:{name:'synthetic',version:12}},
    {...base,native_inputs:[{operation:'start'}]},{...base,synthetic:1}]) {
    assert.equal(validateFixture(invalid),false);
  }
});
