import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Bridge } from '../src/bridge.ts';
import { DshCapabilitySources, dshDescriptor, effectiveDshExecutionEligibility,
  normalizeDshCapabilities } from '../src/dsh/capabilities.ts';
import { convertDshObservation, STOP_SCOPES } from '../src/dsh/events.ts';
import { globalKey } from '../src/model.ts';
import type { Task } from '../src/model.ts';
import { MockRuntimeAdapter } from '../src/runtime.ts';
import { binding, context, m03Fixtures } from './dsh/fixtures.ts';
import { checkpoint, fixture, nativeEvent, setup, stopped, successor, task, trustCandidate } from './fixtures.ts';

const outcomes = ['SUCCEEDED','FAILED','CANCELLED'] as const;
const pairs = outcomes.flatMap(a => outcomes.filter(b => a !== b).map(b => [a,b] as const));
const entrance = context('fixture:event-ingress',100,['fixture:integration-fix01'],MockRuntimeAdapter.version);
const sdk = (method: string, phase: string, payload: unknown) => ({ kind:'SDK', method, phase, payload });
const nextFor = (t: Task) => successor({ provider:t.provider });

function started(fault?: 'response-lost') {
  const x = fixture();
  const t = task();
  x.approve(t);
  assert.ok(x.core.claim(t));
  const result = x.bridge.start(t,x.projection(t),{ launch:fault });
  assert.equal(result.status,fault ? 'RUNTIME_RESULT_UNKNOWN' : 'RUNNING');
  const observation = x.runtime.reconcile(t);
  assert.equal(observation.kind,'MATCHED');
  assert.ok(observation.kind === 'MATCHED');
  return { x,t,instance:observation.instance };
}

function releaseVia(x: ReturnType<typeof fixture>, t: Task, bridge: Bridge) {
  const released = x.core.decideRelease(() => bridge.releaseEvidence(t,x.projection(t)),x.runtime);
  if (released) bridge.observeCoreDecision(t.dispatch_id);
  return released;
}

function held(x: ReturnType<typeof fixture>, t: Task, bridge = x.bridge) {
  assert.equal(x.core.current(globalKey(t))?.state,'HELD');
  assert.equal(x.core.claim(nextFor(t)),null);
  assert.equal(bridge.start(nextFor(t),x.projection(nextFor(t))).status,'PROJECTION_BINDING');
  assert.equal(x.runtime.metrics().start_request_count,1);
  assert.equal(x.runtime.metrics().created_instance_count,1);
}

function publish(caseId: string, x: ReturnType<typeof fixture>, t: Task, bridge: Bridge,
  data: Record<string, unknown>) {
  const { start_request_count,created_instance_count } = x.runtime.metrics();
  const receipt = bridge.receipt(t.dispatch_id);
  console.log('IFIX_EVIDENCE ' + JSON.stringify({
    caseId,...data, ownership:x.core.current(globalKey(t))?.state, execution:receipt?.execution,
    stop:receipt?.stop_observation, conflict:receipt?.conflict, start_request_count,created_instance_count,
  }));
}

function detail(bridge: Bridge, dispatch: string) {
  const matches = bridge.journal.read().entries.filter(e => e.dispatch_id === dispatch
    && e.type === 'TERMINAL_EVIDENCE_CONFLICT');
  assert.ok(matches.length);
  return matches.at(-1)!.detail;
}

