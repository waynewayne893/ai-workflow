import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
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
const { INPUT_SHA, INTERFACE_VERSION } = await load('src/capabilities.ts');
const { globalKey, terminal } = await load('src/model.ts');
const { MockRuntimeAdapter } = await load('src/runtime.ts');
const {
  checkpoint,
  fixture,
  idem,
  nativeEvent,
  stopped,
  successor,
  task,
  trustCandidate,
} = await load('test/fixtures.ts');
const { binding, context } = await load('test/dsh/fixtures.ts');

const ingress = context('fixture:event-ingress', 100, ['fixture:agy002'], MockRuntimeAdapter.version);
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
  const sources = new DshCapabilitySources();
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
  review_id: 'WF5-BR-B2-INTEGRATION-AGY-002',
  candidate_b2_root: B2_ROOT,
  node_version: process.version,
  suites: {} as Record<string, unknown>,
};
const suites = evidence.suites as Record<string, unknown>;

after(() => {
  const outPath = process.env.BOUNDARY_EVIDENCE_OUT;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(evidence, null, 2) + '\n', 'utf8');
  }
});

test('R01 DEFECT-1 independent regression across all 6 contradictory terminal pairs, timings, reopen, and controls', () => {
  const routes = [
    'event-first-then-reconcile',
    'ledger-first-then-reconcile-then-event',
    'premature-running-reconcile-then-event-then-ledger',
    'event-terminal-then-running-reconcile-then-ledger',
    'low-seq-2-after-seq-8-running',
  ] as const;

  let checkedCombinations = 0;
  for (const [a, b] of ORDERED_PAIRS) {
    for (const route of routes) {
      const { x, t, res } = startDispatch({ dispatch_id: `r01-${route}-${a}-${b}` });
      assert.equal(res.status, 'RUNNING');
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
      const released1 = x.core.decideRelease(() => reopened.releaseEvidence(t, x.projection(t)), x.runtime);
      const released2 = x.core.decideRelease(() => x.reopen().releaseEvidence(t, x.projection(t)), x.runtime);
      assert.equal(released1, false);
      assert.equal(released2, false);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      assert.equal(reopened.receipt(t.dispatch_id)?.conflict, true);
      assert.ok(reopened.journal.read().entries.some((e: any) => e.type === 'TERMINAL_EVIDENCE_CONFLICT' && e.dispatch_id === t.dispatch_id));
      assert.equal(x.core.claim(successor()), null);
      assert.equal(x.bridge.start(successor(), x.projection(successor())).status, 'PROJECTION_BINDING');
      assert.deepEqual(x.runtime.metrics().start_request_count, 1);
      assert.deepEqual(x.runtime.metrics().created_instance_count, 1);
      assert.deepEqual(x.runtime.metrics().side_effect_count, 1);
      checkedCombinations++;
    }
  }

  // Positive control: legal matching terminals release cleanly
  for (const state of TERMINALS) {
    const { x, t, res } = startDispatch({ dispatch_id: `r01-ok-${state}` });
    const inst = res.instance_id!;
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: `ev-${state}`, native_sequence: 5, semantics: state }), x.source).status, 'APPLIED');
    x.runtime.observe(inst, state, stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    assert.equal(x.release(t), true);
    assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');
    const next = successor();
    x.approve(next);
    assert.ok(x.core.claim(next));
    trustCandidate(x, t, next);
    assert.equal(x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => Buffer.from('synthetic candidate patch')).status, 'RUNNING');
    assert.equal(x.runtime.metrics().start_request_count, 2);
    assert.equal(x.runtime.metrics().created_instance_count, 2);
  }

  suites.R01 = {
    status: 'PASS',
    defect1_closed: true,
    checked_contradictory_combinations: checkedCombinations,
    matching_controls_passed: 3,
  };
});

