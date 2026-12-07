import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DshCapabilitySources, dshDescriptor, effectiveDshExecutionEligibility, normalizeDshCapabilities } from '../src/dsh/capabilities.ts';
import type { DshCapabilityEvidence } from '../src/dsh/capabilities.ts';
import { convertDshObservation, DshRequestResponses } from '../src/dsh/events.ts';
import { globalKey } from '../src/model.ts';
import type { Task } from '../src/model.ts';
import { MockRuntimeAdapter } from '../src/runtime.ts';
import { StateChanged } from '../src/store.ts';
import { checkpoint, fixture, nativeEvent, setup, stopped, successor, task, trustCandidate } from './fixtures.ts';
import { binding, context } from './dsh/fixtures.ts';

type Fixture = ReturnType<typeof fixture>;
type Launch = 'response-lost'|'drop-before-runtime'|'in-flight';
function start(fault?: Launch) {
  const x = fixture(), t = task();
  x.approve(t);
  assert.ok(x.core.claim(t));
  const result = x.bridge.start(t,x.projection(t),{launch:fault});
  assert.equal(result.status,fault ? 'RUNTIME_RESULT_UNKNOWN' : 'RUNNING');
  return {x,t,instance:'instance-1'};
}
function complete(x: Fixture,t: Task,instance: string) {
  x.runtime.observe(instance,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
}
function held(x: Fixture,t: Task,requests = 1) {
  assert.equal(x.core.current(globalKey(t))?.state,'HELD');
  assert.equal(x.core.claim(successor()),null);
  assert.equal(x.runtime.metrics().start_request_count,requests);
}
function observe(x: Fixture,t: Task,instance: string,id: string) {
  return x.bridge.consume(nativeEvent(t,instance,{native_event_id:id,semantics:'FAILED'}),x.source);
}
function record(id: string,x: Fixture,t: Task,extra: Record<string,unknown> = {}) {
  const receipt = x.bridge.receipt(t.dispatch_id);
  console.log('FIX02_EVIDENCE '+JSON.stringify({id,...extra,ownership:x.core.current(globalKey(t))?.state,
    conflict:receipt?.conflict,execution:receipt?.execution ?? null,replay_used:x.bridge.find(t.dispatch_id)?.replay_used,
    event_dispositions:x.bridge.journal.read().events.map(e=>[e.event?.native_event_id,e.disposition]),
    ...x.runtime.metrics()}));
}

test('I2-A R03-A/B trusted pending terminal contradicts never-started closure after Journal reopen', () => {
  const {x,t,instance}=start('drop-before-runtime');
  assert.equal(observe(x,t,instance,'before-closure').status,'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution,'UNKNOWN');
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  const fresh=setup(x.dir,false);
  fresh.approve(t);
  assert.equal(fresh.bridge.reconcile(t.dispatch_id).status,'PENDING_EVIDENCE_UNRESOLVED');
  assert.equal(fresh.bridge.replay(t,fresh.projection(t),null).status,'REPLAY_EVIDENCE');
  assert.equal(fresh.bridge.find(t.dispatch_id)?.replay_used,false);
  assert.equal(fresh.release(t),false);
  held(fresh,t);
  assert.equal(fresh.runtime.metrics().created_instance_count,0);
  assert.equal(fresh.bridge.journal.read().events[0].submission,1);
  record('R03-A/B',fresh,t);

  const closed=start('drop-before-runtime');
  assert.equal(closed.x.runtime.sealUnstarted(closed.t,true),true);
  assert.equal(closed.x.bridge.reconcile(closed.t.dispatch_id).status,'NOT_STARTED_CONFIRMED');
  assert.equal(observe(closed.x,closed.t,closed.instance,'after-closure').status,'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(closed.x.bridge.receipt(closed.t.dispatch_id)?.execution,'UNKNOWN');
  assert.equal(closed.x.release(closed.t),false);
  assert.equal(closed.x.bridge.replay(closed.t,closed.x.projection(closed.t),null).status,'REPLAY_EVIDENCE');
  held(closed.x,closed.t);
  record('R03-A/B-after-closure',closed.x,closed.t);
});

test('I2-B R03-C an in-flight identity conflict survives until an independent bind', () => {
  const {x,t,instance}=start('in-flight');
  const event=nativeEvent(t,instance,{native_event_id:'unbound-conflict',native_sequence:null,
    identity_correlation:'CONFLICT',semantics:'UNKNOWN'});
  assert.equal(x.bridge.consume(event,x.source).status,'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(x.runtime.sealUnstarted(t,true),false);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'UNKNOWN');
  const fresh=setup(x.dir,false);
  fresh.approve(t);
  fresh.runtime.ledger.update(s=>{
    s.pending=[];
    s.instances.push({id:instance,epoch:'epoch-1',run_id:'run-1',dispatch_id:t.dispatch_id,key:globalKey(t),
      binding:fresh.bridge.find(t.dispatch_id)!.fingerprint,submission:1,execution:'SUCCEEDED',activity:{...stopped}});
  });
  assert.equal(fresh.bridge.reconcile(t.dispatch_id).status,'RECONCILIATION_CONFLICT');
  assert.equal(fresh.bridge.receipt(t.dispatch_id)?.conflict,true);
  assert.equal(fresh.release(t),false);
  assert.equal(fresh.bridge.replay(t,fresh.projection(t),null).status,'REPLAY_BINDING_OR_STATE');
  held(fresh,t);
  record('R03-C',fresh,t);
});

test('I2-C independently sealed no-start can release and replay never rebinds a prior generation', () => {
  const normal=start('drop-before-runtime');
  assert.equal(normal.x.runtime.sealUnstarted(normal.t,true),true);
  assert.equal(normal.x.bridge.reconcile(normal.t.dispatch_id).status,'NOT_STARTED_CONFIRMED');
  assert.equal(normal.x.release(normal.t),true);
  const next=successor();
  normal.x.approve(next);
  assert.ok(normal.x.core.claim(next));
  assert.equal(normal.x.start(next).status,'RUNNING');

  const {x,t,instance}=start('drop-before-runtime');
  const unverified=nativeEvent(t,instance,{native_event_id:'source-rejected',semantics:'FAILED'});
  assert.equal(x.bridge.consume(unverified,{}).status,'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  const original=x.runtime.start.bind(x.runtime);
  x.runtime.start=(t,mode,_fault,authorize)=>original(t,mode,'response-lost',authorize);
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'RUNTIME_RESULT_UNKNOWN');
  const delayed=nativeEvent(t,instance,{native_event_id:'late-first-submit',semantics:'FAILED'});
  assert.equal(x.bridge.consume(delayed,x.source).status,'PENDING_INSTANCE_ASSOCIATION');
  // Simulate the persisted original-generation tag being retained across a legacy upgrade.
  x.bridge.journal.update(s=>{ s.events.at(-1)!.submission=1; });
  const match=x.runtime.reconcile(t);
  assert.ok(match.kind==='MATCHED');
  assert.equal(match.instance.submission,2);
  complete(x,t,instance);
  assert.equal(x.bridge.journal.read().events[1].disposition,'HISTORY_STALE');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,false);
  assert.equal(x.release(t),true);
  assert.equal(x.runtime.metrics().start_request_count,2);
  record('generation-isolated',x,t);

  const ambiguous=start('drop-before-runtime');
  assert.equal(ambiguous.x.runtime.sealUnstarted(ambiguous.t,true),true);
  const intake=ambiguous.x.runtime.start.bind(ambiguous.x.runtime);
  ambiguous.x.runtime.start=(task,mode,_fault,authorize)=>intake(task,mode,'response-lost',authorize);
  assert.equal(ambiguous.x.bridge.replay(ambiguous.t,ambiguous.x.projection(ambiguous.t),null).status,'RUNTIME_RESULT_UNKNOWN');
  assert.equal(observe(ambiguous.x,ambiguous.t,ambiguous.instance,'unknown-generation').status,'PENDING_INSTANCE_ASSOCIATION');
  complete(ambiguous.x,ambiguous.t,ambiguous.instance);
  assert.equal(ambiguous.x.bridge.journal.read().events[0].disposition,'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(ambiguous.x.release(ambiguous.t),false);
  held(ambiguous.x,ambiguous.t,2);
  record('generation-unresolved',ambiguous.x,ambiguous.t);
});

test('I2-D RV01-A1 and A2 reject reentrant observations without clobbering either event', () => {
  for (const variant of ['A1','A2']) {
    const {x,t,instance}=start(variant==='A2' ? 'response-lost' : undefined);
    if (variant==='A1') {
      complete(x,t,instance);
      const verify=x.runtime.verify_stop.bind(x.runtime);
      let inject=true;
      x.runtime.verify_stop=id=>{
        if (inject) { inject=false; observe(x,t,instance,'during-stop'); }
        return verify(id);
      };
    } else {
      assert.equal(x.bridge.consume(nativeEvent(t,instance,{native_event_id:'original',semantics:'SUCCEEDED'}),x.source).status,
        'PENDING_INSTANCE_ASSOCIATION');
      x.runtime.observe(instance,'SUCCEEDED',stopped);
      const match=x.runtime.reconcile(t);
      assert.ok(match.kind==='MATCHED');
      x.bridge.journal.update(s=>{
        Object.assign(s.intents[0],{instance:match.instance,resolution:'MATCHED',execution:'SUCCEEDED',
          reconciled:true,stop:'STOP_CONFIRMED',stop_proof:x.runtime.verify_stop(instance),terminals:['SUCCEEDED']});
      });
      const reconcile=x.runtime.reconcile.bind(x.runtime);
      let inject=true;
      x.runtime.reconcile=(task,unknown)=>{
        if (inject) { inject=false; observe(x,t,instance,'during-reconcile'); }
        return reconcile(task,unknown);
      };
    }
    assert.equal(x.release(t),false);
    const ids=x.bridge.journal.read().events.map(e=>e.event?.native_event_id);
    assert.deepEqual(ids,variant==='A1' ? ['during-stop'] : ['original','during-reconcile']);
    assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,true);
    const fresh=setup(x.dir,false);
    fresh.approve(t);
    assert.equal(fresh.release(t),false);
    held(fresh,t);
    record('RV01-'+variant,fresh,t);
  }
});

test('I2-E RV01-B1 independently fetched Core evidence is invalidated by reentrant Journal change', () => {
  const {x,t,instance}=start();
  complete(x,t,instance);
  const original=x.runtime.reconcile.bind(x.runtime);
  let calls=0;
  x.runtime.reconcile=(task,unavailable)=>{
    if (++calls===2) observe(x,t,instance,'during-core-reconcile');
    return original(task,unavailable);
  };
  assert.equal(x.release(t),false);
  assert.equal(calls,2);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,true);
  assert.equal(x.bridge.journal.read().events[0].event?.native_event_id,'during-core-reconcile');
  assert.equal(x.release(t),false);
  held(x,t);
  record('RV01-B1',x,t);
});

test('I2-F RV01-B2 and repeated stop changes invalidate the Core commit even after proof returns', () => {
  for (const revert of [false,true]) {
    const {x,t,instance}=start();
    complete(x,t,instance);
    const verify=x.runtime.verify_stop.bind(x.runtime);
    let calls=0;
    x.runtime.verify_stop=(id)=>{
      const proof=verify(id);
      if (++calls===2) {
        x.runtime.observe(id,'SUCCEEDED',{background_jobs:'ACTIVE'});
        if (revert) x.runtime.observe(id,'SUCCEEDED',{background_jobs:'STOPPED'});
      }
      return proof;
    };
    assert.equal(x.release(t),false);
    held(x,t);
    assert.equal(x.runtime.status(instance)?.activity.background_jobs,revert ? 'STOPPED' : 'ACTIVE');
    if (!revert) assert.equal(x.release(t),false);
    record('RV01-B2',x,t,{revert,scope:x.runtime.status(instance)?.activity.background_jobs});
    x.runtime.verify_stop=verify;
    x.runtime.observe(instance,'SUCCEEDED',stopped);
    assert.equal(x.release(t),true);
  }
});

test('I2-G conditional Core commit checks current approval and records only subsequent contradictions as historical', () => {
  const {x,t,instance}=start();
  complete(x,t,instance);
  const commit=x.core.store.write.bind(x.core.store);
  let revoke=true;
  x.core.store.write=(state,fault)=>{
    if (revoke) { revoke=false; x.approvals.get(t.authorization_ref)!.revoked=true; }
    return commit(state,fault);
  };
  assert.equal(x.release(t),false);
  held(x,t);
  x.approve(t);
  assert.equal(x.release(t),true);
  assert.equal(observe(x,t,instance,'post-commit-event').status,'HISTORY_STALE');
  assert.ok(x.bridge.journal.read().entries.some(e=>e.type==='POST_RELEASE_CONTRADICTION'));
  assert.equal(x.core.current(globalKey(t))?.state,'RELEASED');

  const other=task({logical_task_id:'other-task',issue_ref:'fixture/repo#202',dispatch_id:'other-dispatch'});
  x.approve(other);
  assert.ok(x.core.claim(other));
  const otherRun=x.start(other).instance_id!;
  complete(x,other,otherRun);
  assert.equal(x.release(other),true);
  record('post-commit',x,t);
});

test('I2-H conditional writes retain a nested update and never rewrite an older draft', () => {
  const {x,t,instance}=start();
  assert.throws(()=>x.bridge.journal.update(s=>{
    observe(x,t,instance,'nested-terminal');
    s.events.length=0;
  }),StateChanged);
  assert.equal(x.bridge.journal.read().events[0].event?.native_event_id,'nested-terminal');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution,'FAILED');
  held(x,t);
});

function evidence(sources: DshCapabilitySources, options: {op?: 'start'|'resume'; issue?:number;
  from?:number; until?:number; admit?:'ALLOWED'|'BLOCKED'; environment?:string} = {}) {
  const {op='start',issue=90,from=95,until=150,admit='ALLOWED',environment=dshDescriptor.environment}=options;
  const scope={operation:op,adapter_id:dshDescriptor.adapter_id,adapter_version:dshDescriptor.adapter_version,
    environment,runtime_version:dshDescriptor.runtime_version};
  const observation={...scope,observed_at:90,valid_from:95,valid_until:160,availability:'AVAILABLE' as const,evidence_ref:'fixture:observer'};
  const decision={...scope,observed_at:issue,valid_from:from,valid_until:until,admission:admit,decision_ref:'fixture:'+op+':'+admit+':'+issue};
  return {sources,observations:[sources.issue(sources.register({},'observation',scope,observation.evidence_ref),'observation',observation)],
    decisions:[sources.issue(sources.register({},'decision',scope,decision.decision_ref),'decision',decision)]};
}
function dsh(existing=fixture()) {
  const x=existing,t=task({provider:dshDescriptor.provider_id});
  function resources(task=t) {
    const scope=JSON.stringify([task.provider,task.node,task.workspace]);
    const measured={value:1,scope,observed_at:90,expires_at:160,reliable:true};
    x.options.quota={...measured,unit:'slots',source:'fixture:quota'};
    x.options.cost={...measured,unit:'mock-unit',source:'fixture:cost'};
  }
  x.approve(t);
  resources();
  return {x,t,resources};
}

test('I2-I R04 keeps expired revocations effective until a scoped new issuance, including after restart', () => {
  const {x,t}=dsh();
  assert.ok(x.core.claim(t));
  const allow=evidence(x.dshAuthority);
  const revoke=evidence(x.dshAuthority,{issue:89,from:105,until:110,admit:'BLOCKED'});
  const ev={...allow,decisions:[...allow.decisions,...revoke.decisions]};
  for (const [now,desired] of [[104,true],[105,false],[109,false],[110,false],[111,false]] as const) {
    assert.equal(effectiveDshExecutionEligibility(now,'start',ev,true),desired);
  }
  assert.equal(normalizeDshCapabilities(110,allow.observations,ev.decisions,x.dshAuthority)
    .find(row=>row.operation==='start')?.admission,'ALLOWED');
  const fresh=dsh(setup(x.dir,false));
  fresh.x.time.now=111;
  fresh.x.bridge.controls.dshCapabilities=()=>evidence(fresh.x.dshAuthority);
  assert.equal(fresh.x.start(t).status,'DSH_EXECUTION_INELIGIBLE');
  assert.equal(fresh.x.runtime.metrics().start_request_count,0);
  const reissued=evidence(fresh.x.dshAuthority,{issue:111,from:111});
  const other=evidence(fresh.x.dshAuthority,{op:'resume'});
  evidence(fresh.x.dshAuthority,{op:'resume',environment:'other',admit:'BLOCKED'});
  assert.equal(effectiveDshExecutionEligibility(111,'resume',other,true),true);
  fresh.x.bridge.controls.dshCapabilities=()=>reissued;
  assert.equal(fresh.x.start(t).status,'RUNNING');
  record('R04-reissue',fresh.x,t);
});

test('I2-J R10 pins capability and transport authorities and rejects replayed request correlation', () => {
  const {x,t}=dsh();
  assert.ok(x.core.claim(t));
  const outsider=new DshCapabilitySources();
  x.bridge.controls.dshAuthority=outsider;
  x.bridge.controls.dshCapabilities=()=>evidence(outsider);
  assert.equal(x.start(t).status,'DSH_EXECUTION_INELIGIBLE');
  assert.equal(x.reopen().start(t,x.projection(t)).status,'DSH_EXECUTION_INELIGIBLE');
  assert.equal(x.runtime.metrics().start_request_count,0);
  assert.throws(()=>{ dshDescriptor.operations.start.limits.push('false claim'); },TypeError);
  x.bridge.controls.dshCapabilities=()=>evidence(x.dshAuthority);
  assert.equal(x.start(t).status,'RUNNING');

  const mock=start();
  const ctx=context('fixture:event-ingress',100,['fixture:scope'],MockRuntimeAdapter.version);
  const association=binding(mock.t,mock.instance,'paired',1,{expectedSession:'sess'});
  const request={kind:'SDK',method:'session/prompt',phase:'REQUEST',request_id:'rpc-1',payload:{sessionId:'sess',contentBlocks:[]}};
  const reply={kind:'SDK',method:'session/prompt',phase:'RESPONSE',request_id:'rpc-1',payload:{messageId:'msg'}};
  const untrusted=new DshRequestResponses();
  untrusted.pair(request,reply,association);
  mock.x.bridge.controls.dshTransport=untrusted;
  assert.equal(mock.x.bridge.consume(untrusted.convert(reply,{...ctx,association}).envelope,mock.x.source).status,
    'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(convertDshObservation(reply,{...ctx,association}).envelope.binding,null);
  mock.x.dshTransport.pair(request,reply,association);
  mock.x.dshTransport.pair(request,reply,association);
  assert.throws(()=>mock.x.dshTransport.pair({...request},{...reply},{
    ...association,binding:{...association.binding,dispatch_id:'other-dispatch'},
  }));
  const accepted=mock.x.dshTransport.convert(reply,{...ctx,association}).envelope;
  assert.equal(mock.x.bridge.consume(accepted,{}).status,'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(mock.x.bridge.consume(accepted,mock.x.source).status,'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(mock.x.bridge.consume(mock.x.dshTransport.convert(reply,{...ctx,association}).envelope,mock.x.source).status,
    'DUPLICATE_EVENT');
  assert.equal(mock.x.bridge.consume({...accepted},mock.x.source).status,'HISTORY_UNVERIFIED_SOURCE');
  held(mock.x,mock.t);
});

test('I2-K RV03-A/B/D rejects revocation at intent, checkpoint and actual Runtime Intake', () => {
  for (const where of ['durable-intent','runtime-entry','runtime-commit']) {
    const {x,t}=dsh();
    assert.ok(x.core.claim(t));
    const allowed=evidence(x.dshAuthority);
    x.bridge.controls.dshCapabilities=()=>allowed;
    const revoke=()=>{ x.bridge.controls.dshCapabilities=()=>({...allowed, decisions:[]}); };
    if (where==='durable-intent') {
      const write=x.bridge.journal.write.bind(x.bridge.journal);
      x.bridge.journal.write=(s,f)=>{ write(s,f); revoke(); };
    } else if (where==='runtime-entry') {
      const original=x.runtime.start.bind(x.runtime);
      x.runtime.start=(...args)=>{ revoke(); return original(...args); };
    } else {
      const write=x.runtime.ledger.write.bind(x.runtime.ledger);
      x.runtime.ledger.write=(s,f)=>{ revoke(); write(s,f); };
    }
    assert.equal(x.start(t).status,'DSH_EXECUTION_INELIGIBLE');
    assert.equal(x.runtime.metrics().start_request_count,0);
    assert.equal(x.bridge.find(t.dispatch_id)?.replay_used,false);
    assert.equal(x.core.current(globalKey(t))?.state,'HELD');
    record('RV03-'+where,x,t);
  }
  const {x,t,resources}=dsh();
  assert.ok(x.core.claim(t));
  const startEvidence=evidence(x.dshAuthority), resume=evidence(x.dshAuthority,{op:'resume'});
  const ready={sources:x.dshAuthority,observations:[...startEvidence.observations,...resume.observations],
    decisions:[...startEvidence.decisions,...resume.decisions]};
  x.bridge.controls.dshCapabilities=()=>ready;
  const accepted=x.start(t).instance_id!;
  complete(x,t,accepted);
  assert.equal(x.release(t),true);
  const next=successor({provider:t.provider});
  resources(next);
  x.approve(next);
  assert.ok(x.core.claim(next));
  trustCandidate(x,t,next);
  assert.equal(x.bridge.resume(next,x.projection(next),checkpoint(t,next),()=>{
    x.approvals.get(next.authorization_ref)!.revoked=true;
    return Buffer.from('synthetic candidate patch');
  }).status,'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(x.runtime.metrics().start_request_count,1);
});

test('I2-L RV03-C denies before consumption and preserves a durable permit on acknowledgement loss', () => {
  const {x,t}=dsh();
  assert.ok(x.core.claim(t));
  const allow=evidence(x.dshAuthority);
  x.bridge.controls.dshCapabilities=()=>allow;
  assert.equal(x.bridge.start(t,x.projection(t),{launch:'drop-before-runtime'}).status,'RUNTIME_RESULT_UNKNOWN');
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  const lookup=x.runtime.reconcile.bind(x.runtime);
  let inject=true;
  x.runtime.reconcile=(task,unknown)=>{
    if (inject) { inject=false; x.approvals.get(t.authorization_ref)!.revoked=true; }
    return lookup(task,unknown);
  };
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(x.bridge.find(t.dispatch_id)?.replay_used,false);
  assert.equal(x.runtime.metrics().start_request_count,1);
  x.approve(t);
  const write=x.bridge.journal.write.bind(x.bridge.journal);
  let lose=true;
  x.bridge.journal.write=(s,f)=>{
    if (lose && s.entries.at(-1)?.type==='REPLAY_ALLOWED') {
      lose=false;
      write(s,'after-commit');
    } else write(s,f);
  };
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'RUNTIME_RESULT_UNKNOWN');
  assert.equal(x.bridge.find(t.dispatch_id)?.replay_used,true);
  assert.equal(x.runtime.metrics().start_request_count,1);
  const fresh=setup(x.dir,false);
  fresh.approve(t);
  const resource=dsh(fresh);
  resource.x.bridge.controls.dshCapabilities=()=>evidence(fresh.dshAuthority);
  assert.equal(fresh.bridge.replay(t,fresh.projection(t),null).status,'REPLAY_BINDING_OR_STATE');
  assert.equal(fresh.runtime.metrics().start_request_count,1);
  record('RV03-C',fresh,t);
});

test('I2-M a revocation after irreversible acceptance leaves an unknown response to reconcile', () => {
  const {x,t}=dsh();
  assert.ok(x.core.claim(t));
  x.bridge.controls.dshCapabilities=()=>evidence(x.dshAuthority);
  const original=x.runtime.start.bind(x.runtime);
  x.runtime.start=(task,mode,_fault,authorize)=>{
    const result=original(task,mode,'response-lost',authorize);
    x.approvals.get(t.authorization_ref)!.revoked=true;
    return result;
  };
  assert.equal(x.start(t).status,'RUNTIME_RESULT_UNKNOWN');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution,'UNKNOWN');
  assert.equal(x.runtime.metrics().created_instance_count,1);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'AUTHORIZATION_OR_DEPENDENCY');
  held(x,t);
  record('post-intake',x,t);
});

// --- PILOT-F06 local trial regression (INT-FIX02-F06 only, no JT identifier) ---
// A stepping clock makes every read observable, so a preserved capture can be
// distinguished from a fresh controls.clock() read inside Bridge.entry().
function pilotClock(x: Fixture, first = 110, step = 10) {
  const reads: number[] = [];
  let now = first;
  x.bridge.controls.clock = () => { const value = now; now += step; reads.push(value); return value; };
  return reads;
}

test('PILOT-F06-01 entry() preserves a captured timestamp that differs from a later clock read', () => {
  const x = fixture();
  const reads = pilotClock(x);
  const captured = 105;
  const entry = x.bridge.entry('PILOT_F06_PROBE', null, { probe: 'captured' }, captured);
  assert.equal(entry.at, captured);
  assert.deepEqual(reads, []);
  assert.equal(x.bridge.controls.clock(), 110);
});

test('PILOT-F06-02 entry() preserves an explicit at=0 without falling back to the clock', () => {
  const x = fixture();
  const reads = pilotClock(x);
  const entry = x.bridge.entry('PILOT_F06_PROBE', null, { probe: 'zero' }, 0);
  assert.equal(entry.at, 0);
  assert.deepEqual(reads, []);
});

test('PILOT-F06-03 entry() without at keeps the historical controls.clock() behaviour', () => {
  const x = fixture();
  assert.equal(x.bridge.entry('PILOT_F06_PROBE', null, { probe: 'omitted' }).at, x.time.now);
  assert.equal(x.bridge.entry('PILOT_F06_PROBE', null, { probe: 'undefined' }, undefined).at, x.time.now);
  const reads = pilotClock(x);
  assert.equal(x.bridge.entry('PILOT_F06_PROBE', null, { probe: 'stepped' }).at, 110);
  assert.equal(x.bridge.entry('PILOT_F06_PROBE', null, { probe: 'stepped-undefined' }, undefined).at, 120);
  assert.deepEqual(reads, [110, 120]);
});

test('PILOT-F06-04 the identity-conflict audit entry keeps the captured observation timestamp', () => {
  const { x, t, instance } = start();
  const reads = pilotClock(x);
  const event = nativeEvent(t, instance, { native_event_id: 'pilot-f06-identity', identity_correlation: 'CONFLICT' });
  assert.equal(x.bridge.consume(event, x.source).status, 'TRUSTED_IDENTITY_CONFLICT');
  const entry = x.bridge.journal.read().entries.find(e => e.type === 'CONFLICT' && e.dispatch_id === t.dispatch_id)!;
  assert.equal(entry.at, reads[0]);
  assert.notEqual(x.bridge.controls.clock(), entry.at);
});

test('PILOT-F06-05 the terminal-or-event conflict audit entry keeps the captured observation timestamp', () => {
  const { x, t, instance } = start();
  complete(x, t, instance);
  const reads = pilotClock(x);
  const event = nativeEvent(t, instance, { native_event_id: 'pilot-f06-terminal', semantics: 'FAILED' });
  assert.equal(x.bridge.consume(event, x.source).status, 'TERMINAL_OR_EVENT_CONFLICT');
  const entry = x.bridge.journal.read().entries.find(
    e => e.type === 'CONFLICT' && e.detail === 'TERMINAL_OR_EVENT_CONFLICT')!;
  assert.equal(entry.at, reads[0]);
  assert.notEqual(x.bridge.controls.clock(), entry.at);
});

test('PILOT-F06-06 the post-release contradiction audit entry keeps the captured observation timestamp', () => {
  const { x, t, instance } = start();
  complete(x, t, instance);
  assert.equal(x.release(t), true);
  const reads = pilotClock(x);
  assert.equal(observe(x, t, instance, 'pilot-f06-post-release').status, 'HISTORY_STALE');
  const entry = x.bridge.journal.read().entries.find(e => e.type === 'POST_RELEASE_CONTRADICTION')!;
  assert.equal(entry.at, reads[0]);
  assert.notEqual(x.bridge.controls.clock(), entry.at);
});

test('PILOT-F06-07 preserving the captured timestamp does not change claim, release, eligibility, ownership or successor launch decisions', () => {
  const decisions = (step: boolean) => {
    const { x, t, instance } = start();
    complete(x, t, instance);
    if (step) pilotClock(x);
    const event = nativeEvent(t, instance, { native_event_id: 'pilot-f06-decisions', identity_correlation: 'CONFLICT' });
    const status = x.bridge.consume(event, x.source).status;
    const receipt = x.bridge.receipt(t.dispatch_id);
    const released = x.release(t);
    const next = successor();
    x.approve(next);
    const claimed = x.core.claim(next);
    const started = claimed ? x.start(next).status : null;
    return { status, conflict: receipt?.conflict ?? null, execution: receipt?.execution ?? null,
      ownership: x.core.current(globalKey(t))?.state ?? null, released, claimed, started,
      created: x.runtime.metrics().created_instance_count, requests: x.runtime.metrics().start_request_count,
      dispositions: x.bridge.journal.read().events.map(e => [e.event?.native_event_id, e.disposition]) };
  };
  assert.deepEqual(decisions(true), decisions(false));
});
