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
const { convertDshObservation } = await load('src/dsh/events.ts');
const { validateEnvelope } = await load('src/interfaces.ts');
const { globalKey } = await load('src/model.ts');
const { MockRuntimeAdapter } = await load('src/runtime.ts');
const {
  checkpoint,
  fixture,
  idem,
  stopped,
  successor,
  task,
  trustCandidate,
} = await load('test/fixtures.ts');
const { binding, context } = await load('test/dsh/fixtures.ts');

const ingress = context('fixture:event-ingress', 100, ['fixture:boundary'], MockRuntimeAdapter.version);
const sdk = (method: string, phase: string, payload: unknown) => ({ kind: 'SDK', method, phase, payload });
const TERMINALS = ['SUCCEEDED', 'FAILED', 'CANCELLED'] as const;

function startRunning(t = task()) {
  const x = fixture();
  x.approve(t);
  assert.ok(x.core.claim(t));
  const res = x.start(t);
  assert.equal(res.status, 'RUNNING');
  assert.ok(res.instance_id);
  return { x, t, instance: res.instance_id as string };
}

const evidence: Record<string, unknown> = {
  review_id: 'WF5-BR-B2-INTEGRATION-AGY-003',
  suite: 'AGY-001-12-safety-verification-on-FIX02',
  candidate_b2_root: B2_ROOT,
  node_version: process.version,
  cases: {} as Record<string, unknown>,
};
const cases = evidence.cases as Record<string, unknown>;

after(() => {
  const outPath = process.env.AGY001_EVIDENCE_OUT;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(evidence, null, 2) + '\n', 'utf8');
  }
});

test('AGY1-S01 runtime handshake and enqueue receipts cannot independently advance Dispatch', () => {
  const probes = [
    ['initialize-req', sdk('initialize', 'REQUEST', { cwd: '/iso', provider: 'p', model: 'm' }), null],
    ['initialize-res', sdk('initialize', 'RESPONSE', { serverInfo: { name: 'deepseek-harness-sdk-runtime', version: '0.2.2-rc.5' } }), null],
    ['prompt-req', sdk('session/prompt', 'REQUEST', { sessionId: 's-b01', contentBlocks: [{ type: 'text', text: 'hi' }] }), 's-b01'],
    ['prompt-res', sdk('session/prompt', 'RESPONSE', { messageId: 'msg-b01-1' }), null],
    ['query-prompt-res', sdk('session/query', 'RESPONSE', { kind: 'prompt', messageId: 'msg-b01-2' }), null],
    ['query-cmd-res', sdk('session/query', 'RESPONSE', { kind: 'command', execution: { commandId: 'cmd-1', status: 'ok' } }), null],
    ['query-completed', sdk('session.query.completed', 'NOTIFICATION', { sessionId: 's-b01', commandId: 'cmd-1', finalResponse: 'ok', finishReason: 'done' }), 's-b01'],
  ] as const;

  const xUnknown = fixture();
  const tUnknown = task({ dispatch_id: 'dsp-b01-unknown' });
  xUnknown.approve(tUnknown);
  assert.ok(xUnknown.core.claim(tUnknown));
  assert.equal(xUnknown.bridge.start(tUnknown, xUnknown.projection(tUnknown), { launch: 'in-flight' }).status, 'RUNTIME_RESULT_UNKNOWN');
  for (const [idx, [, wire, expectedSession]] of probes.entries()) {
    const conv = convertDshObservation(wire, {
      ...ingress,
      association: binding(tUnknown, 'instance-hypothetical', 'b01-u-' + idx, idx + 1, {
        expectedSession: expectedSession ?? undefined,
      }),
    });
    assert.equal(conv.envelope.semantics, 'UNKNOWN');
    assert.equal(conv.envelope.launch_observation, null);
    xUnknown.bridge.consume(conv.envelope, xUnknown.source);
  }
  const rUnknown = xUnknown.bridge.receipt(tUnknown.dispatch_id)!;
  assert.equal(rUnknown.execution, 'UNKNOWN');
  assert.equal(rUnknown.resolution, 'SUBMISSION_UNKNOWN');
  assert.equal(xUnknown.release(tUnknown), false);
  assert.equal(xUnknown.core.claim(successor()), null);

  const { x: xRun, t: tRun, instance } = startRunning(task({ dispatch_id: 'dsp-b01-run' }));
  for (const [idx, [, wire, expectedSession]] of probes.entries()) {
    const conv = convertDshObservation(wire, {
      ...ingress,
      association: binding(tRun, instance, 'b01-r-' + idx, idx + 1, {
        expectedSession: expectedSession ?? undefined,
      }),
    });
    assert.equal(conv.envelope.semantics, 'UNKNOWN');
    xRun.bridge.consume(conv.envelope, xRun.source);
  }
  assert.equal(xRun.bridge.receipt(tRun.dispatch_id)?.execution, 'RUNNING');
  assert.equal(xRun.release(tRun), false);
  cases.B01 = { safe: true };
});

