import test from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { INTERFACE_VERSION, normalize, OPERATIONS } from '../src/capabilities.ts';
import { globalKey } from '../src/model.ts';
import { legacyReceipt } from '../src/receipt.ts';
import { checkpoint, descriptor, fixture, idem, nativeEvent, stopped, successor, task, trustCandidate } from './fixtures.ts';
import type { Task } from '../src/model.ts';

const bytes = Buffer.from('synthetic candidate patch');
type Fixture = ReturnType<typeof fixture>;
const claim = (x: Fixture,t: Task) => { x.approve(t); assert.ok(x.core.claim(t)); };
const doStart = (x: Fixture,t: Task) => {
  const r = x.start(t);
  assert.equal(r.status,'RUNNING');
  assert.ok(r.instance_id);
  return r.instance_id;
};
const finish = (x: Fixture,t: Task,id: string) => {
  x.runtime.observe(id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
};
const fact = (x: Fixture,t: Task) => x.bridge.receipt(t.dispatch_id)!;
const check = (name: string, calls: number, creates: number, fn: (x: Fixture) => unknown) =>
  test(name, () => {
    const x = fixture();
    const details = fn(x) ?? null;
    const counters = x.bridge.metrics();
    assert.equal(counters.start_request_count,calls);
    assert.equal(counters.created_instance_count,creates);
    assert.equal(counters.side_effect_count,creates);
    assert.ok(counters.active_instance_count <= creates);
    assert.ok(counters.max_concurrent_instances <= 1);
    assert.equal(new Set(counters.dispatch_instances).size,counters.dispatch_instances.length);
    const journal = x.bridge.journal.read();
    for (const request of x.runtime.ledger.read().requests) {
      assert.ok(journal.intents.some(row => row.task.dispatch_id === request.dispatch
        && row.fingerprint === request.binding));
      assert.ok(journal.entries.some(e => e.type === (request.replay ? 'REPLAY_ALLOWED' : 'INTENT_DURABLE')
        && e.dispatch_id === request.dispatch));
    }
    console.log('B2_RESULT ' + JSON.stringify({ name, counters, details,
      decisions: x.bridge.journal.read().entries.map(e => ({type:e.type, dispatch:e.dispatch_id,
        ...(e.detail !== undefined ? {detail:e.detail} : {})})) }));
  });

check('B2-T01 canonical task deduplicates Issue aliases',1,1,x => {
  const t = task();
  const alias = { ...t, issue_ref: 'fixture/repo#102' };
  claim(x,t);
  x.approve(alias);
  const id = doStart(x,t);
  assert.equal(x.core.claim(alias),null);
  assert.deepEqual(x.start(alias),{status:'DUPLICATE',instance_id:id});
  assert.deepEqual(fact(x,t).issue_refs,[t.issue_ref,alias.issue_ref]);
  const different = {...alias, dispatch_id:'alias-new-id',authorization_ref:'alias-approval'};
  x.approve(different);
  assert.equal(x.start(different).status,'ATTEMPT_ALREADY_BOUND');
  x.issues.set(alias.issue_ref,{project_id:t.project_id,logical_task_id:'other-task'});
  assert.equal(x.start(alias).status,'ISSUE_MAPPING');
  return { ownership: fact(x,t).ownership, instance:id };
});

for (const write of ['before-write','after-commit'] as const) {
  check('B2-T02 ' + write + ' prevents launch',0,0,x => {
    const t = task();
    claim(x,t);
    assert.equal(x.bridge.start(t,x.projection(t),{ journal:write }).status,'INTENT_DURABILITY_UNCONFIRMED');
    assert.equal(!!x.bridge.find(t.dispatch_id),write === 'after-commit');
    assert.equal(x.core.current(globalKey(t))?.state,'HELD');
    assert.ok(x.bridge.journal.read().entries.some(e => e.detail === 'INTENT_DURABILITY_UNCONFIRMED'));
    if (write === 'after-commit') assert.equal(x.reopen().start(t,x.projection(t)).status,'DUPLICATE');
  });
}

check('B2-T03 lost acknowledgement, unknown and reconciliation by Dispatch',1,1,x => {
  const t = task();
  claim(x,t);
  assert.equal(x.bridge.start(t,x.projection(t),{launch:'response-lost'}).status,'RUNTIME_RESULT_UNKNOWN');
  assert.equal(fact(x,t).execution,'UNKNOWN');
  assert.equal(fact(x,t).ownership,'HELD');
  assert.equal(x.bridge.replay(t,x.projection(t),null,true).status,'REPLAY_EVIDENCE');
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(fact(x,t).native_run_id,'run-1');
  assert.equal(x.start(t).status,'DUPLICATE');
});

check('B2-T04 matching delivery and conflicting dispatch or event',1,1,x => {
  const t = task();
  claim(x,t);
  const id = doStart(x,t);
  const event = nativeEvent(t,id);
  assert.equal(x.bridge.consume(event,x.source).status,'APPLIED');
  assert.equal(x.bridge.consume({...event,observed_at:112},x.source).status,'DUPLICATE_EVENT');
  assert.equal(x.bridge.consume({...event,raw_status:'other-native'},x.source).status,'TERMINAL_OR_EVENT_CONFLICT');
  assert.equal(x.start(t).status,'UNRESOLVED_CONFLICT');
  const changed = {...t,payload:'different'};
  x.approve(changed);
  assert.equal(x.start(changed).status,'DISPATCH_BINDING_CONFLICT');
  assert.equal(x.bridge.find(t.dispatch_id)?.task.payload,t.payload);
  assert.equal(fact(x,t).conflict,true);
});

check('B2-T05 TTL, idle, timeout, disconnection, and reopen preserve occupancy',1,0,x => {
  const t = task();
  claim(x,t);
  assert.equal(x.bridge.start(t,x.projection(t),{launch:'in-flight'}).status,'RUNTIME_RESULT_UNKNOWN');
  x.time.now = 10_000;
  const reopened = x.reopen();
  assert.equal(reopened.reconcile(t.dispatch_id,true).status,'UNKNOWN');
  assert.equal(reopened.reconcile(t.dispatch_id).status,'UNKNOWN');
  assert.equal(reopened.receipt(t.dispatch_id)?.ownership,'HELD');
  assert.equal(x.core.claim(successor()),null);
  assert.equal(x.runtime.sealUnstarted(t,true),false);
});

for (const accepted of [false,true]) {
  check('B2-T06 cancel ' + (accepted ? 'accepted':'rejected') + ' while live',1,1,x => {
    const t = task();
    claim(x,t);
    doStart(x,t);
    assert.equal(x.bridge.cancel(t.dispatch_id,x.projection(t),accepted).status,accepted?'ACCEPTED':'REJECTED');
    assert.equal(fact(x,t).stop_observation,'CANCEL_REQUESTED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_UNKNOWN');
    assert.equal(fact(x,t).execution,'RUNNING');
    assert.equal(x.release(t),false);
    assert.equal(x.core.claim(successor()),null);
    assert.equal(fact(x,t).ownership,'HELD');
  });
}

check('B2-T07 Runtime exits with downstream writers unknown',1,1,x => {
  const t = task();
  claim(x,t);
  const id = doStart(x,t);
  x.runtime.observe(id,'SUCCEEDED',{ ...stopped, child_agents:'UNKNOWN',remote_runs:'UNKNOWN' });
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_UNKNOWN');
  assert.equal(x.release(t),false);
  assert.equal(x.core.claim(successor()),null);
  assert.equal(fact(x,t).execution,'SUCCEEDED');
  assert.equal(fact(x,t).ownership,'HELD');
  assert.equal(x.bridge.metrics().active_instance_count,1);
});

const handoff = (x: Fixture,newTask = successor()) => {
  const first = task();
  claim(x,first);
  finish(x,first,doStart(x,first));
  assert.equal(x.release(first),true);
  claim(x,newTask);
  trustCandidate(x,first,newTask);
  return {first,next:newTask,cp:checkpoint(first,newTask)};
};

check('B2-T08 received patch hash mismatch',1,1,x => {
  const {next,cp} = handoff(x);
  assert.equal(x.bridge.resume(next,x.projection(next),cp,() => Buffer.from('tampered')).status,'CHECKPOINT_HASH');
  assert.equal(x.bridge.find(next.dispatch_id),null);
  assert.equal(x.start(next).status,'CHECKPOINT_REQUIRED');
});
check('B2-T09 actual recipient access denial and changed identity',1,1,x => {
  const {next,cp} = handoff(x);
  const calls: string[][] = [];
  assert.equal(x.bridge.resume(next,x.projection(next),cp,(...args) => {calls.push(args);return null;}).status,'CHECKPOINT_ACCESS');
  assert.deepEqual(calls,[[cp.artifact_ref,next.node,next.workspace]]);
  assert.equal(x.bridge.resume(next,x.projection(next),{...cp,recipient:'unexpected'},() => {
    assert.fail('changed recipient must not get read access');
  }).status,'CHECKPOINT_BINDING');
  assert.equal(x.bridge.find(next.dispatch_id),null);
});

for (const [name,change,expected] of [
  ['expired',{expires_at:100},'AUTHORIZATION_OR_DEPENDENCY'],
  ['revoked',{revoked:true},'AUTHORIZATION_OR_DEPENDENCY'],
  ['workspace ineligible',{workspace_read:false},'DATA_POLICY'],
  ['model processing ineligible',{model_process:false},'DATA_POLICY'],
  ['transfer ineligible',{external_transfer:false},'DATA_POLICY'],
  ['classification ineligible',{data_classes:['PUBLIC'] as const},'DATA_POLICY'],
] as const) {
  check('B2-T10 ' + name,1,1,x => {
    const {next,cp} = handoff(x,successor({transfer:name === 'transfer ineligible'}));
    x.approve(next,{...change,...('data_classes' in change ? {data_classes:[...change.data_classes]} : {})});
    assert.equal(x.bridge.resume(next,x.projection(next),cp,() => assert.fail('unauthorized checkpoint read')).status,expected);
    assert.equal(x.start(next).status,expected);
    assert.equal(x.bridge.find(next.dispatch_id),null);
  });
}
check('B2-T10 revocation before replay',1,0,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'drop-before-runtime'});
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  x.approve(t,{revoked:true});
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(x.release(t),false);
  assert.equal(fact(x,t).ownership,'HELD');
});