test('IFIX-A premature RUNNING reconciliation cannot release any ordered pair of contradictory terminals', () => {
  for (const [event, ledger] of pairs) for (const route of ['run-before','run-after','low-sequence'] as const) {
    const { x,t,instance } = started();
    if (route !== 'run-after') assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
    if (route === 'low-sequence') assert.equal(x.bridge.consume(nativeEvent(t,instance.id,{
      native_event_id:'higher-running',native_sequence:8,semantics:'RUNNING',
    }),x.source).status,'APPLIED');
    const data = nativeEvent(t,instance.id,{ native_event_id:'terminal-first',
      native_sequence:route === 'low-sequence' ? 2 : 9,semantics:event });
    assert.equal(x.bridge.consume(data,x.source).status,
      route === 'low-sequence' ? 'IGNORED_ORDER_OR_REGRESSION' : 'APPLIED');
    if (route === 'run-after') assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,false);
    x.runtime.observe(instance.id,ledger,stopped);
    const bridge = x.reopen();
    assert.equal(bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
    assert.equal(releaseVia(x,t,bridge),false);
    const record = detail(bridge,t.dispatch_id);
    assert.deepEqual(record,{
      phase:'RELEASE_EVIDENCE',binding:instance.binding,instance_id:instance.id,runtime_epoch:instance.epoch,
      projected:route === 'low-sequence' ? 'RUNNING' : event,terminals:[event],ledger,
      events:[{ source_ref:'fixture:event-ingress',id:'terminal-first',execution:event,evidence_refs:['fixture:event'] }],
    });
    assert.equal(bridge.receipt(t.dispatch_id)?.conflict,true);
    assert.equal(releaseVia(x,t,x.reopen()),false);
    held(x,t,bridge);
    publish('IFIX-A',x,t,bridge,{ event, ledger, route, latest_conflict:record });
  }
});