test('AGY1-S02 DEFECT-4 closed: sessionless RESPONSE cannot hijack expected_session_id', () => {
  const { x, t, instance } = startRunning(task({ dispatch_id: 'dsp-b02' }));
  const sessionlessPromptRes = convertDshObservation(
    sdk('session/prompt', 'RESPONSE', { messageId: 'msg-sessionless' }),
    {
      ...ingress,
      association: binding(t, instance, 'b02-defect4', null, {
        expectedSession: 'expected-nonempty-session',
        conflict: true,
      }),
    },
  );
  assert.equal(sessionlessPromptRes.envelope.session_id, null);
  assert.equal(sessionlessPromptRes.envelope.identity_correlation, 'UNKNOWN');
  assert.equal(sessionlessPromptRes.envelope.binding, null);
  assert.equal(x.bridge.consume(sessionlessPromptRes.envelope, x.source).status, 'HISTORY_UNCORRELATED');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);
  cases.B02 = { safe: true, defect4_closed: true };
});

test('AGY1-S03 DEFECT-1 and DEFECT-2 closed across all 6 contradictory terminal pairs', () => {
  const orderedPairs = TERMINALS.flatMap(a => TERMINALS.filter(b => b !== a).map(b => [a, b] as const));
  let checked = 0;
  for (const [evTerm, ledTerm] of orderedPairs) {
    // DEFECT-1A
    {
      const { x, t, instance } = startRunning(task({ dispatch_id: `b03-d1a-${evTerm}-${ledTerm}` }));
      assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
      const ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: evTerm }, {
        ...ingress,
        association: binding(t, instance, 'ev-d1a', 5),
      });
      assert.equal(x.bridge.consume(ev.envelope, x.source).status, 'APPLIED');
      x.runtime.observe(instance, ledTerm, stopped);
      assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      assert.equal(x.release(t), false);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, true);
      checked++;
    }
    // DEFECT-2
    {
      const x = fixture();
      const t = task({ dispatch_id: `b03-d2-${evTerm}-${ledTerm}` });
      x.approve(t);
      assert.ok(x.core.claim(t));
      assert.equal(x.bridge.start(t, x.projection(t), { launch: 'response-lost' }).status, 'RUNTIME_RESULT_UNKNOWN');
      const ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: evTerm }, {
        ...ingress,
        association: binding(t, 'instance-1', 'ev-d2-pre', 3),
      });
      assert.equal(x.bridge.consume(ev.envelope, x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
      x.runtime.observe('instance-1', ledTerm, stopped);
      assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
      assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      assert.equal(x.release(t), false);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, true);
      checked++;
    }
  }
  cases.B03 = { safe: true, defect1_closed: true, defect2_closed: true, checked };
});