check('B2-T11 late Attempt, version, epoch, instance and uncertain correlation stay in history',2,2,x => {
  const {first,next,cp} = handoff(x);
  const a = fact(x,first).instance_id!;
  const b = x.bridge.resume(next,x.projection(next),cp,() => bytes).instance_id!;
  assert.ok(b);
  assert.equal(x.bridge.consume(nativeEvent(first,a,{semantics:'FAILED'}),x.source).status,'HISTORY_STALE');
  const event = nativeEvent(next,b);
  for (const override of [{runtime_epoch:'epoch-old'},{execution_instance_id:a},
    {binding:{...event.binding!,ownership_version:1}}]) {
    assert.equal(x.bridge.consume({...event,...override,semantics:'FAILED'},x.source).status,'HISTORY_STALE');
  }
  assert.equal(x.bridge.consume({...event,identity_correlation:'UNKNOWN'},x.source).status,'HISTORY_UNCORRELATED');
  assert.equal(fact(x,next).execution,'RUNNING');
  assert.equal(fact(x,first).execution,'SUCCEEDED');
});

check('B2-T11 contradictory lower-sequence terminal inhibits release without state regression',1,1,x => {
  const t = task();
  claim(x,t);
  const id = doStart(x,t);
  assert.equal(x.bridge.consume(nativeEvent(t,id,{native_sequence:5,semantics:'SUCCEEDED'}),x.source).status,'APPLIED');
  assert.equal(x.bridge.consume(nativeEvent(t,id,{native_event_id:'late-running',native_sequence:4}),x.source).status,'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(x.bridge.consume(nativeEvent(t,id,{native_event_id:'late-failure',native_sequence:3,semantics:'FAILED'}),x.source).status,'TERMINAL_OR_EVENT_CONFLICT');
  assert.equal(fact(x,t).execution,'SUCCEEDED');
  x.runtime.observe(id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'RECONCILIATION_CONFLICT');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(fact(x,t).execution,'SUCCEEDED');
  assert.equal(x.release(t),false);
  assert.equal(x.core.claim(successor()),null);
});

check('B2-T12 all checkpoints and Core release gates permit exactly one successor launch',2,2,x => {
  const t = task();
  const next = successor();
  claim(x,t);
  const id = doStart(x,t);
  x.runtime.observe(id,'CANCELLED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(fact(x,t).execution,'CANCELLED');
  assert.equal(fact(x,t).ownership,'HELD');
  x.approve(next);
  assert.equal(x.core.claim(next),null);
  x.approve(t,{revoked:true});
  assert.equal(x.release(t),false);
  x.approve(t);
  assert.equal(x.release(t),true);
  assert.ok(x.core.claim(next));
  trustCandidate(x,t,next);
  const seen: string[][] = [];
  const cp = checkpoint(t,next);
  assert.equal(x.bridge.resume(next,x.projection(next),cp,(...args) => {seen.push(args);return bytes;}).status,'RUNNING');
  assert.deepEqual(seen,[[cp.artifact_ref,next.node,next.workspace]]);
  assert.equal(x.start(next).status,'DUPLICATE');
  assert.equal(fact(x,t).ownership,'RELEASED');
  assert.equal(fact(x,t).core_release_ref,'core:release:dispatch-1:1');
  assert.ok(fact(x,t).evidence.some(x => x.type === 'CORE_RELEASE_OBSERVED'));
});
check('B2-T12 reliable never-started is separate release path',1,0,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'drop-before-runtime'});
  assert.equal(x.release(t),false);
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'NOT_STARTED_CONFIRMED');
  assert.equal(fact(x,t).stop_observation,'NOT_REQUESTED');
  assert.equal(x.release(t),true);
  assert.equal(fact(x,t).ownership,'RELEASED');
});