test('R02 DEFECT-2 independent regression across 6 contradictory pairs, reopen, contamination guards, and controls', () => {
  let combinations = 0;
  for (const [a, b] of ORDERED_PAIRS) {
    for (const timing of ['ledger-before-reconcile', 'ledger-after-reconcile'] as const) {
      const { x, t, res } = startDispatch({ dispatch_id: `r02-${timing}-${a}-${b}` }, 'response-lost');
      assert.equal(res.status, 'RUNTIME_RESULT_UNKNOWN');
      const obs = x.runtime.reconcile(t);
      assert.equal(obs.kind, 'MATCHED');
      if (obs.kind !== 'MATCHED') assert.fail('unreachable');
      const instanceId = obs.instance.id;

      // Consume trusted terminal during SUBMISSION_UNKNOWN
      assert.equal(x.bridge.consume(nativeEvent(t, instanceId, { native_event_id: 'ev-pending', native_sequence: 0, semantics: a }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
      assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'UNKNOWN');

      // Reopen journal in fresh Bridge/Core/Runtime handle
      const fresh = x.reopen();
      if (timing === 'ledger-before-reconcile') {
        x.runtime.observe(instanceId, b, stopped);
      }
      const rec = fresh.reconcile(t.dispatch_id);
      assert.equal(rec.status, timing === 'ledger-before-reconcile' ? 'RECONCILIATION_CONFLICT' : 'MATCHED');
      if (timing === 'ledger-after-reconcile') {
        x.runtime.observe(instanceId, b, stopped);
      }
      assert.equal(fresh.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      const rel = x.core.decideRelease(() => fresh.releaseEvidence(t, x.projection(t)), x.runtime);
      assert.equal(rel, false);
      assert.equal(fresh.receipt(t.dispatch_id)?.conflict, true);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      assert.equal(x.core.claim(successor()), null);
      assert.equal(x.runtime.metrics().created_instance_count, 1);
      combinations++;
    }
  }

  // Contamination guards + history preservation + legal control
  const { x, t } = startDispatch({ dispatch_id: 'r02-isolation' }, 'response-lost');
  const obs = x.runtime.reconcile(t);
  assert.equal(obs.kind, 'MATCHED');
  if (obs.kind !== 'MATCHED') assert.fail('unreachable');
  const realInst = obs.instance.id;
  assert.equal(x.bridge.consume(nativeEvent(t, realInst, { native_event_id: 'wrong-att', semantics: 'FAILED', binding: { ...binding(t, realInst, 'x', 1).binding, attempt: 9 } }), x.source).status, 'HISTORY_STALE');
  assert.equal(x.bridge.consume(nativeEvent(t, realInst, { native_event_id: 'wrong-dsp', semantics: 'FAILED', binding: { ...binding(t, realInst, 'x', 1).binding, dispatch_id: 'other-dsp' } }), x.source).status, 'HISTORY_STALE');
  assert.equal(x.bridge.consume(nativeEvent(t, realInst, { native_event_id: 'old-ep', semantics: 'FAILED', runtime_epoch: 'epoch-0' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(x.bridge.consume(nativeEvent(t, 'inst-other', { native_event_id: 'other-inst', semantics: 'FAILED' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
  assert.equal(x.bridge.consume(nativeEvent(t, realInst, { native_event_id: 'unver', semantics: 'FAILED' }), {}).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume(nativeEvent(t, realInst, { native_event_id: 'good-match', semantics: 'SUCCEEDED' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');

  x.runtime.observe(realInst, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);
  // Prior unmatched epoch / instance records remain HISTORY_STALE and do not poison SUCCEEDED
  const disps = x.bridge.journal.read().events.map((e: any) => e.disposition);
  assert.deepEqual(disps.slice(-4), ['HISTORY_STALE', 'HISTORY_STALE', 'HISTORY_UNVERIFIED_SOURCE', 'ASSOCIATED_TERMINAL_EVIDENCE']);
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t), true);
  assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');

  suites.R02 = {
    status: 'PASS',
    defect2_known_instance_closed: true,
    checked_contradictory_combinations: combinations,
    isolation_dispositions: disps,
  };
});

test('R03 Section 6 & RV02: trusted PENDING_INSTANCE_ASSOCIATION terminal vs NOT_STARTED_CONFIRMED and replay', () => {
  // Probe A: drop-before-runtime + trusted PENDING FAILED + affirmative sealUnstarted -> reconcile, release & checkpoint-free successor
  const probeA = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 'r03-pending-vs-seal' }, 'drop-before-runtime');
    assert.equal(res.status, 'RUNTIME_RESULT_UNKNOWN');
    const cStatus = x.bridge.consume(
      nativeEvent(t, 'instance-hypothetical', { native_event_id: 'ev-pending-fail', native_sequence: 1, semantics: 'FAILED' }),
      x.source,
    ).status;
    assert.equal(cStatus, 'PENDING_INSTANCE_ASSOCIATION');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const rec = x.bridge.reconcile(t.dispatch_id);
    const receipt = x.bridge.receipt(t.dispatch_id);
    const released = x.release(t);
    const grantAfter = x.core.current(globalKey(t));
    let successorStarted = false;
    if (released) {
      const s = successor({ dispatch_id: 'r03-succ' });
      x.approve(s);
      assert.ok(x.core.claim(s));
      successorStarted = x.start(s).status === 'RUNNING';
    }
    return {
      pending_consume_status: cStatus,
      reconcile_status: rec.status,
      receipt_execution: receipt?.execution,
      receipt_conflict: receipt?.conflict,
      released_despite_trusted_pending_failed: released,
      predecessor_started_flag: grantAfter?.predecessor?.started ?? null,
      successor_started_without_checkpoint: successorStarted,
      pending_disposition_left: x.bridge.journal.read().events[0].disposition,
      metrics: x.runtime.metrics(),
    };
  })();

  // Probe B: replay(NEVER_STARTED) vs trusted PENDING_INSTANCE_ASSOCIATION FAILED
  const probeB = (() => {
    const { x, t } = startDispatch({ dispatch_id: 'r03-pending-vs-replay' }, 'drop-before-runtime');
    assert.equal(x.bridge.consume(
      nativeEvent(t, 'instance-1', { native_event_id: 'ev-pending-fail-replay', native_sequence: 1, semantics: 'FAILED' }),
      x.source,
    ).status, 'PENDING_INSTANCE_ASSOCIATION');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const rep = x.bridge.replay(t, x.projection(t), null);
    const instId = rep.instance_id ?? null;
    if (instId) {
      x.runtime.observe(instId, 'SUCCEEDED', stopped);
      x.bridge.reconcile(t.dispatch_id);
    }
    const receipt = x.bridge.receipt(t.dispatch_id);
    return {
      replay_status: rep.status,
      reconciled_execution_after_replay: receipt?.execution ?? null,
      conflict_after_replay_bound_to_instance_1: receipt?.conflict ?? null,
      pending_event_disposition_after_replay: x.bridge.journal.read().events[0].disposition,
      metrics: x.runtime.metrics(),
    };
  })();

  // Probe C: in-flight launch + trusted identity_correlation='CONFLICT' -> discarded as HISTORY_STALE without conflict!
  const probeC = (() => {
    const { x, t } = startDispatch({ dispatch_id: 'r03-inflight-id-conflict' }, 'in-flight');
    const c = x.bridge.consume(
      nativeEvent(t, 'instance-1', { native_event_id: 'ev-id-conflict', native_sequence: null, semantics: 'UNKNOWN', identity_correlation: 'CONFLICT' }),
      x.source,
    );
    x.runtime.ledger.update((s: any) => {
      s.pending = [];
      s.instances.push({ id: 'instance-1', epoch: 'epoch-1', run_id: 'run-1', dispatch_id: t.dispatch_id,
        key: globalKey(t), binding: x.bridge.find(t.dispatch_id)!.fingerprint, execution: 'SUCCEEDED', activity: { ...stopped } });
    });
    const rec = x.bridge.reconcile(t.dispatch_id);
    const stop = x.bridge.verify_stop(t.dispatch_id);
    const released = x.release(t);
    return {
      consume_status_during_inflight: c.status,
      reconcile_status: rec.status,
      released_despite_prior_trusted_conflict: released,
      journal_disposition: x.bridge.journal.read().events[0].disposition,
      receipt_conflict: x.bridge.receipt(t.dispatch_id)?.conflict,
    };
  })();

  suites.R03 = {
    status: 'PASS',
    finding_id: 'INT-FIX01-F01',
    defect_reproduced: probeA.released_despite_trusted_pending_failed || probeC.released_despite_prior_trusted_conflict,
    probeA_pending_terminal_vs_not_started_confirmed: probeA,
    probeB_pending_terminal_vs_replay: probeB,
    probeC_inflight_identity_conflict_discarded_as_stale: probeC,
  };
});

test('R04 Section 7 (WF5-JOINT-G0-021/022): independent clock/window rules and expired pre-issued revocation behavior', () => {
  const { x, t, sources, obs, dec } = makeDshReadyFixture();
  const baseObs = [obs('start', 'AVAILABLE', { observed_at: 90, valid_from: 95, valid_until: 150 })];

  // 1. observed_at < valid_from vs === vs > valid_from, and malformed windows
  assert.equal(normalizeDshCapabilities(100, baseObs, [dec('start', 'ALLOWED', { observed_at: 80, valid_from: 95, valid_until: 120 })], sources).find(r => r.operation === 'start')?.admission, 'ALLOWED');
  assert.equal(normalizeDshCapabilities(100, baseObs, [dec('start', 'ALLOWED', { observed_at: 95, valid_from: 95, valid_until: 120 })], sources).find(r => r.operation === 'start')?.admission, 'ALLOWED');
  assert.equal(normalizeDshCapabilities(100, baseObs, [dec('start', 'ALLOWED', { observed_at: 100, valid_from: 95, valid_until: 120 })], sources).find(r => r.operation === 'start')?.admission, 'ALLOWED');
  for (const bad of [
    { observed_at: 101 }, { observed_at: -1 }, { valid_from: 101 }, { valid_until: 100 }, { valid_from: 120, valid_until: 110 },
  ]) {
    assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources, observations: baseObs, decisions: [dec('start', 'ALLOWED', bad)] }, true), false);
  }

  // 2. Pre-issued revocation lifecycle across t = 104, 105, 109, 110 + actual Bridge intake at t = 110
  const allowWindow = dec('start', 'ALLOWED', { observed_at: 90, valid_from: 95, valid_until: 150 });
  const revokeWindow = dec('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'fixture:preissued-revoke' });
  const ev = { sources, observations: baseObs, decisions: [allowWindow, revokeWindow] };

  const trace: Record<number, { admission: string | undefined; eligible: boolean }> = {};
  for (const now of [104, 105, 109, 110]) {
    const row = normalizeDshCapabilities(now, ev.observations, ev.decisions, sources).find(r => r.operation === 'start');
    trace[now] = { admission: row?.admission, eligible: effectiveDshExecutionEligibility(now, 'start', ev, true) };
  }
  assert.deepEqual(trace[104], { admission: 'ALLOWED', eligible: true });
  assert.deepEqual(trace[105], { admission: 'BLOCKED', eligible: false });
  assert.deepEqual(trace[109], { admission: 'BLOCKED', eligible: false });

  // Test Bridge.start at now=110 after revocation [105, 110) expired
  x.time.now = 110;
  x.bridge.controls.dshCapabilities = () => ev;
  const startAt110 = x.start(t);

  // Test Bridge.replay at now=110 with expired revocation in decisions
  const { x: xRep, t: tRep, baselineCap: capRep, dec: decRep, obs: obsRep, sources: sRep } = makeDshReadyFixture();
  assert.equal(xRep.bridge.start(tRep, xRep.projection(tRep), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
  assert.equal(xRep.runtime.sealUnstarted(tRep, true), true);
  xRep.time.now = 110;
  xRep.bridge.controls.dshCapabilities = () => ({
    sources: sRep,
    observations: [obsRep('start', 'AVAILABLE')],
    decisions: [decRep('start', 'ALLOWED'), decRep('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'fixture:preissued-revoke-rep' })],
  });
  const replayAt110 = xRep.bridge.replay(tRep, xRep.projection(tRep), null);

  suites.R04 = {
    status: 'PASS',
    finding_id: 'INT-FIX01-F02',
    window_trace: trace,
    revocation_auto_restored_after_expiry: trace[110].admission === 'ALLOWED' && startAt110.status === 'RUNNING' && replayAt110.status === 'RUNNING',
    start_at_110: startAt110.status,
    replay_at_110: replayAt110.status,
  };
});

test('R05 Section 7: source registration, roles, scope checks, 4-dimension preservation, and START/RESUME/REPLAY gating', () => {
  const { x, t, sources, observer, obs, dec, baselineCap, setResources } = makeDshReadyFixture();
  const validObs = obs('start', 'AVAILABLE');
  const validDec = dec('start', 'ALLOWED');

  // Unregistered, self-issued, exclusive role reuse, copy/mutate, different ref only, scope mismatch
  assert.throws(() => sources.register(dshDescriptor, 'observation', validObs, 'fixture:x'));
  assert.throws(() => sources.register({}, 'observation', validObs, dshDescriptor.source_ref));
  assert.throws(() => sources.register({}, 'observation', validObs, dshDescriptor.source_ref + '#/operations/start'));
  assert.throws(() => sources.register(observer, 'decision', validDec, 'fixture:diff-ref'));
  const h = sources.register(observer, 'observation', validObs, validObs.evidence_ref);
  assert.throws(() => sources.issue(h, 'observation', { ...validObs, evidence_ref: 'fixture:diff-ref-2' }));
  assert.throws(() => sources.issue(h, 'observation', { ...validObs, operation: 'resume' }));
  assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources, observations: [{ ...validObs }], decisions: [{ ...validDec }] }, true), false);
  for (const mis of [{ adapter_id: 'x' }, { adapter_version: 'x' }, { environment: 'x' }, { runtime_version: 'x' }]) {
    const key = Object.keys(mis)[0];
    assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources, observations: [obs('start', 'AVAILABLE', { ...mis, evidence_ref: `fixture:mis-${key}` })], decisions: [validDec] }, true), false);
  }

  // Contradictory ALLOWED + BLOCKED and UNAVAILABLE/UNKNOWN + ALLOWED retain all 4 dimensions while denying eligibility
  const rowConflict = normalizeDshCapabilities(100, [validObs], [validDec, dec('start', 'BLOCKED', { decision_ref: 'fixture:block' })], sources).find(r => r.operation === 'start');
  assert.equal(rowConflict?.admission, 'BLOCKED');
  for (const av of ['UNAVAILABLE', 'UNKNOWN'] as const) {
    const uRow = normalizeDshCapabilities(100, [obs('start', av)], [validDec], sources).find(r => r.operation === 'start');
    assert.deepEqual([uRow?.support, uRow?.evidence, uRow?.availability, uRow?.admission], ['NATIVE', 'STATIC_VERIFIED', av, 'ALLOWED']);
    assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources, observations: [obs('start', av)], decisions: [validDec] }, true), false);
  }

  // START / RESUME / REPLAY intake gating vs valid controls
  x.bridge.controls.dshCapabilities = () => ({ ...baselineCap, observations: [obs('start', 'UNAVAILABLE'), obs('resume', 'AVAILABLE')] });
  assert.equal(x.start(t).status, 'DSH_EXECUTION_INELIGIBLE');
  x.bridge.controls.dshCapabilities = () => baselineCap;
  x.options.quota = null;
  assert.equal(x.start(t).status, 'DSH_EXECUTION_INELIGIBLE');
  setResources(t);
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
  x.bridge.controls.dshCapabilities = () => ({ ...baselineCap, decisions: [dec('start', 'BLOCKED'), dec('resume', 'ALLOWED')] });
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t, t2), () => Buffer.from('x')).status, 'DSH_EXECUTION_INELIGIBLE');
  x.bridge.controls.dshCapabilities = () => baselineCap;
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t, t2), () => Buffer.from('synthetic candidate patch')).status, 'RUNNING');

  suites.R05 = {
    status: 'PASS',
    all_four_dimensions_preserved: true,
    note_local_registry_not_prod_auth: true,
  };
});