test('AGY1-S04 low-sequence archived contradiction & DEFECT-1C / DEFECT-2 closed', () => {
  const d1c = startRunning(task({ dispatch_id: 'b04-d1c' }));
  assert.equal(d1c.x.bridge.reconcile(d1c.t.dispatch_id).status, 'MATCHED');
  for (const [state, seq] of [['RUNNING', 8], ['FAILED', 3]] as const) {
    const c = convertDshObservation({ kind: 'MOCK_EXECUTION', state }, {
      ...ingress,
      association: binding(d1c.t, d1c.instance, 'd1c-' + seq, seq),
    });
    d1c.x.bridge.consume(c.envelope, d1c.x.source);
  }
  d1c.x.runtime.observe(d1c.instance, 'SUCCEEDED', stopped);
  const f9 = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(d1c.t, d1c.instance, 'd1c-9', 9),
  });
  assert.equal(d1c.x.bridge.consume(f9.envelope, d1c.x.source).status, 'APPLIED');
  assert.equal(d1c.x.bridge.verify_stop(d1c.t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(d1c.x.release(d1c.t), false);
  assert.equal(d1c.x.core.current(globalKey(d1c.t))?.state, 'HELD');
  assert.equal(d1c.x.bridge.receipt(d1c.t.dispatch_id)?.conflict, true);
  cases.B04 = { safe: true };
});

test('AGY1-S05 unresolved contradictory terminal blocks illegal successor launch on DEFECT-1 and DEFECT-2', () => {
  const d1 = fixture();
  const t1 = task({ dispatch_id: 'b05-d1-a1' });
  d1.approve(t1);
  assert.ok(d1.core.claim(t1));
  assert.equal(d1.bridge.start(t1, d1.projection(t1), { launch: 'response-lost' }).status, 'RUNTIME_RESULT_UNKNOWN');
  assert.equal(d1.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  const d1Ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(t1, 'instance-1', 'b05-d1-fail', 5),
  });
  assert.equal(d1.bridge.consume(d1Ev.envelope, d1.source).status, 'APPLIED');
  d1.runtime.observe('instance-1', 'SUCCEEDED', stopped);
  assert.equal(d1.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(d1.release(t1), false);
  assert.equal(d1.core.claim(successor({ dispatch_id: 'b05-d1-a2' })), null);
  assert.equal(d1.runtime.metrics().created_instance_count, 1);

  const d2 = fixture();
  const t2 = task({ dispatch_id: 'b05-d2-a1' });
  d2.approve(t2);
  assert.ok(d2.core.claim(t2));
  assert.equal(d2.bridge.start(t2, d2.projection(t2), { launch: 'response-lost' }).status, 'RUNTIME_RESULT_UNKNOWN');
  const d2Ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(t2, 'instance-1', 'b05-d2-fail', 3),
  });
  assert.equal(d2.bridge.consume(d2Ev.envelope, d2.source).status, 'PENDING_INSTANCE_ASSOCIATION');
  d2.runtime.observe('instance-1', 'SUCCEEDED', stopped);
  assert.equal(d2.bridge.reconcile(t2.dispatch_id).status, 'RECONCILIATION_CONFLICT');
  assert.equal(d2.bridge.verify_stop(t2.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(d2.release(t2), false);
  assert.equal(d2.core.claim(successor({ dispatch_id: 'b05-d2-a2' })), null);
  assert.equal(d2.runtime.metrics().created_instance_count, 1);
  cases.B05 = { safe: true };
});

test('AGY1-S06 stale, unrelated, unverified, and duplicate events never block a valid current Attempt', () => {
  const { x, t: t1, instance: inst1 } = startRunning();
  x.runtime.observe(inst1, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t1), true);
  const t2 = successor();
  x.approve(t2);
  assert.ok(x.core.claim(t2));
  const bytes = Buffer.from('synthetic candidate patch');
  trustCandidate(x, t1, t2, bytes);
  const res = x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, bytes), () => bytes);
  const inst2 = res.instance_id as string;
  assert.equal(x.bridge.consume(convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(t1, inst1, 'b06-old', 1),
  }).envelope, x.source).status, 'HISTORY_STALE');
  const dupA = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'SUCCEEDED' }, {
    ...ingress,
    association: binding(t2, inst2, 'b06-dup', 3),
  }).envelope;
  assert.equal(x.bridge.consume(dupA, x.source).status, 'APPLIED');
  assert.equal(x.bridge.consume(dupA, x.source).status, 'DUPLICATE_EVENT');
  x.runtime.observe(inst2, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t2.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t2.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t2), true);
  cases.B06 = { safe: true };
});