test('IFIX-B Ledger-first disagreements are durable and SyntheticCore verifies the terminal independently', () => {
  for (const [ledger,event] of pairs) {
    const { x,t,instance } = started();
    x.runtime.observe(instance.id,ledger,stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
    assert.equal(x.bridge.consume(nativeEvent(t,instance.id,{ semantics:event }),x.source).status,
      'TERMINAL_OR_EVENT_CONFLICT');
    assert.equal((detail(x.bridge,t.dispatch_id) as {ledger:string}).ledger,ledger);
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
    assert.equal(x.release(t),false);
    held(x,t);
  }
  const { x,t,instance } = started();
  x.runtime.observe(instance.id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  const proof = x.bridge.releaseEvidence(t,x.projection(t));
  assert.ok(proof);
  const lookup = x.runtime.reconcile.bind(x.runtime);
  x.runtime.reconcile = () => ({ kind:'MATCHED',instance:{ ...instance,execution:'FAILED' } });
  assert.equal(x.core.decideRelease(() => proof,x.runtime),false);
  x.runtime.reconcile = lookup;
  assert.deepEqual(x.core.store.read().release_conflicts,[{ key:globalKey(t),version:1,
    dispatch_id:t.dispatch_id,instance_id:instance.id,runtime_epoch:instance.epoch,
    projected:'SUCCEEDED',terminals:['SUCCEEDED'],independent:'FAILED' }]);
  assert.equal(x.release(t),false);
  held(x,t);
});

test('IFIX-C pre-binding trusted terminals survive a fresh journal and contradict all six ordered pairs', () => {
  for (const [event,ledger] of pairs) for (const timing of ['terminal-before-bind','terminal-after-bind']) {
    const { x,t,instance } = started('response-lost');
    assert.equal(x.bridge.consume(nativeEvent(t,instance.id,{ semantics:event,native_sequence:0 }),x.source).status,
      'PENDING_INSTANCE_ASSOCIATION');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.execution,'UNKNOWN');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.instance_id,null);
    const fresh = setup(x.dir,false);
    fresh.approve(t);
    if (timing === 'terminal-before-bind') fresh.runtime.observe(instance.id,ledger,stopped);
    const reconciled = fresh.bridge.reconcile(t.dispatch_id);
    assert.equal(reconciled.status,timing === 'terminal-before-bind' ? 'RECONCILIATION_CONFLICT' : 'MATCHED');
    assert.equal(fresh.bridge.receipt(t.dispatch_id)?.instance_id,instance.id);
    assert.equal(fresh.bridge.journal.read().events[0].disposition,'ASSOCIATED_TERMINAL_EVIDENCE');
    if (timing === 'terminal-after-bind') fresh.runtime.observe(instance.id,ledger,stopped);
    assert.equal(fresh.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
    assert.equal(fresh.release(t),false);
    assert.equal(fresh.bridge.receipt(t.dispatch_id)?.conflict,true);
    const recorded = detail(fresh.bridge,t.dispatch_id) as { ledger:string; terminals:string[] };
    assert.equal(recorded.ledger,ledger);
    assert.ok(recorded.terminals.includes(event));
    assert.equal(fresh.bridge.replay(t,fresh.projection(t),null).status,'REPLAY_BINDING_OR_STATE');
    held(fresh,t);
    publish('IFIX-C',fresh,t,fresh.bridge,{ event, ledger, timing, latest_conflict:recorded });
  }
});

test('IFIX-D unrelated, stale and unattested events do not contaminate a recovered matching instance', () => {
  const { x,t,instance } = started('response-lost');
  const event = nativeEvent(t,instance.id,{ semantics:'FAILED' });
  const cases = [
    [event,{},'HISTORY_UNVERIFIED_SOURCE'],
    [{ ...event, identity_correlation:'UNKNOWN' },x.source,'HISTORY_UNCORRELATED'],
    [{ ...event,binding:{...event.binding!,attempt:2} },x.source,'HISTORY_STALE'],
    [{ ...event,binding:{...event.binding!,logical_task_id:'other'} },x.source,'HISTORY_STALE'],
    [{ ...event,observation:{...event.observation,source_ref:'self-asserted'} },x.source,'HISTORY_UNVERIFIED_SOURCE'],
    [{ ...event,runtime_epoch:'old-epoch' },x.source,'PENDING_INSTANCE_ASSOCIATION'],
    [{ ...event,execution_instance_id:'unrelated' },x.source,'PENDING_INSTANCE_ASSOCIATION'],
  ] as const;
  for (const [data,source,status] of cases) {
    assert.equal(x.bridge.consume(data,source).status,status);
  }
  assert.equal(x.bridge.consume({ ...event,semantics:'SUCCEEDED',native_event_id:'correct' },x.source).status,
    'PENDING_INSTANCE_ASSOCIATION');
  x.runtime.observe(instance.id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.deepEqual(x.bridge.journal.read().events.slice(-3).map(r => r.disposition),
    ['HISTORY_STALE','HISTORY_STALE','ASSOCIATED_TERMINAL_EVIDENCE']);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,false);
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(x.release(t),true);
  assert.equal(x.core.current(globalKey(t))?.state,'RELEASED');
  assert.ok(x.core.claim(nextFor(t)));
  assert.equal(x.runtime.metrics().start_request_count,1);
});

function issuer(sources = new DshCapabilitySources()) {
  const observer = {}, decider = {};
  const window = { adapter_id:dshDescriptor.adapter_id, adapter_version:dshDescriptor.adapter_version,
    environment:dshDescriptor.environment, runtime_version:dshDescriptor.runtime_version,
    observed_at:90, valid_from:95, valid_until:150 };
  function observe(operation: 'start'|'resume', availability: 'AVAILABLE'|'UNAVAILABLE'|'UNKNOWN',
    overrides: Partial<typeof window> = {}) {
    const input = { ...window,...overrides,operation,availability,evidence_ref:'fixture:supervisor' };
    return sources.issue(sources.register(observer,'observation',input,input.evidence_ref),'observation',input);
  }
  function decide(operation: 'start'|'resume', admission: 'ALLOWED'|'BLOCKED'|'RESTRICTED',
    overrides: Partial<typeof window> = {}) {
    const input = { ...window,...overrides,operation,admission,decision_ref:'fixture:controller' };
    return sources.issue(sources.register(decider,'decision',input,input.decision_ref),'decision',input);
  }
  return { sources,observer,decider,window,observe,decide };
}

test('IFIX-E J05 applies pre-issued revocations only within their effective interval', () => {
  const i = issuer();
  const observations = [i.observe('start','AVAILABLE')];
  const decisions = [i.decide('start','ALLOWED'),i.decide('start','BLOCKED',{ observed_at:89, valid_from:105, valid_until:110 })];
  const evidence = { sources:i.sources,observations,decisions };
  for (const [now,admission,eligible] of [
    [104,'ALLOWED',true],[105,'BLOCKED',false],[109,'BLOCKED',false],[110,'ALLOWED',false],
  ] as const) {
    const row = normalizeDshCapabilities(now,observations,decisions,i.sources).find(r => r.operation === 'start');
    assert.equal(row?.availability,'AVAILABLE');
    assert.equal(row?.admission,admission);
    assert.equal(effectiveDshExecutionEligibility(now,'start',evidence,true),eligible);
  }
  for (const timings of [
    { observed_at:101 },{ valid_from:101 },{ valid_until:100 },{ valid_from:111,valid_until:105 },
  ]) {
    assert.equal(effectiveDshExecutionEligibility(100,'start',{
      ...evidence,decisions:[i.decide('start','ALLOWED',timings)],
    },true),false);
  }
  assert.equal(effectiveDshExecutionEligibility(Number.NaN,'start',evidence,true),false);
});

test('IFIX-F J05 verifies source, role, binding and separates effective execution eligibility', () => {
  const i = issuer();
  const seen = i.observe('start','AVAILABLE');
  const allowed = i.decide('start','ALLOWED');
  const asEvidence = (observations = [seen],decisions = [allowed]) => ({ sources:i.sources,observations,decisions });
  assert.throws(() => i.sources.register(dshDescriptor,'observation',seen,'fixture:relabelled'));
  assert.throws(() => i.sources.register({},'observation',seen,dshDescriptor.source_ref+'#/operations/start'));
  assert.throws(() => i.sources.register(i.observer,'decision',allowed,'fixture:different-reference'));
  const handle = i.sources.register(i.observer,'observation',seen,seen.evidence_ref);
  assert.throws(() => i.sources.issue(handle,'observation',{
    ...seen,environment:'unrelated',evidence_ref:'fixture:forgery',
  }));
  assert.equal(effectiveDshExecutionEligibility(100,'start',asEvidence([{...seen}],[{...allowed}]),true),false);
  assert.equal(effectiveDshExecutionEligibility(100,'start',asEvidence([i.observe('resume','AVAILABLE')]),true),false);
  for (const mismatch of [
    { environment:'other' },{ adapter_id:'other' },{ adapter_version:'wrong' },{ runtime_version:'wrong' },
  ]) assert.equal(effectiveDshExecutionEligibility(100,'start',asEvidence([i.observe('start','AVAILABLE',mismatch)]),true),false);
  for (const availability of ['UNAVAILABLE','UNKNOWN'] as const) {
    const unavailable = i.observe('start',availability);
    const row = normalizeDshCapabilities(100,[unavailable],[allowed],i.sources).find(a => a.operation === 'start');
    assert.deepEqual([row?.support,row?.evidence,row?.availability,row?.admission],
      ['NATIVE','STATIC_VERIFIED',availability,'ALLOWED']);
    assert.equal(effectiveDshExecutionEligibility(100,'start',asEvidence([unavailable]),true),false);
  }
  assert.equal(effectiveDshExecutionEligibility(100,'start',asEvidence(),false),false);
  assert.equal(effectiveDshExecutionEligibility(100,'start',asEvidence(),true),true);
});

function dshFixture() {
  const x = fixture();
  const t = task({ provider:dshDescriptor.provider_id });
  const i = issuer(x.dshAuthority);
  const available = { sources:i.sources,observations:[i.observe('start','AVAILABLE'),i.observe('resume','AVAILABLE')],
    decisions:[i.decide('start','ALLOWED'),i.decide('resume','ALLOWED')] };
  function resources(target = t) {
    const scope = JSON.stringify([target.provider,target.node,target.workspace]);
    const measured = { scope,value:1,reliable:true,observed_at:95,expires_at:140 };
    x.options.quota = { ...measured,unit:'slots',source:'fixture:quota' };
    x.options.cost = { ...measured,unit:'mock-unit',source:'fixture:cost' };
  }
  x.approve(t);
  assert.ok(x.core.claim(t));
  return { x,t,i,available,resources };
}

test('IFIX-G DSH START and REPLAY enforce independent decisions and current resources before intake', () => {
  const { x,t,i,available,resources } = dshFixture();
  x.bridge.controls.dshCapabilities = () => available;
  assert.equal(x.start(t).status,'DSH_EXECUTION_INELIGIBLE');
  resources();
  x.bridge.controls.dshCapabilities = () => ({ ...available, observations:[i.observe('start','UNAVAILABLE')] });
  assert.equal(x.start(t).status,'DSH_EXECUTION_INELIGIBLE');
  assert.equal(x.bridge.receipt(t.dispatch_id),null);
  assert.equal(x.runtime.metrics().start_request_count,0);
  x.bridge.controls.dshCapabilities = () => available;
  assert.equal(x.bridge.start(t,x.projection(t),{ launch:'drop-before-runtime' }).status,'RUNTIME_RESULT_UNKNOWN');
  assert.equal(x.runtime.sealUnstarted(t,true),true);
  x.bridge.controls.dshCapabilities = () => ({ ...available,decisions:[i.decide('start','BLOCKED')] });
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'DSH_EXECUTION_INELIGIBLE');
  assert.equal(x.bridge.find(t.dispatch_id)?.replay_used,false);
  assert.equal(x.core.current(globalKey(t))?.state,'HELD');
  assert.equal(x.runtime.metrics().start_request_count,1);
  x.time.now = 101;
  x.bridge.controls.dshCapabilities = () => ({...available, decisions:[i.decide('start','ALLOWED',{observed_at:101})]});
  assert.equal(x.bridge.replay(t,x.projection(t),null).status,'RUNNING');
  assert.equal(x.runtime.metrics().created_instance_count,1);
  assert.ok(x.bridge.journal.read().entries.some(e => e.type === 'REPLAY_ALLOWED' && e.dispatch_id === t.dispatch_id));
});