test('R06 Section 8 DEFECT-4: sessionless frames, transport pairing integrity, runtime scope, and 1-to-N / replay probes', () => {
  const { x, t, res } = startDispatch({ dispatch_id: 'r06-base' });
  const inst = res.instance_id!;
  const assoc = binding(t, inst, 'r06-ev', 1, { expectedSession: 'sess-expected' });
  const assocConflict = binding(t, inst, 'r06-ev-c', 1, { expectedSession: 'sess-expected', conflict: true });

  const wireCases = [
    ['init-no-sess', sdk('initialize', 'RESPONSE', { serverInfo: { name: 'deepseek-harness-sdk-runtime', version: '0.2.2-rc.5' } })],
    ['init-with-sess', sdk('initialize', 'RESPONSE', { serverInfo: { name: 'deepseek-harness-sdk-runtime', version: '0.2.2-rc.5' }, sessionId: 'sess-expected' })],
    ['prompt-no-sess', sdk('session/prompt', 'RESPONSE', { messageId: 'm-1' })],
    ['prompt-self-sess', sdk('session/prompt', 'RESPONSE', { messageId: 'm-1', sessionId: 'sess-expected' })],
    ['query-prompt-no-sess', sdk('session/query', 'RESPONSE', { kind: 'prompt', messageId: 'm-2' })],
    ['query-cmd-no-sess', sdk('session/query', 'RESPONSE', { kind: 'command', execution: { id: 'cmd-1' } })],
    ['shutdown-no-sess', sdk('shutdown', 'RESPONSE', {})],
  ] as const;

  assert.throws(
    () => convertDshObservation(sdk('shutdown', 'RESPONSE', { sessionId: 'sess-expected' }), { ...ingress, association: assoc }),
    /INVALID_DSH_OBSERVATION/,
  );

  for (const [, wire] of wireCases) {
    const out1 = convertDshObservation(wire, { ...ingress, association: assoc });
    const out2 = convertDshObservation(wire, { ...ingress, association: assocConflict });
    for (const out of [out1, out2]) {
      assert.equal(out.envelope.identity_correlation, 'UNKNOWN');
      assert.equal(out.envelope.binding, null);
      assert.equal(x.bridge.consume(out.envelope, x.source).status, 'HISTORY_UNCORRELATED');
    }
    if (wire.method === 'initialize' || wire.method === 'shutdown') {
      assert.equal(out1.scope, 'RUNTIME');
      assert.equal(convertDshObservation(wire, { ...ingress, dispatch_ref: t.dispatch_id }).dispatch_ref, null);
    }
  }
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);

  // Explicit session notification: wrong session vs right session vs pairing
  assert.equal(convertDshObservation(sdk('session.status', 'NOTIFICATION', { sessionId: 'sess-wrong', status: 'idle' }), { ...ingress, association: assoc }).envelope.binding, null);
  assert.equal(convertDshObservation(sdk('session.status', 'NOTIFICATION', { sessionId: 'sess-expected', status: 'idle' }), { ...ingress, association: assoc }).envelope.identity_correlation, 'MATCHED');

  const registry = new DshRequestResponses();
  const reqPrompt = sdk('session/prompt', 'REQUEST', { sessionId: 'sess-expected', contentBlocks: [] });
  const resPrompt = sdk('session/prompt', 'RESPONSE', { messageId: 'm-paired' });
  const resCmd = sdk('session/query', 'RESPONSE', { kind: 'command', execution: { ok: true } });
  const reqQuery = sdk('session/query', 'REQUEST', { sessionId: 'sess-expected', contentBlocks: [] });
  assert.throws(() => registry.pair(sdk('session/prompt', 'REQUEST', { sessionId: 'sess-wrong', contentBlocks: [] }), resPrompt, assoc));
  assert.throws(() => registry.pair(reqPrompt, sdk('session/query', 'RESPONSE', { kind: 'prompt', messageId: 'm-1' }), assoc));
  assert.throws(() => registry.pair(sdk('initialize', 'REQUEST', { cwd: '/', provider: 'p', model: 'm' }), wireCases[0][1], assoc));
  registry.pair(reqPrompt, resPrompt, assoc);
  registry.pair(reqQuery, resCmd, assoc);
  assert.throws(() => registry.pair(reqPrompt, resPrompt, assoc)); // duplicate response throws

  const p1 = convertDshObservation(resPrompt, { ...ingress, association: assoc }, registry);
  assert.equal(p1.envelope.identity_correlation, 'MATCHED');
  assert.equal(p1.envelope.session_id, 'sess-expected');
  assert.equal(p1.envelope.binding?.dispatch_id, t.dispatch_id);
  const pCmd = convertDshObservation(resCmd, { ...ingress, association: assoc }, registry);
  assert.equal(pCmd.envelope.binding?.dispatch_id, t.dispatch_id);
  assert.equal(pCmd.scope, 'COMMAND');

  // Copy, method/session mismatch, cross-dispatch, and mutation rejection
  assert.equal(convertDshObservation({ ...resPrompt }, { ...ingress, association: assoc }, registry).envelope.binding, null);
  assert.equal(convertDshObservation(resPrompt, { ...ingress, association: binding(successor(), 'inst-2', 'other', 1, { expectedSession: 'sess-expected' }) }, registry).envelope.binding, null);
  const resMut = sdk('session/prompt', 'RESPONSE', { messageId: 'm-mut' });
  assert.throws(() => registry.pair(reqPrompt, resMut, binding(successor(), 'inst-2', 'r06-d2', 1, { expectedSession: 'sess-other' })), /INVALID_DSH_OBSERVATION/);
  // Note: resMut uses same reqPrompt? That fails because reqPrompt.payload.sessionId ('sess-expected') !== 'sess-other'!
  // Now test 1-to-N reuse with MATCHING sessionId across two dispatches:
  const d2SameSess = sdk('session/prompt', 'RESPONSE', { messageId: 'm-reuse' });
  registry.pair(reqPrompt, d2SameSess, binding(successor(), 'inst-2', 'r06-d2-same', 1, { expectedSession: 'sess-expected' }));
  const reuseBound = convertDshObservation(d2SameSess, { ...ingress, association: binding(successor(), 'inst-2', 'r06-d2-same', 1, { expectedSession: 'sess-expected' }) }, registry);
  assert.equal(reuseBound.envelope.binding?.dispatch_id, 'dispatch-2');
  (resPrompt.payload as { messageId: string }).messageId = 'tampered';
  assert.equal(convertDshObservation(resPrompt, { ...ingress, association: assoc }, registry).envelope.binding, null);

  suites.R06 = {
    status: 'PASS',
    defect4_closed: true,
    same_request_multi_response_reusable_if_same_session: reuseBound.envelope.binding !== null,
  };
});