check('B2-T13 stages share HELD and RELEASE_PENDING then revalidate dependencies',2,2,x => {
  const t = task();
  const other = successor({stage:'recovery',attempt:1});
  claim(x,t);
  x.approve(other);
  assert.equal(x.core.claim(other),null);
  assert.equal(x.start(other).status,'PROJECTION_BINDING');
  const id = doStart(x,t);
  x.core.markReleasePending(t);
  assert.equal(x.core.claim(other),null);
  assert.equal(x.start(other).status,'PROJECTION_BINDING');
  x.runtime.observe(id,'SUCCEEDED',{...stopped,background_jobs:'UNKNOWN'});
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_UNKNOWN');
  assert.equal(x.release(t),false);
  assert.equal(x.core.claim(other),null);
  assert.equal(fact(x,t).ownership,'RELEASE_PENDING');
  finish(x,t,id);
  assert.equal(x.release(t),true);
  assert.ok(x.core.claim(other));
  trustCandidate(x,t,other);
  x.approve(other,{dependencies_ready:false});
  assert.equal(x.bridge.resume(other,x.projection(other),checkpoint(t,other),() => bytes).status,'AUTHORIZATION_OR_DEPENDENCY');
  x.approve(other);
  assert.equal(x.bridge.resume(other,x.projection(other),checkpoint(t,other),() => bytes).status,'RUNNING');
  assert.equal(x.start(other).status,'DUPLICATE');
});
check('B2-T13 unknown submission blocks other Stage even with no instance',1,0,x => {
  const t = task();
  const other = successor({stage:'recovery',attempt:1});
  claim(x,t);
  x.approve(other);
  x.bridge.start(t,x.projection(t),{launch:'in-flight'});
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'UNKNOWN');
  assert.equal(x.core.claim(other),null);
  assert.equal(x.start(other).status,'PROJECTION_BINDING');
});