test('IFIX-H DSH RESUME requires resume and start eligibility before reading the checkpoint', () => {
  const { x,t,i,available,resources } = dshFixture();
  resources();
  x.bridge.controls.dshCapabilities = () => available;
  const launch = x.start(t);
  assert.ok(launch.instance_id);
  x.runtime.observe(launch.instance_id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(x.release(t),true);
  const next = nextFor(t);
  resources(next);
  x.approve(next);
  assert.ok(x.core.claim(next));
  trustCandidate(x,t,next);
  const cp = checkpoint(t,next);
  const revoke = [i.decide('start','ALLOWED'),i.decide('resume','BLOCKED')];
  x.bridge.controls.dshCapabilities = () => ({ ...available, decisions:revoke });
  assert.equal(x.bridge.resume(next,x.projection(next),cp,() => assert.fail('checkpoint read')).status,
    'DSH_EXECUTION_INELIGIBLE');
  assert.equal(x.runtime.metrics().start_request_count,1);
  assert.ok(x.bridge.receipt(t.dispatch_id)?.core_release_ref);
  assert.equal(x.bridge.receipt(next.dispatch_id),null);
  assert.equal(x.core.current(globalKey(t))?.state,'HELD');
  x.time.now = 101;
  x.bridge.controls.dshCapabilities = () => ({...available, decisions:[
    i.decide('start','ALLOWED'),i.decide('resume','ALLOWED',{observed_at:101}),
  ]});
  assert.equal(x.bridge.resume(next,x.projection(next),cp,() => Buffer.from('synthetic candidate patch')).status,'RUNNING');
  assert.equal(x.runtime.metrics().start_request_count,2);
});

test('IFIX-I sessionless wire facts cannot fabricate a current binding or conflict', () => {
  const { x,t,instance } = started();
  const association = binding(t,instance.id,'session-facts',1,{ expectedSession:'expected',conflict:true });
  const frames = [
    sdk('initialize','RESPONSE',{ serverInfo:{ name:'deepseek-harness-sdk-runtime',version:'0.0.1' } }),
    sdk('session/prompt','RESPONSE',{ messageId:'m',sessionId:'expected' }),
    sdk('session/query','RESPONSE',{ kind:'prompt',messageId:'m',requestId:'self-asserted' }),
    sdk('shutdown','RESPONSE',{}),
  ];
  for (const input of frames) {
    const converted = convertDshObservation(input,{...entrance,association});
    assert.equal(converted.envelope.identity_correlation,'UNKNOWN');
    assert.equal(converted.envelope.binding,null);
    assert.equal(x.bridge.consume(converted.envelope,x.source).status,'HISTORY_UNCORRELATED');
  }
  assert.equal(convertDshObservation(frames[0],{...entrance,association}).scope,'RUNTIME');
  assert.equal(convertDshObservation(frames[0],{...entrance,dispatch_ref:t.dispatch_id}).dispatch_ref,null);
  assert.equal(convertDshObservation(frames[3],{...entrance,association}).scope,'RUNTIME');
  const status = (sessionId: string) => sdk('session.status','NOTIFICATION',{sessionId,status:'idle'});
  assert.equal(convertDshObservation(status('wrong'),{...entrance,association}).envelope.binding,null);
  const matched = convertDshObservation(status('expected'),{...entrance,association});
  assert.equal(matched.envelope.identity_correlation,'CONFLICT');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,false);
  assert.equal(x.bridge.consume(matched.envelope,x.source).status,'TRUSTED_IDENTITY_CONFLICT');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,true);
  held(x,t);
});