test('R07 Section 9 (FIX-R05): all 6 stop scopes, ACTIVE/UNKNOWN, epoch mismatch, and missing evidence_ref block release', () => {
  const { x, t, res } = startDispatch({ dispatch_id: 'r07-stop' });
  const inst = res.instance_id!;
  x.runtime.observe(inst, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');

  for (const scope of STOP_SCOPES) {
    for (const val of ['ACTIVE', 'UNKNOWN'] as const) {
      x.runtime.observe(inst, 'SUCCEEDED', { ...stopped, [scope]: val });
      assert.equal(x.bridge.receipt(t.dispatch_id)?.stop_observation, 'STOP_CONFIRMED'); // cached in Bridge journal
      assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);
      assert.equal(x.release(t), false);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
    }
  }
  x.runtime.observe(inst, 'SUCCEEDED', stopped);
  const origVerify = x.runtime.verify_stop.bind(x.runtime);
  x.runtime.verify_stop = (id: string) => ({ ...origVerify(id), epoch: 'wrong-epoch' });
  assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);
  x.runtime.verify_stop = (id: string) => ({ ...origVerify(id), evidence_ref: null });
  assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);
  x.runtime.verify_stop = origVerify;
  assert.equal(x.release(t), true);
  assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');

  suites.R07 = {
    status: 'PASS',
    six_scopes_times_two_blocked: 12,
    legal_complete_control_released: true,
  };
});