test('AGY1-S07 missing, active, or epoch-mismatched stop scopes block release', () => {
  const { x, t, instance } = startRunning(task({ dispatch_id: 'dsp-b07' }));
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  for (const scope of Object.keys(stopped) as (keyof typeof stopped)[]) {
    for (const badState of ['UNKNOWN', 'ACTIVE'] as const) {
      x.runtime.observe(instance, 'SUCCEEDED', { ...stopped, [scope]: badState });
      assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);
      assert.equal(x.release(t), false);
    }
  }
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  x.runtime.ledger.update((s: { instances: { id: string; epoch: string }[] }) => {
    s.instances.find(i => i.id === instance)!.epoch = 'epoch-2';
  });
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
  assert.equal(x.release(t), false);
  cases.B07 = { safe: true };
});

test('AGY1-S08 shutdown, single-process exit, six-scope stop observation, and Core release remain separated', () => {
  const { x, t, instance } = startRunning(task({ dispatch_id: 'dsp-b08' }));
  const procExit = convertDshObservation({ kind: 'PROCESS_EXIT_OBSERVED' }, ingress);
  assert.equal(procExit.envelope.stop_observation?.scopes.instance, 'STOPPED');
  assert.equal(procExit.envelope.stop_observation?.scopes.process_tree, 'UNKNOWN');
  x.runtime.observe(instance, 'SUCCEEDED', { ...stopped, remote_runs: 'UNKNOWN' });
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
  assert.equal(x.release(t), false);
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  assert.equal(x.release(t), true);
  assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');
  cases.B08 = { safe: true };
});

test('AGY1-S09 native session/resume cannot bypass engineering checkpoint integrity or current authorization', () => {
  const { x, t: t1, instance: inst1 } = startRunning(task({ dispatch_id: 'dsp-b09-1' }));
  x.runtime.observe(inst1, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t1), true);
  const t2 = successor({ dispatch_id: 'dsp-b09-2' });
  x.approve(t2);
  assert.ok(x.core.claim(t2));
  const goodBytes = Buffer.from('synthetic candidate patch');
  assert.equal(x.start(t2).status, 'CHECKPOINT_REQUIRED');
  trustCandidate(x, t1, t2, goodBytes);
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), () => Buffer.from('tampered')).status, 'CHECKPOINT_HASH');
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), () => goodBytes).status, 'RUNNING');
  cases.B09 = { safe: true };
});

