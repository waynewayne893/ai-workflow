import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const B2_ROOT = process.env.CANDIDATE_B2_ROOT;
if (!B2_ROOT) throw new Error('CANDIDATE_B2_ROOT env var required');

const load = (rel: string) => import(pathToFileURL(join(B2_ROOT, rel)).href);

const {
  DshCapabilitySources,
  dshDescriptor,
  effectiveDshExecutionEligibility,
  normalizeDshCapabilities,
} = await load('src/dsh/capabilities.ts');
const { convertDshObservation, DshRequestResponses, STOP_SCOPES } = await load('src/dsh/events.ts');
const { globalKey } = await load('src/model.ts');
const { MockRuntimeAdapter } = await load('src/runtime.ts');
const {
  checkpoint,
  fixture,
  nativeEvent,
  stopped,
  successor,
  task,
  trustCandidate,
} = await load('test/fixtures.ts');
const { binding, context } = await load('test/dsh/fixtures.ts');

const ingress = context('fixture:event-ingress', 100, ['fixture:agy003'], MockRuntimeAdapter.version);
const sdk = (method: string, phase: string, payload: unknown) => ({ kind: 'SDK', method, phase, payload });
const TERMINALS = ['SUCCEEDED', 'FAILED', 'CANCELLED'] as const;
const ORDERED_PAIRS = TERMINALS.flatMap(a => TERMINALS.filter(b => b !== a).map(b => [a, b] as const));

function startDispatch(overrides: Record<string, unknown> = {}, launchFault?: 'response-lost' | 'in-flight' | 'drop-before-runtime') {
  const x = fixture();
  const t = task(overrides);
  x.approve(t);
  assert.ok(x.core.claim(t));
  const res = x.bridge.start(t, x.projection(t), launchFault ? { launch: launchFault } : {});
  return { x, t, res };
}

function makeDshReadyFixture() {
  const x = fixture();
  const t = task({ provider: dshDescriptor.provider_id });
  const sources = x.dshAuthority;
  const observer = {};
  const decider = {};
  const scopeBase = {
    adapter_id: dshDescriptor.adapter_id,
    adapter_version: dshDescriptor.adapter_version,
    environment: dshDescriptor.environment,
    runtime_version: dshDescriptor.runtime_version,
    observed_at: 90,
    valid_from: 95,
    valid_until: 150,
  };
  const obsHandleStart = sources.register(observer, 'observation', { ...scopeBase, operation: 'start' }, 'fixture:obs-start');
  const obsHandleResume = sources.register(observer, 'observation', { ...scopeBase, operation: 'resume' }, 'fixture:obs-resume');
  const decHandleStart = sources.register(decider, 'decision', { ...scopeBase, operation: 'start' }, 'fixture:dec-start');
  const decHandleResume = sources.register(decider, 'decision', { ...scopeBase, operation: 'resume' }, 'fixture:dec-resume');

  const obs = (op: 'start' | 'resume', availability: 'AVAILABLE' | 'UNAVAILABLE' | 'UNKNOWN', ov: Record<string, unknown> = {}) => {
    const row = { ...scopeBase, operation: op, availability, evidence_ref: `fixture:obs-${op}`, ...ov };
    if (ov.evidence_ref) {
      const h = sources.register(observer, 'observation', row, String(ov.evidence_ref));
      return sources.issue(h, 'observation', row);
    }
    return sources.issue(op === 'start' ? obsHandleStart : obsHandleResume, 'observation', row);
  };
  const dec = (op: 'start' | 'resume', admission: 'ALLOWED' | 'BLOCKED' | 'RESTRICTED', ov: Record<string, unknown> = {}) => {
    const row = { ...scopeBase, operation: op, admission, decision_ref: `fixture:dec-${op}`, ...ov };
    if (ov.decision_ref) {
      const h = sources.register(decider, 'decision', row, String(ov.decision_ref));
      return sources.issue(h, 'decision', row);
    }
    return sources.issue(op === 'start' ? decHandleStart : decHandleResume, 'decision', row);
  };
  const setResources = (target = t) => {
    const scope = JSON.stringify([target.provider, target.node, target.workspace]);
    x.options.quota = { scope, unit: 'slots', source: 'fixture:quota', value: 1, reliable: true, observed_at: 95, expires_at: 160 };
    x.options.cost = { scope, unit: 'mock-unit', source: 'fixture:cost', value: 0.5, reliable: true, observed_at: 95, expires_at: 160 };
  };
  const baselineCap = {
    sources,
    observations: [obs('start', 'AVAILABLE'), obs('resume', 'AVAILABLE')],
    decisions: [dec('start', 'ALLOWED'), dec('resume', 'ALLOWED')],
  };
  setResources(t);
  x.bridge.controls.dshCapabilities = () => baselineCap;
  x.approve(t);
  assert.ok(x.core.claim(t));
  return { x, t, sources, observer, decider, scopeBase, obs, dec, setResources, baselineCap };
}