check('B2-T14 missing, stale, unverified, mismatched and conflicting grants',0,0,x => {
  const t = task();
  claim(x,t);
  const p = x.projection(t)!;
  for (const [projection,expected] of [[null,'PROJECTION_MISSING'],[{...p,verified:false},'PROJECTION_UNVERIFIED'],
    [{...p,conflict:true},'PROJECTION_CONFLICT'],[{...p,grant:{...p.grant,node:'old-node'}},'PROJECTION_BINDING'],
    [{...p,grant:{...p.grant,version:0}},'PROJECTION_BINDING']] as const) {
    assert.equal(x.bridge.start(t,projection).status,expected);
  }
  x.core.markReleasePending(t);
  assert.equal(x.bridge.start(t,p).status,'PROJECTION_STALE');
  assert.equal(x.start(t).status,'OWNERSHIP_NOT_HELD');
  assert.equal(x.release(t),false);
  assert.equal(x.core.current(globalKey(t))?.state,'RELEASE_PENDING');
  assert.equal(x.bridge.find(t.dispatch_id),null);
});

for (const [mode,code,requests,instances] of [
  ['after-intent',71,0,0],['after-submit',72,1,1],['in-flight',72,1,0],
] as const) {
  check('B2-T15 process exit and disk recovery ' + mode,requests,instances,x => {
    const t = task();
    claim(x,t);
    const child = spawnSync(process.execPath,[fileURLToPath(new URL('./restart-child.ts',import.meta.url)),x.dir,mode],
      {encoding:'utf8'});
    assert.equal(child.status,code,child.stderr);
    assert.equal(child.signal,null);
    const recovered = x.reopen();
    assert.equal(recovered.receipt(t.dispatch_id)?.execution,'UNKNOWN');
    assert.equal(recovered.receipt(t.dispatch_id)?.ownership,'HELD');
    assert.equal(recovered.start(t,x.projection(t)).status,'DUPLICATE');
    assert.equal(recovered.reconcile(t.dispatch_id,true).status,'UNKNOWN');
    const before = recovered.reconcile(t.dispatch_id).status;
    assert.equal(before, mode === 'after-submit' ? 'MATCHED':'UNKNOWN');
    if (mode === 'after-intent') {
      assert.equal(x.runtime.sealUnstarted(t,false),false);
      assert.equal(x.runtime.sealUnstarted(t,true),true);
      assert.equal(recovered.reconcile(t.dispatch_id).status,'NOT_STARTED_CONFIRMED');
    } else if (mode === 'in-flight') {
      assert.equal(x.runtime.sealUnstarted(t,true),false);
      assert.equal(x.release(t),false);
      assert.equal(recovered.receipt(t.dispatch_id)?.execution,'UNKNOWN');
    }
    assert.equal(recovered.receipt(t.dispatch_id)?.ownership,'HELD');
    assert.ok(recovered.metrics().journal_recovery_count >= 2);
    return { child_process_exit:code, signal:child.signal, mode, before_positive_evidence:before,
      actual_reopen: 'forked Node exited, parent opened persisted files' };
  });
}