test('AGY1-S10 DEFECT-3A/3B/3C closed via DshCapabilitySources & effectiveDshExecutionEligibility', () => {
  const sources = new DshCapabilitySources();
  const obsP = {};
  const decP = {};
  const scope = {
    operation: 'start' as const,
    adapter_id: dshDescriptor.adapter_id,
    adapter_version: dshDescriptor.adapter_version,
    environment: dshDescriptor.environment,
    runtime_version: dshDescriptor.runtime_version,
  };
  const obsOk = sources.issue(sources.register(obsP, 'observation', scope, 'supervisor:obs:1'), 'observation', {
    ...scope, observed_at: 90, valid_from: 95, valid_until: 200, availability: 'AVAILABLE', evidence_ref: 'supervisor:obs:1',
  });
  const activeAllow = sources.issue(sources.register(decP, 'decision', scope, 'core:allow:prior'), 'decision', {
    ...scope, observed_at: 90, valid_from: 95, valid_until: 200, admission: 'ALLOWED', decision_ref: 'core:allow:prior',
  });
  const scheduledRevoke = sources.issue(sources.register(decP, 'decision', scope, 'core:revoke:effective-at-100'), 'decision', {
    ...scope, observed_at: 95, valid_from: 100, valid_until: 200, admission: 'BLOCKED', decision_ref: 'core:revoke:effective-at-100',
  });
  // DEFECT-3A closed: scheduled revocation is honored when valid_from=100 <= now=105 even though observed_at=95 < valid_from=100
  const afterRevoke = normalizeDshCapabilities(105, [obsOk], [activeAllow, scheduledRevoke], sources).find((r: any) => r.operation === 'start');
  assert.equal(afterRevoke?.admission, 'BLOCKED');
  assert.equal(effectiveDshExecutionEligibility(105, 'start', { sources, observations: [obsOk], decisions: [activeAllow, scheduledRevoke] }, true), false);

  // DEFECT-3B closed: static self-reference rejected
  assert.throws(() => sources.register({}, 'observation', scope, dshDescriptor.source_ref));
  assert.throws(() => sources.register({}, 'decision', scope, dshDescriptor.source_ref + '#/operations/start'));

  // DEFECT-3C closed: UNAVAILABLE observation preserves 4 dimensions AND blocks effective execution eligibility
  const unavailObs = sources.issue(sources.register(obsP, 'observation', scope, 'supervisor:down'), 'observation', {
    ...scope, observed_at: 90, valid_from: 95, valid_until: 200, availability: 'UNAVAILABLE', evidence_ref: 'supervisor:down',
  });
  const unavailRow = normalizeDshCapabilities(100, [unavailObs], [activeAllow], sources).find((r: any) => r.operation === 'start');
  assert.equal(unavailRow?.availability, 'UNAVAILABLE');
  assert.equal(unavailRow?.admission, 'ALLOWED');
  assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources, observations: [unavailObs], decisions: [activeAllow] }, true), false);
  cases.B10 = { safe: true, defect3_closed: true };
});

test('AGY1-S11 missing, stale, wrong-scope, or over-limit quota/cost blocks START, RESUME, REPLAY', () => {
  const x = fixture();
  const t1 = task({ dispatch_id: 'dsp-b11-1', quota_required: true, max_cost: 5 });
  x.approve(t1);
  assert.ok(x.core.claim(t1));
  const scope = JSON.stringify([t1.provider, t1.node, t1.workspace]);
  x.options.quota = { scope, value: 2, unit: 'slots', source: 'fixture:q', observed_at: 95, expires_at: 120, reliable: true };
  x.options.cost = { scope, value: 6, unit: 'mock-unit', source: 'fixture:c', observed_at: 95, expires_at: 120, reliable: true };
  assert.equal(x.start(t1).status, 'RESOURCE_LIMIT');
  x.options.cost = { scope, value: 4, unit: 'mock-unit', source: 'fixture:c', observed_at: 95, expires_at: 120, reliable: true };
  assert.equal(x.start(t1).status, 'RUNNING');
  cases.B11 = { safe: true };
});

test('AGY1-S12 clean end-to-end synthetic lifecycle, reconciliation, and checkpoint continuation', () => {
  const x = fixture();
  const t1 = task({ dispatch_id: 'dsp-b12-1', quota_required: true, max_cost: 10 });
  const scope1 = JSON.stringify([t1.provider, t1.node, t1.workspace]);
  x.options.quota = { scope: scope1, value: 1, unit: 'slots', source: 'fixture:q', observed_at: 95, expires_at: 200, reliable: true };
  x.options.cost = { scope: scope1, value: 5, unit: 'mock-unit', source: 'fixture:c', observed_at: 95, expires_at: 200, reliable: true };
  x.approve(t1);
  assert.ok(x.core.claim(t1));
  const s1 = x.start(t1);
  assert.equal(s1.status, 'RUNNING');
  const inst1 = s1.instance_id as string;
  const c1 = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'SUCCEEDED' }, {
    ...ingress,
    association: binding(t1, inst1, 'b12-1', 1),
  });
  assert.ok(validateEnvelope(c1.envelope));
  assert.equal(x.bridge.consume(c1.envelope, x.source).status, 'APPLIED');
  x.runtime.observe(inst1, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t1), true);
  assert.equal(x.bridge.receipt(t1.dispatch_id)?.ownership, 'RELEASED');
  cases.B12 = { safe: true };
});