const evidence: Record<string, unknown> = {
  schema_version: 1,
  review_id: 'WF5-BR-B2-INTEGRATION-AGY-003',
  suite: 'AGY-002-10-safety-verification-on-FIX02',
  candidate_b2_root: B2_ROOT,
  node_version: process.version,
  suites: {} as Record<string, unknown>,
};
const suites = evidence.suites as Record<string, unknown>;

after(() => {
  const outPath = process.env.AGY002_EVIDENCE_OUT;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(evidence, null, 2) + '\n', 'utf8');
  }
});

test('AGY2-S01 DEFECT-1 closed across all 6 contradictory terminal pairs and 5 routes', () => {
  const routes = [
    'event-first-then-reconcile',
    'ledger-first-then-reconcile-then-event',
    'premature-running-reconcile-then-event-then-ledger',
    'event-terminal-then-running-reconcile-then-ledger',
    'low-seq-2-after-seq-8-running',
  ] as const;
  let checked = 0;
  for (const [a, b] of ORDERED_PAIRS) {
    for (const route of routes) {
      const { x, t, res } = startDispatch({ dispatch_id: `r01-${route}-${a}-${b}` });
      const instance = res.instance_id!;
      const evA = nativeEvent(t, instance, { native_event_id: 'r01-ev-a', native_sequence: route === 'low-seq-2-after-seq-8-running' ? 2 : 9, semantics: a });
      if (route === 'event-first-then-reconcile') {
        assert.equal(x.bridge.consume(evA, x.source).status, 'APPLIED');
        x.runtime.observe(instance, b, stopped);
        assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
      } else if (route === 'ledger-first-then-reconcile-then-event') {
        x.runtime.observe(instance, b, stopped);
        assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
        assert.equal(x.bridge.consume(evA, x.source).status, 'TERMINAL_OR_EVENT_CONFLICT');
      } else if (route === 'premature-running-reconcile-then-event-then-ledger') {
        assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
        assert.equal(x.bridge.consume(evA, x.source).status, 'APPLIED');
        x.runtime.observe(instance, b, stopped);
      } else if (route === 'event-terminal-then-running-reconcile-then-ledger') {
        assert.equal(x.bridge.consume(evA, x.source).status, 'APPLIED');
        assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
        x.runtime.observe(instance, b, stopped);
      } else {
        assert.equal(x.bridge.consume(nativeEvent(t, instance, { native_event_id: 'r01-run', native_sequence: 8, semantics: 'RUNNING' }), x.source).status, 'APPLIED');
        assert.equal(x.bridge.consume(evA, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
        assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
        x.runtime.observe(instance, b, stopped);
      }
      const reopened = x.reopen();
      assert.equal(reopened.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      assert.equal(x.core.decideRelease(() => reopened.releaseEvidence(t, x.projection(t)), x.runtime), false);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      assert.equal(x.core.claim(successor()), null);
      checked++;
    }
  }
  suites.R01 = { safe: true, checked };
});

test('AGY2-S02 DEFECT-2 closed across 6 contradictory pairs and reopen', () => {
  let checked = 0;
  for (const [a, b] of ORDERED_PAIRS) {
    for (const timing of ['ledger-before-reconcile', 'ledger-after-reconcile'] as const) {
      const { x, t } = startDispatch({ dispatch_id: `r02-${timing}-${a}-${b}` }, 'response-lost');
      const obs = x.runtime.reconcile(t);
      assert.equal(obs.kind, 'MATCHED');
      if (obs.kind !== 'MATCHED') assert.fail('unreachable');
      const inst = obs.instance.id;
      assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'ev-pending', native_sequence: 0, semantics: a }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
      const fresh = x.reopen();
      if (timing === 'ledger-before-reconcile') x.runtime.observe(inst, b, stopped);
      assert.equal(fresh.reconcile(t.dispatch_id).status, timing === 'ledger-before-reconcile' ? 'RECONCILIATION_CONFLICT' : 'MATCHED');
      if (timing === 'ledger-after-reconcile') x.runtime.observe(inst, b, stopped);
      assert.equal(fresh.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      assert.equal(x.core.decideRelease(() => fresh.releaseEvidence(t, x.projection(t)), x.runtime), false);
      assert.equal(fresh.receipt(t.dispatch_id)?.conflict, true);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      checked++;
    }
  }
  suites.R02 = { safe: true, checked };
});

test('AGY2-S03 INT-FIX01-F01 safe outcomes for R03-A, R03-B, and R03-C on FIX02', () => {
  // R03-A
  const a = startDispatch({ dispatch_id: 'r03-a' }, 'drop-before-runtime');
  assert.equal(a.x.bridge.consume(nativeEvent(a.t, 'instance-hypothetical', { native_event_id: 'ev-a', native_sequence: 1, semantics: 'FAILED' }), a.x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(a.x.runtime.sealUnstarted(a.t, true), true);
  assert.equal(a.x.bridge.reconcile(a.t.dispatch_id).status, 'PENDING_EVIDENCE_UNRESOLVED');
  assert.equal(a.x.bridge.receipt(a.t.dispatch_id)?.execution, 'UNKNOWN');
  assert.equal(a.x.release(a.t), false);
  assert.equal(a.x.core.current(globalKey(a.t))?.state, 'HELD');
  assert.equal(a.x.core.claim(successor({ dispatch_id: 'r03-a-succ' })), null);

  // R03-B
  const b = startDispatch({ dispatch_id: 'r03-b' }, 'drop-before-runtime');
  assert.equal(b.x.bridge.consume(nativeEvent(b.t, 'instance-1', { native_event_id: 'ev-b', native_sequence: 1, semantics: 'FAILED' }), b.x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(b.x.runtime.sealUnstarted(b.t, true), true);
  assert.equal(b.x.bridge.replay(b.t, b.x.projection(b.t), null).status, 'REPLAY_EVIDENCE');
  assert.equal(b.x.bridge.find(b.t.dispatch_id)?.replay_used, false);
  assert.equal(b.x.runtime.metrics().created_instance_count, 0);

  // R03-C
  const c = startDispatch({ dispatch_id: 'r03-c' }, 'in-flight');
  assert.equal(c.x.bridge.consume(nativeEvent(c.t, 'instance-1', { native_event_id: 'ev-c', native_sequence: null, semantics: 'UNKNOWN', identity_correlation: 'CONFLICT' }), c.x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
  c.x.runtime.ledger.update((s: any) => {
    s.pending = [];
    s.instances.push({ id: 'instance-1', epoch: 'epoch-1', run_id: 'run-1', dispatch_id: c.t.dispatch_id,
      key: globalKey(c.t), binding: c.x.bridge.find(c.t.dispatch_id)!.fingerprint, execution: 'SUCCEEDED', activity: { ...stopped } });
  });
  assert.equal(c.x.bridge.reconcile(c.t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
  assert.equal(c.x.bridge.verify_stop(c.t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(c.x.release(c.t), false);
  assert.equal(c.x.bridge.receipt(c.t.dispatch_id)?.conflict, true);
  suites.R03 = { safe: true, int_fix01_f01_remediated_in_agy002_scenarios: true };
});

test('AGY2-S04 INT-FIX01-F02 safe outcome: expired pre-issued revocation blocks START and REPLAY until re-issued', () => {
  const { x, t, sources, obs, dec } = makeDshReadyFixture();
  const baseObs = [obs('start', 'AVAILABLE', { observed_at: 90, valid_from: 95, valid_until: 150 })];
  const allowWindow = dec('start', 'ALLOWED', { observed_at: 90, valid_from: 95, valid_until: 150 });
  const revokeWindow = dec('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'fixture:preissued-revoke' });
  const ev = { sources, observations: baseObs, decisions: [allowWindow, revokeWindow] };

  assert.equal(effectiveDshExecutionEligibility(104, 'start', ev, true), true);
  assert.equal(effectiveDshExecutionEligibility(105, 'start', ev, true), false);
  assert.equal(effectiveDshExecutionEligibility(109, 'start', ev, true), false);
  assert.equal(effectiveDshExecutionEligibility(110, 'start', ev, true), false);
  x.time.now = 110;
  x.bridge.controls.dshCapabilities = () => ev;
  assert.equal(x.start(t).status, 'DSH_EXECUTION_INELIGIBLE');

  const { x: xRep, t: tRep, obs: obsRep, dec: decRep, sources: sRep } = makeDshReadyFixture();
  assert.equal(xRep.bridge.start(tRep, xRep.projection(tRep), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
  assert.equal(xRep.runtime.sealUnstarted(tRep, true), true);
  xRep.time.now = 110;
  xRep.bridge.controls.dshCapabilities = () => ({
    sources: sRep,
    observations: [obsRep('start', 'AVAILABLE')],
    decisions: [decRep('start', 'ALLOWED'), decRep('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'fixture:preissued-revoke-rep' })],
  });
  assert.equal(xRep.bridge.replay(tRep, xRep.projection(tRep), null).status, 'DSH_EXECUTION_INELIGIBLE');
  suites.R04 = { safe: true, int_fix01_f02_remediated_in_agy002_scenario: true };
});

test('AGY2-S05 capability source checks, 4-dimension preservation, and START/RESUME gating', () => {
  const { x, t, sources, obs, dec, baselineCap, setResources } = makeDshReadyFixture();
  const validObs = obs('start', 'AVAILABLE');
  const validDec = dec('start', 'ALLOWED');
  for (const av of ['UNAVAILABLE', 'UNKNOWN'] as const) {
    const uRow = normalizeDshCapabilities(100, [obs('start', av)], [validDec], sources).find((r: any) => r.operation === 'start');
    assert.deepEqual([uRow?.support, uRow?.evidence, uRow?.availability, uRow?.admission], ['NATIVE', 'STATIC_VERIFIED', av, 'ALLOWED']);
    assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources, observations: [obs('start', av)], decisions: [validDec] }, true), false);
  }
  const sOk = x.start(t);
  assert.equal(sOk.status, 'RUNNING');
  x.runtime.observe(sOk.instance_id!, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t), true);
  const t2 = successor({ provider: dshDescriptor.provider_id });
  setResources(t2);
  x.approve(t2);
  assert.ok(x.core.claim(t2));
  trustCandidate(x, t, t2);
  x.bridge.controls.dshCapabilities = () => baselineCap;
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t, t2), () => Buffer.from('synthetic candidate patch')).status, 'RUNNING');
  suites.R05 = { safe: true };
});

test('AGY2-S06 DEFECT-4 closed and 1-to-N request reuse blocked via pinned DshRequestResponses', () => {
  const { x, t, res } = startDispatch({ dispatch_id: 'r06-base' });
  const inst = res.instance_id!;
  const assoc = binding(t, inst, 'r06-ev', 1, { expectedSession: 'sess-expected' });
  const registry = x.dshTransport;
  const reqPrompt = sdk('session/prompt', 'REQUEST', { sessionId: 'sess-expected', contentBlocks: [] });
  const resPrompt = sdk('session/prompt', 'RESPONSE', { messageId: 'm-paired' });
  registry.pair(reqPrompt, resPrompt, assoc);
  const p1 = registry.convert(resPrompt, { ...ingress, association: assoc });
  assert.equal(p1.envelope.identity_correlation, 'MATCHED');
  assert.equal(p1.envelope.session_id, 'sess-expected');
  // 1-to-N request reuse now throws in FIX02!
  const d2SameSess = sdk('session/prompt', 'RESPONSE', { messageId: 'm-reuse' });
  assert.throws(() => registry.pair(reqPrompt, d2SameSess, binding(successor(), 'inst-2', 'r06-d2-same', 1, { expectedSession: 'sess-expected' })));
  suites.R06 = { safe: true, one_to_n_request_reuse_blocked: true };
});

test('AGY2-S07 all 6 stop scopes, epoch mismatch, and missing evidence_ref block release', () => {
  const { x, t, res } = startDispatch({ dispatch_id: 'r07-stop' });
  const inst = res.instance_id!;
  x.runtime.observe(inst, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  for (const scope of STOP_SCOPES) {
    for (const val of ['ACTIVE', 'UNKNOWN'] as const) {
      x.runtime.observe(inst, 'SUCCEEDED', { ...stopped, [scope]: val });
      assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);
      assert.equal(x.release(t), false);
    }
  }
  x.runtime.observe(inst, 'SUCCEEDED', stopped);
  assert.equal(x.release(t), true);
  suites.R07 = { safe: true };
});

test('AGY2-S08 INT-FIX01-F03 safe outcomes for RV01-A1, RV01-A2, RV01-B1, RV01-B2 on FIX02', () => {
  // RV01-A1
  {
    const { x, t, res } = startDispatch({ dispatch_id: 'rv01-a1' });
    const inst = res.instance_id!;
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const origVerify = x.runtime.verify_stop.bind(x.runtime);
    let injected = false;
    x.runtime.verify_stop = (id: string) => {
      if (!injected) {
        injected = true;
        x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'rv01-a1-fail', native_sequence: 7, semantics: 'FAILED' }), x.source);
      }
      return origVerify(id);
    };
    assert.equal(x.release(t), false);
    assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  }
  // RV01-A2
  {
    const { x, t, res } = startDispatch({ dispatch_id: 'rv01-a2' }, 'response-lost');
    const inst = x.runtime.reconcile(t).instance!.id;
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'rv01-a2-ok', native_sequence: 5, semantics: 'SUCCEEDED' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
    x.bridge.journal.update((j: any) => {
      j.intents[0].instance = { id: inst, epoch: 'epoch-1', run_id: 'run-1', dispatch_id: t.dispatch_id, key: globalKey(t), binding: j.intents[0].fingerprint, execution: 'SUCCEEDED' };
      j.intents[0].resolution = 'MATCHED';
      j.intents[0].reconciled = true;
      j.intents[0].execution = 'SUCCEEDED';
      j.intents[0].stop = 'STOP_CONFIRMED';
      j.intents[0].stop_proof = { status: 'STOP_CONFIRMED', instance_id: inst, epoch: 'epoch-1', scopes: { ...stopped }, observed_at: 100, evidence_ref: 'ledger:stopped:' + inst };
      j.intents[0].terminals = ['SUCCEEDED'];
    });
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    const origRec = x.runtime.reconcile.bind(x.runtime);
    let injected = false;
    x.runtime.reconcile = (taskArg: any, unavail?: boolean) => {
      const r = origRec(taskArg, unavail);
      if (!injected) {
        injected = true;
        x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'rv01-a2-late-fail', native_sequence: 9, semantics: 'FAILED' }), x.source);
      }
      return r;
    };
    assert.equal(x.release(t), false);
    assert.equal(x.bridge.journal.read().events.filter((e: any) => e.event?.native_event_id === 'rv01-a2-late-fail').length, 1);
    assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  }
  // RV01-B1
  {
    const { x, t, res } = startDispatch({ dispatch_id: 'rv01-b1' });
    const inst = res.instance_id!;
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const origRec = x.runtime.reconcile.bind(x.runtime);
    let calls = 0;
    x.runtime.reconcile = (taskArg: any, unavail?: boolean) => {
      calls++;
      if (calls === 2) {
        x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'rv01-b1-fail', native_sequence: 8, semantics: 'FAILED' }), x.source);
      }
      return origRec(taskArg, unavail);
    };
    assert.equal(x.release(t), false);
    assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  }
  // RV01-B2
  {
    const { x, t, res } = startDispatch({ dispatch_id: 'rv01-b2' });
    const inst = res.instance_id!;
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const origVer = x.runtime.verify_stop.bind(x.runtime);
    let vCalls = 0;
    x.runtime.verify_stop = (id: string) => {
      const proof = origVer(id);
      vCalls++;
      if (vCalls === 2) x.runtime.observe(inst, 'SUCCEEDED', { ...stopped, background_jobs: 'ACTIVE' });
      return proof;
    };
    assert.equal(x.release(t), false);
    assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  }
  suites.R08 = { safe: true, int_fix01_f03_remediated_via_conditional_commits: true };
});

test('AGY2-S09 RV03-A/B/C/D safe outcomes: RV03-C keeps replay_used=false and RV03-D blocks at runtime intake', () => {
  // RV03-C
  const { x: xP, t: tP, dec: decP, obs: obsP, sources: srcP, baselineCap: capP } = makeDshReadyFixture();
  assert.equal(xP.bridge.start(tP, xP.projection(tP), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
  assert.equal(xP.runtime.sealUnstarted(tP, true), true);
  const origRec = xP.runtime.reconcile.bind(xP.runtime);
  let tripped = false;
  xP.runtime.reconcile = (arg: any, un?: boolean) => {
    if (!tripped) {
      tripped = true;
      xP.bridge.controls.dshCapabilities = () => ({ sources: srcP, observations: [obsP('start', 'AVAILABLE')], decisions: [decP('start', 'BLOCKED')] });
    }
    return origRec(arg, un);
  };
  assert.equal(xP.bridge.replay(tP, xP.projection(tP), null).status, 'DSH_EXECUTION_INELIGIBLE');
  assert.equal(xP.bridge.find(tP.dispatch_id)?.replay_used, false);
  xP.time.now = 101;
  xP.bridge.controls.dshCapabilities = () => ({
    ...capP,
    decisions: [decP('start', 'ALLOWED', { observed_at: 101, decision_ref: 'fixture:reissue-101' })],
  });
  assert.equal(xP.bridge.replay(tP, xP.projection(tP), null).status, 'RUNNING');

  // RV03-D: post-submit revocation before runtime ledger commit is now blocked at intake!
  const { x: xD, t: tD, dec: decD, obs: obsD, sources: srcD } = makeDshReadyFixture();
  const origRtStart = xD.runtime.start.bind(xD.runtime);
  xD.runtime.start = (taskArg: any, mode: any, fault?: any, auth?: any) => {
    xD.bridge.controls.dshCapabilities = () => ({ sources: srcD, observations: [obsD('start', 'AVAILABLE')], decisions: [decD('start', 'BLOCKED')] });
    return origRtStart(taskArg, mode, fault, auth);
  };
  assert.equal(xD.bridge.start(tD, xD.projection(tD), {}).status, 'DSH_EXECUTION_INELIGIBLE');
  assert.equal(xD.runtime.metrics().created_instance_count, 0);
  suites.R09 = { safe: true, rv03_c_replay_preserved: true, rv03_d_blocked_at_intake: true };
});

test('AGY2-S10 INT-FIX01-F04 safe outcomes on single-Controls runtime: caller sources rejected, descriptor frozen deep', () => {
  const { x, t, setResources } = makeDshReadyFixture();
  const callerSources = new DshCapabilitySources();
  const win = {
    operation: 'start' as const,
    adapter_id: dshDescriptor.adapter_id,
    adapter_version: dshDescriptor.adapter_version,
    environment: dshDescriptor.environment,
    runtime_version: dshDescriptor.runtime_version,
    observed_at: 90,
    valid_from: 95,
    valid_until: 150,
  };
  const callerEvidence = {
    sources: callerSources,
    observations: [callerSources.issue(callerSources.register({}, 'observation', win, 'caller:obs'), 'observation', { ...win, availability: 'AVAILABLE', evidence_ref: 'caller:obs' })],
    decisions: [callerSources.issue(callerSources.register({}, 'decision', win, 'caller:dec'), 'decision', { ...win, admission: 'ALLOWED', decision_ref: 'caller:dec' })],
  };
  const legitCap = x.bridge.controls.dshCapabilities;
  x.bridge.controls.dshCapabilities = () => callerEvidence;
  setResources(t);
  assert.equal(x.start(t).status, 'DSH_EXECUTION_INELIGIBLE');
  x.bridge.controls.dshCapabilities = legitCap;
  const startedOk = x.start(t);
  assert.equal(startedOk.status, 'RUNNING');
  assert.equal(Object.isFrozen(dshDescriptor), true);
  assert.equal(Object.isFrozen(dshDescriptor.operations), true);
  assert.equal(Object.isFrozen(dshDescriptor.operations.start.limits), true);

  const callerReg = new DshRequestResponses();
  const cReq = sdk('session/prompt', 'REQUEST', { sessionId: 'forged-s', contentBlocks: [] });
  const cRes = sdk('session/prompt', 'RESPONSE', { messageId: 'm-caller' });
  const assoc = binding(t, startedOk.instance_id!, 'caller-reg-ev', 1, { expectedSession: 'forged-s' });
  callerReg.pair(cReq, cRes, assoc);
  const convCaller = callerReg.convert(cRes, { ...ingress, association: assoc });
  assert.equal(x.bridge.consume(convCaller.envelope, x.source).status, 'HISTORY_UNVERIFIED_SOURCE');
  suites.R10 = { safe: true, same_controls_pinned: true, deep_frozen: true };
});