check('B2-T16 approved affirmative never-started replay exactly once',2,1,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'drop-before-runtime'});
  assert.equal(x.start({...t,dispatch_id:'different-id'}).status,'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'RUNNING');
  assert.equal(x.start(t).status,'DUPLICATE');
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'REPLAY_BINDING_OR_STATE');
});

check('B2-T16 approved verified idempotency applies to original unknown submission',2,1,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'response-lost'});
  const proof = idem(t);
  x.runtime.registerIdempotency(proof);
  assert.equal(x.bridge.replay(t,x.projection(t),proof,true).status,'RUNNING');
  assert.equal(fact(x,t).instance_id,'instance-1');
  assert.equal(x.bridge.replay(t,x.projection(t),proof,true).status,'REPLAY_BINDING_OR_STATE');
});
check('B2-T16 deny no grant, new Attempt, changed entrance/payload, stale or unregistered proof',1,1,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'response-lost'});
  const valid = idem(t);
  assert.equal(x.bridge.replay(t,x.projection(t),valid,true).status,'REPLAY_EVIDENCE');
  x.runtime.registerIdempotency(valid);
  assert.equal(x.bridge.replay(t,null,valid,true).status,'PROJECTION_MISSING');
  for (const changed of [{...t, entrance:'adapter/resume'},{...t,payload:'different'},{...t,dispatch_id:'new'}]) {
    x.approve(changed);
    assert.equal(x.bridge.replay(changed,x.projection(t),valid,true).status,'REPLAY_BINDING_OR_STATE');
    assert.equal(x.start(changed).status,changed.dispatch_id === 'new' ? 'ATTEMPT_ALREADY_BOUND' : 'DISPATCH_BINDING_CONFLICT');
  }
  const next = successor();
  x.approve(next);
  assert.equal(x.core.claim(next),null);
  assert.equal(x.start(next).status,'PROJECTION_BINDING');
});
check('B2-T16 proof scope, window and live explicit replay permission',1,1,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'response-lost'});
  const valid = idem(t);
  for (const mismatched of [{...valid,entrance:'wrong'}, {...valid,provider:'wrong'},
    {...valid,binding:'wrong'}, {...valid,dispatch_id:'wrong'}, {...valid,adapter_version:'wrong'},
    {...valid,verified:false}, {...valid,valid_from:101}]) {
    x.runtime.registerIdempotency(mismatched);
    assert.equal(x.bridge.replay(t,x.projection(t),mismatched,true).status,'REPLAY_EVIDENCE');
  }
  x.runtime.registerIdempotency(valid);
  x.time.now = valid.valid_until;
  assert.equal(x.bridge.replay(t,x.projection(t),valid,true).status,'REPLAY_EVIDENCE');
  x.time.now = 100;
  x.approve(t,{actions:['START']});
  assert.equal(x.bridge.replay(t,x.projection(t),valid,true).status,'AUTHORIZATION_OR_DEPENDENCY');
  x.approve(t);
  x.admission.allowed = false;
  assert.equal(x.bridge.replay(t,x.projection(t),valid,true).status,'ADMISSION_BLOCKED');
});
check('B2-T16 reliable proof does not replace explicit replay authority',1,0,x => {
  const t = task();
  claim(x,t);
  x.bridge.start(t,x.projection(t),{launch:'drop-before-runtime'});
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'NOT_STARTED_CONFIRMED');
  x.approve(t,{actions:['START']});
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(fact(x,t).ownership,'HELD');
});