test('IFIX-J only paired wire responses attach to the independently recorded Session', () => {
  const { x,t,instance } = started();
  const association = binding(t,instance.id,'paired',1,{ expectedSession:'expected' });
  for (const method of ['session/prompt','session/query']) {
    const registry = x.dshTransport;
    const request = sdk(method,'REQUEST',{ sessionId:'expected',contentBlocks:[] });
    const response = sdk(method,'RESPONSE', method === 'session/query' ? {kind:'prompt',messageId:'m'} : {messageId:'m'});
    const ctrl = { ...entrance,association };
    assert.equal(registry.convert(response,ctrl).envelope.binding,null);
    assert.throws(() => registry.pair(sdk(method,'REQUEST',{sessionId:'wrong',contentBlocks:[]}),response,association));
    registry.pair(request,response,association);
    const paired = registry.convert(response,ctrl);
    assert.equal(paired.envelope.identity_correlation,'MATCHED');
    assert.equal(paired.envelope.session_id,'expected');
    assert.equal(paired.envelope.binding?.dispatch_id,t.dispatch_id);
    assert.equal(paired.lifecycle,'INPUT_ENQUEUED');
    assert.equal(paired.envelope.semantics,'UNKNOWN');
    assert.equal(registry.convert({...response},ctrl).envelope.binding,null);
    assert.equal(registry.convert(response,{...ctrl,
      association:{...association,correlation:'CONFLICT'}}).envelope.binding,null);
    (response.payload as {messageId:string}).messageId = 'changed';
    assert.equal(registry.convert(response,ctrl).envelope.binding,null);
  }
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict,false);
  assert.equal(x.runtime.metrics().start_request_count,1);
});