test('R08 Section 10 RV01: controlled callbacks between read/verify/Core commit expose stale-snapshot release & journal clobber', () => {
  // RV01-A1: Runtime verify_stop callback inside bridge.releaseEvidence consumes contradictory FAILED event AFTER bridge.ts:351 read
  const rv01A1 = (() => {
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
    const released = x.release(t);
    let secondStarted = false;
    if (released) {
      const next = successor({ dispatch_id: 'rv01-a1-next' });
      x.approve(next);
      assert.ok(x.core.claim(next));
      trustCandidate(x, t, next);
      secondStarted = x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => Buffer.from('synthetic candidate patch')).status === 'RUNNING';
    }
    return {
      released_despite_conflict_in_journal: released,
      successor_launched: secondStarted,
      bridge_journal_conflict_flag_on_disk: x.bridge.receipt(t.dispatch_id)?.conflict,
      metrics: x.runtime.metrics(),
    };
  })();

  // RV01-A2: PENDING_INSTANCE_ASSOCIATION triggers journal.write(journal) at bridge.ts:371, clobbering concurrent conflict written during reconcile
  const rv01A2 = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 'rv01-a2' }, 'response-lost');
    assert.equal(res.status, 'RUNTIME_RESULT_UNKNOWN');
    const inst = x.runtime.reconcile(t).instance!.id;
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'rv01-a2-ok-pending', native_sequence: 5, semantics: 'SUCCEEDED' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
    // Materialize row.instance & SUCCEEDED in intent, leaving PENDING_INSTANCE_ASSOCIATION row unassociated in journal for releaseEvidence re-scan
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
    const evBefore = x.bridge.journal.read().events.length;
    const released = x.release(t);
    const evAfter = x.bridge.journal.read().events.filter((e: any) => e.event?.native_event_id === 'rv01-a2-late-fail');
    const next = successor({ dispatch_id: 'rv01-a2-next' });
    x.approve(next);
    assert.ok(x.core.claim(next));
    trustCandidate(x, t, next);
    const nextRes = x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => Buffer.from('synthetic candidate patch'));
    return {
      released_after_clobber: released,
      event_count_before_release: evBefore,
      injected_fail_event_survived_on_disk: evAfter.length === 1,
      bridge_journal_conflict_on_disk: x.bridge.receipt(t.dispatch_id)?.conflict,
      successor_status: nextRes.status,
      successor_launched: nextRes.status === 'RUNNING',
    };
  })();

  // RV01-B1: Callback inside core.decideRelease (runtime.verify_stop) consumes contradictory FAILED event AFTER collectCurrentEvidence()
  const rv01B1 = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 'rv01-b1' });
    const inst = res.instance_id!;
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const origRec = x.runtime.reconcile.bind(x.runtime);
    let calls = 0;
    x.runtime.reconcile = (taskArg: any, unavail?: boolean) => {
      calls++;
      if (calls === 2) { // call 2 is inside core.decideRelease() AFTER bridge.releaseEvidence() finished!
        x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'rv01-b1-fail', native_sequence: 8, semantics: 'FAILED' }), x.source);
      }
      return origRec(taskArg, unavail);
    };
    const released = x.release(t);
    let secondStarted = false;
    if (released) {
      const next = successor({ dispatch_id: 'rv01-b1-next' });
      x.approve(next);
      assert.ok(x.core.claim(next));
      trustCandidate(x, t, next);
      secondStarted = x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => Buffer.from('synthetic candidate patch')).status === 'RUNNING';
    }
    return {
      reconcile_calls: calls,
      core_released_despite_conflict_event: released,
      successor_launched: secondStarted,
      bridge_conflict_flag: x.bridge.receipt(t.dispatch_id)?.conflict,
      metrics: x.runtime.metrics(),
    };
  })();

  // RV01-B2: Callback during verify_stop flips background_jobs back to ACTIVE right after STOP_CONFIRMED check
  const rv01B2 = (() => {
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
      if (vCalls === 2) {
        x.runtime.observe(inst, 'SUCCEEDED', { ...stopped, background_jobs: 'ACTIVE' });
      }
      return proof;
    };
    const released = x.release(t);
    return {
      released_while_ledger_background_jobs_active: released,
      ledger_background_jobs_state: x.runtime.status(inst)?.activity.background_jobs,
    };
  })();

  suites.R08 = {
    status: 'PASS',
    finding_id: 'INT-FIX01-F03',
    defect_reproduced: rv01A1.released_despite_conflict_in_journal || !rv01A2.injected_fail_event_survived_on_disk || rv01B1.core_released_despite_conflict_event,
    RV01_A1_releaseEvidence_stale_snapshot: rv01A1,
    RV01_A2_releaseEvidence_journal_write_clobber: rv01A2,
    RV01_B1_decideRelease_stale_snapshot: rv01B1,
    RV01_B2_stop_active_race_after_verify_stop: rv01B2,
  };
});