check('B2-T17 capabilities preserve four dimensions across eleven operations',0,0,x => {
  const d = descriptor();
  const rows = normalize(d);
  assert.deepEqual(rows.map(x => x.operation),OPERATIONS);
  for (const row of rows) {
    assert.equal(row.support,'NATIVE');
    assert.equal(row.bridge_support,'CUSTOM');
    assert.equal(row.evidence,'STATIC_VERIFIED');
    assert.equal(row.availability,'UNKNOWN');
    assert.equal(row.admission,'PENDING');
  }
  d.operations.start.evidence = 'DOCUMENTED';
  assert.equal(normalize(d).find(x => x.operation === 'start')?.evidence,'DOCUMENTED');
  const observation = {operation:'start',adapter_id:d.adapter_id,adapter_version:d.adapter_version,
    environment:d.environment,availability:'AVAILABLE',evidence_ref:'fixture:observation'} as const;
  const observed = normalize(d,[observation]).find(x => x.operation === 'start')!;
  assert.equal(observed.availability,'AVAILABLE');
  assert.equal(observed.admission,'PENDING');
  const decision = {...observation,admission:'ALLOWED',decision_ref:'fixture:admission'} as const;
  assert.equal(normalize(d,[],[decision]).find(x => x.operation === 'start')?.admission,'ALLOWED');
  assert.equal(normalize(d,[],[decision]).find(x => x.operation === 'start')?.availability,'UNKNOWN');
  assert.equal(normalize(d,[],[decision,decision]).find(x => x.operation === 'start')?.admission,'BLOCKED');
  d.operations.start.native_support = 'BAD_ENUM';
  assert.equal(normalize(d,[observation],[decision]).find(x => x.operation === 'start')?.admission,'BLOCKED');
  assert.ok(normalize(null).every(x => x.support === 'UNKNOWN' && x.admission === 'BLOCKED'));
  const t = task();
  x.approve(t,{actions:[]});
  assert.ok(x.core.claim(t));
  assert.equal(x.start(t).status,'AUTHORIZATION_OR_DEPENDENCY');
  x.approve(t);
  x.admission.allowed = false;
  assert.equal(x.start(t).status,'ADMISSION_BLOCKED');

  for (const name of ['native-capability-descriptor','native-event-envelope','native-adapter-fixture']) {
    const doc = JSON.parse(readFileSync(new URL('../interfaces/' + name + '.schema.json',import.meta.url),'utf8'));
    assert.deepEqual(doc.properties.interface_version.enum,[INTERFACE_VERSION]);
    assert.ok(doc.$id.endsWith(INTERFACE_VERSION));
  }
  return { operations: rows.length, separate_runtime_evidence: observed.availability };
});