test('IFIX-K Bridge stop evidence refresh checks all six scopes and the matched epoch before submission', () => {
  const { x,t,instance } = started();
  x.runtime.observe(instance.id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  for (const scope of STOP_SCOPES) for (const state of ['ACTIVE','UNKNOWN'] as const) {
    x.runtime.observe(instance.id,'SUCCEEDED',{...stopped,[scope]:state});
    assert.equal(x.bridge.receipt(t.dispatch_id)?.stop_observation,'STOP_CONFIRMED');
    assert.equal(x.bridge.releaseEvidence(t,x.projection(t)),null);
    assert.equal(x.release(t),false);
    held(x,t);
  }
  x.runtime.observe(instance.id,'SUCCEEDED',stopped);
  const verify = x.runtime.verify_stop.bind(x.runtime);
  x.runtime.verify_stop = id => ({...verify(id),epoch:'other-epoch'});
  assert.equal(x.bridge.releaseEvidence(t,x.projection(t)),null);
  x.runtime.verify_stop = id => ({...verify(id),scopes:{instance:'STOPPED'}});
  assert.equal(x.bridge.releaseEvidence(t,x.projection(t)),null);
  assert.equal(x.bridge.journal.read().entries.some(e => e.type === 'RELEASE_EVIDENCE_SUBMITTED'),false);
  x.runtime.verify_stop = verify;
  assert.equal(x.release(t),true);
  assert.equal(x.core.current(globalKey(t))?.state,'RELEASED');
  assert.ok(x.core.claim(nextFor(t)));
});

test('IFIX-L corrected FX06 obs-2 records scope-specific unknown without inheriting obs-1', () => {
  for (const [fixtureId,scope,earlier,earlierState] of [
    ['fx06-process-tree-jobs-unknown','background_jobs','process_tree','STOPPED'],
    ['fx06-remote-other-writers','other_writers','remote_runs','ACTIVE'],
  ] as const) {
    const row = m03Fixtures().find(f => f.fixture_id === fixtureId);
    assert.ok(row);
    const [one,two] = row.observations;
    assert.equal(one.envelope.stop_observation?.scopes[earlier],earlierState);
    assert.equal(two.envelope.stop_observation?.scopes[earlier],'UNKNOWN');
    assert.equal(two.envelope.stop_observation?.scopes[scope],'UNKNOWN');
    assert.equal((two.raw as { observed_scope?: string }).observed_scope,scope);
    assert.deepEqual(two.envelope.evidence_refs,[two.original.evidence_ref]);
    assert.equal(two.envelope.observed_at,two.original.observed_at);
    assert.equal(two.original.source,'SUPERVISOR');
    assert.ok(row.unknowns.some(item => item.field === scope));
  }
});

test('IFIX-M recovered binding rechecks exact legacy history without promoting stale or untrusted rows', () => {
  const { x,t,instance } = started('response-lost');
  const row = nativeEvent(t,instance.id,{ semantics:'FAILED', native_event_id:'legacy-bound' });
  const unrelated = nativeEvent(t,'mismatched',{ semantics:'CANCELLED',native_event_id:'legacy-stale' });
  // This is the durable shape written by the reviewed version before it knew
  // the instance. Include its ordinary stale and source-rejected controls.
  x.bridge.journal.update(j => {
    const current = j.intents[0];
    current.instance = {...instance,execution:'SUCCEEDED'};
    current.resolution = 'MATCHED';
    current.reconciled = true;
    current.execution = 'SUCCEEDED';
    current.terminals = ['SUCCEEDED'];
    j.events.push({event:unrelated,disposition:'HISTORY_STALE',source_ref:'fixture:event-ingress'});
    j.events.push({event:{...row,native_event_id:'unverified'},disposition:'HISTORY_UNVERIFIED_SOURCE',source_ref:null});
    j.events.push({event:row,disposition:'HISTORY_STALE',source_ref:'fixture:event-ingress'});
  });
  x.runtime.observe(instance.id,'SUCCEEDED',stopped);
  const bridge = x.reopen();
  assert.equal(bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(releaseVia(x,t,bridge),false);
  assert.deepEqual(bridge.journal.read().events.map(record => record.disposition),
    ['HISTORY_STALE','HISTORY_UNVERIFIED_SOURCE','ASSOCIATED_TERMINAL_EVIDENCE']);
  const recorded = detail(bridge,t.dispatch_id) as { events:{id:string}[] };
  assert.deepEqual(recorded.events.map(item => item.id),['legacy-bound']);
  held(x,t,bridge);
});

test('IFIX-N an old Attempt cannot poison an unbound current attempt after response loss', () => {
  const { x,t,instance } = started();
  x.runtime.observe(instance.id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(x.release(t),true);
  const next = nextFor(t);
  x.approve(next);
  assert.ok(x.core.claim(next));
  trustCandidate(x,t,next);
  const start = x.runtime.start.bind(x.runtime);
  x.runtime.start = (task,mode,_fault,authorize) => start(task,mode,'response-lost',authorize);
  assert.equal(x.bridge.resume(next,x.projection(next),checkpoint(t,next),
    () => Buffer.from('synthetic candidate patch')).status,'RUNTIME_RESULT_UNKNOWN');
  const ledger = x.runtime.reconcile(next);
  assert.ok(ledger.kind === 'MATCHED');
  const late = nativeEvent(t,instance.id,{ semantics:'FAILED' });
  assert.equal(x.bridge.consume(late,x.source).status,'HISTORY_STALE');
  assert.equal(x.bridge.consume(nativeEvent(next,ledger.instance.id,{semantics:'SUCCEEDED'}),x.source).status,
    'PENDING_INSTANCE_ASSOCIATION');
  x.runtime.observe(ledger.instance.id,'SUCCEEDED',stopped);
  assert.equal(x.bridge.reconcile(next.dispatch_id).status,'MATCHED');
  assert.equal(x.bridge.verify_stop(next.dispatch_id).status,'STOP_CONFIRMED');
  assert.equal(x.release(next),true);
  assert.equal(x.bridge.receipt(next.dispatch_id)?.conflict,false);
  assert.equal(x.core.current(globalKey(next))?.state,'RELEASED');
  assert.equal(x.runtime.metrics().start_request_count,2);
  publish('IFIX-N',x,next,x.bridge,{old_event:'HISTORY_STALE'});
});