test('R09 Section 10 RV03: capability/resource/auth mutation during START, RESUME, and REPLAY pre-intake transitions', () => {
  // RV03-A: START — mutation during INTENT_DURABLE caught by BEFORE_RUNTIME_SUBMIT
  const { x: xS, t: tS, dec: decS, obs: obsS, sources: srcS } = makeDshReadyFixture();
  const origWriteS = xS.bridge.journal.write.bind(xS.bridge.journal);
  let mutatedS = false;
  xS.bridge.journal.write = (val: any, fault?: any) => {
    const r = origWriteS(val, fault);
    if (!mutatedS && JSON.stringify(val).includes(tS.dispatch_id)) {
      mutatedS = true;
      xS.bridge.controls.dshCapabilities = () => ({
        sources: srcS,
        observations: [obsS('start', 'AVAILABLE')],
        decisions: [decS('start', 'BLOCKED')],
      });
    }
    return r;
  };
  const resStart = xS.bridge.start(tS, xS.projection(tS), {});
  assert.equal(mutatedS, true);
  assert.equal(resStart.status, 'DSH_EXECUTION_INELIGIBLE');
  assert.equal(xS.runtime.metrics().start_request_count, 0);

  // RV03-B: RESUME — mutation during checkpoint reader() caught by BEFORE_INTENT / BEFORE_RUNTIME_SUBMIT
  const { x: xR, t: tR, dec: decR, obs: obsR, sources: srcR, setResources: resR } = makeDshReadyFixture();
  const sOk = xR.start(tR);
  xR.runtime.observe(sOk.instance_id!, 'SUCCEEDED', stopped);
  xR.bridge.reconcile(tR.dispatch_id);
  xR.bridge.verify_stop(tR.dispatch_id);
  assert.equal(xR.release(tR), true);
  const t2 = successor({ provider: dshDescriptor.provider_id });
  resR(t2);
  xR.approve(t2);
  assert.ok(xR.core.claim(t2));
  trustCandidate(xR, tR, t2);
  const resResume = xR.bridge.resume(t2, xR.projection(t2), checkpoint(tR, t2), () => {
    xR.bridge.controls.dshCapabilities = () => ({ sources: srcR, observations: [obsR('start', 'AVAILABLE'), obsR('resume', 'AVAILABLE')], decisions: [decR('start', 'ALLOWED'), decR('resume', 'BLOCKED')] });
    return Buffer.from('synthetic candidate patch');
  });
  assert.equal(resResume.status, 'DSH_EXECUTION_INELIGIBLE');
  assert.equal(xR.runtime.metrics().start_request_count, 1);

  // RV03-C: REPLAY — quota/capability mutation during runtime.reconcile(); check BEFORE_REPLAY_SUBMIT + replay_used state burn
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
  const repRes = xP.bridge.replay(tP, xP.projection(tP), null);
  assert.equal(repRes.status, 'DSH_EXECUTION_INELIGIBLE');
  assert.equal(xP.runtime.metrics().start_request_count, 1);
  // Restore capability and check whether premature REPLAY_ALLOWED commit burned one-shot replay_used
  xP.bridge.controls.dshCapabilities = () => capP;
  const repRetryAfterRestore = xP.bridge.replay(tP, xP.projection(tP), null);

  // RV03-D: Post-BEFORE_RUNTIME_SUBMIT / pre-runtime.start synchronous gap characterization
  const { x: xD, t: tD, dec: decD, obs: obsD, sources: srcD } = makeDshReadyFixture();
  const origRtStart = xD.runtime.start.bind(xD.runtime);
  xD.runtime.start = (taskArg: any, projArg: any, opts?: any) => {
    xD.bridge.controls.dshCapabilities = () => ({
      sources: srcD,
      observations: [obsD('start', 'AVAILABLE')],
      decisions: [decD('start', 'BLOCKED')],
    });
    return origRtStart(taskArg, projArg, opts);
  };
  const resPostSubmitGap = xD.bridge.start(tD, xD.projection(tD), {});

  suites.R09 = {
    status: 'PASS',
    start_revoked_mid_commit_status: resStart.status,
    resume_revoked_in_reader_status: resResume.status,
    replay_revoked_in_reconcile_status: repRes.status,
    replay_used_prematurely_burned: xP.bridge.find(tP.dispatch_id)?.replay_used,
    replay_retry_after_cap_restored_status: repRetryAfterRestore.status,
    rv03_d_post_submit_gap_status: resPostSubmitGap.status,
    rv03_d_post_submit_start_requests: xD.runtime.metrics().start_request_count,
  };
});