for (const scenario of ['quota absent','cost absent','quota expired','cost unreliable','wrong scope','over limit'] as const) {
  check('B2-T18 ' + scenario,0,0,x => {
    const quota = ['quota absent','quota expired','wrong scope'].includes(scenario);
    const t = task({quota_required:quota,max_cost:quota ? null : 5});
    claim(x,t);
    const scope = JSON.stringify([t.provider,t.node,t.workspace]);
    const measure = (unit:string) => ({ value:10,scope,unit,source:'synthetic-measurement',observed_at:90,
      expires_at:110,reliable:true });
    if (scenario === 'quota expired') x.options.quota = {...measure('slots'),expires_at:100};
    if (scenario === 'cost unreliable') x.options.cost = {...measure('mock-unit'),reliable:false};
    if (scenario === 'wrong scope') x.options.quota = {...measure('slots'),scope:'other'};
    if (scenario === 'over limit') x.options.cost = measure('mock-unit');
    const actual = x.bridge.quota(t)[quota ? 'quota':'cost'];
    assert.equal(actual.value, scenario === 'over limit' ? 10 : null);
    assert.equal(actual.status, scenario === 'over limit' ? 'KNOWN':'UNKNOWN');
    assert.equal(x.start(t).status,scenario === 'over limit' ? 'RESOURCE_LIMIT':'RESOURCE_UNKNOWN');
    assert.equal(x.bridge.find(t.dispatch_id),null);
    return actual;
  });
}
check('B2-T18 current scoped quota and cost below cap',1,1,x => {
  const t = task({quota_required:true,max_cost:5});
  claim(x,t);
  const billing = { value:1,scope:JSON.stringify([t.provider,t.node,t.workspace]),source:'synthetic',
    reliable:true,observed_at:90,expires_at:110 };
  x.options.quota = {...billing,unit:'slots'};
  x.options.cost = {...billing,unit:'mock-unit'};
  doStart(x,t);
});

check('B2-T19 legacy DB-02 states do not imply stop or release',0,0,x => {
  const old = { task_id:'fixture/repo#101',status:{execution:'succeeded',review:'passed',acceptance:'accepted'} } as const;
  const actual = legacyReceipt(old);
  assert.deepEqual(actual.status,old.status);
  assert.deepEqual(actual.runtime_facts,{execution:null,stop_observation:null,ownership:null,evidence:'ABSENT'});
  assert.deepEqual(legacyReceipt({status:{execution:'blocked',review:'pending',acceptance:'pending'}}).status,
    {execution:'blocked',review:'pending',acceptance:'pending'});
  assert.equal(x.core.current('nonexistent'),null);
  return actual;
});