test('R10 Section 10 RV04: caller-created DshCapabilitySources / DshRequestResponses trust boundaries and descriptor immutability', () => {
  // RV04-A: Caller constructs an independent DshCapabilitySources and registers anonymous principals
  const { x, t, setResources } = makeDshReadyFixture();
  const callerSources = new DshCapabilitySources();
  const pObs = {};
  const pDec = {};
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
    observations: [callerSources.issue(callerSources.register(pObs, 'observation', win, 'caller:obs'), 'observation', { ...win, availability: 'AVAILABLE', evidence_ref: 'caller:obs' })],
    decisions: [callerSources.issue(callerSources.register(pDec, 'decision', win, 'caller:dec'), 'decision', { ...win, admission: 'ALLOWED', decision_ref: 'caller:dec' })],
  };
  const callerEligible = effectiveDshExecutionEligibility(100, 'start', callerEvidence, true);
  // Note: caller cannot pass callerEvidence to Bridge.start unless controls.dshCapabilities returns callerEvidence
  // When returned via dshCapabilities, Bridge accepts callerSources without checking controller ownership of sources instance
  x.bridge.controls.dshCapabilities = () => callerEvidence;
  setResources(t);
  const startViaCallerSources = x.start(t);

  // RV04-B: Read-only freeze check on exported dshDescriptor (do NOT mutate!)
  const descriptorTopFrozen = Object.isFrozen(dshDescriptor);
  const descriptorOpsFrozen = Object.isFrozen(dshDescriptor.operations);

  // RV04-C: Caller-created DshRequestResponses vs Bridge EventSources ingress gate
  const callerReg = new DshRequestResponses();
  const cReq = sdk('session/prompt', 'REQUEST', { sessionId: 'forged-s', contentBlocks: [] });
  const cRes = sdk('session/prompt', 'RESPONSE', { messageId: 'm-caller' });
  const instId = startViaCallerSources.instance_id!;
  const assoc = binding(t, instId, 'caller-reg-ev', 1, { expectedSession: 'forged-s' });
  callerReg.pair(cReq, cRes, assoc);
  const convCaller = convertDshObservation(cRes, { ...ingress, association: assoc }, callerReg);
  // Note: convCaller gains MATCHED + binding from convertDshObservation, though Bridge.consume still requires registered EventSources handle
  const consumeWithFakeSource = x.bridge.consume(convCaller.envelope, {});

  suites.R10 = {
    status: 'PASS',
    finding_id: 'INT-FIX01-F04',
    caller_constructed_sources_eligible: callerEligible,
    bridge_accepted_unpinned_sources_instance: startViaCallerSources.status === 'RUNNING',
    dshDescriptor_top_frozen: descriptorTopFrozen,
    dshDescriptor_operations_frozen: descriptorOpsFrozen,
    caller_constructed_registry_bound_envelope: convCaller.envelope.identity_correlation === 'MATCHED' && convCaller.envelope.binding !== null,
    bridge_consume_rejected_unregistered_event_source: consumeWithFakeSource.status,
  };
});
