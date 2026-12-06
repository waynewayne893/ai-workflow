import assert from 'node:assert/strict';
import { test } from 'node:test';
import { DshCapabilitySources, dshDescriptor, normalizeDshCapabilities } from '../src/dsh/capabilities.ts';
import { convertDshObservation, HOST_REQUESTS, NOTIFICATIONS, REQUESTS, SHUTDOWN_STEPS, STOP_SCOPES } from '../src/dsh/events.ts';
import { validateDescriptor, validateEnvelope } from '../src/interfaces.ts';
import { globalKey } from '../src/model.ts';
import { MockRuntimeAdapter } from '../src/runtime.ts';
import { checkpoint, fixture, stopped, successor, task, trustCandidate } from './fixtures.ts';
import { binding, context, m02Examples, m03Fixtures } from './dsh/fixtures.ts';

const m02 = m02Examples();
const m03 = m03Fixtures();
function example(id: string) {
  const match = m02.find(row => row.id.startsWith(id + '-'));
  assert.ok(match);
  return match;
}
function research(id: string) {
  const match = m03.find(row => row.fixture_id === id);
  assert.ok(match);
  return match.observations;
}

const ingress = context('fixture:event-ingress', 100, ['fixture:integration'], MockRuntimeAdapter.version);
const sdk = (method: string, phase: string, payload: unknown) => ({ kind: 'SDK', method, phase, payload });
function setupRunning(t = task()) {
  const x = fixture();
  x.approve(t);
  assert.ok(x.core.claim(t));
  const start = x.start(t);
  assert.equal(start.status, 'RUNNING');
  assert.ok(start.instance_id);
  return { x, t, instance: start.instance_id };
}

test('INT-A initialize only establishes runtime readiness', () => {
  const { envelope, lifecycle, scope } = example('01');
  assert.equal(lifecycle, 'RUNTIME_READY');
  assert.equal(scope, 'RUNTIME');
  assert.equal(envelope.semantics, 'UNKNOWN');
  assert.equal(envelope.launch_observation, null);
  assert.equal(envelope.execution_instance_id, null);
  assert.equal(research('fx01-handshake-ready')[0].lifecycle, 'RUNTIME_READY');
});

test('INT-B prompt and query messageId prove enqueue only', () => {
  const prompt = research('fx01-input-enqueued')[0];
  const query = convertDshObservation(sdk('session/query', 'RESPONSE', { kind: 'prompt', messageId: 'queued' }), ingress);
  for (const r of [prompt, query]) {
    assert.equal(r.lifecycle, 'INPUT_ENQUEUED');
    assert.equal(r.scope, 'SESSION');
    assert.equal(r.envelope.semantics, 'UNKNOWN');
    assert.equal(r.envelope.launch_observation, null);
  }
  assert.equal(prompt.envelope.message_id, 'synthetic-message-fx01');
  assert.equal(query.envelope.message_id, 'queued');
});

test('INT-C whole-agent running and idle cannot project a Dispatch terminal', () => {
  assert.equal(example('02').scope, 'SESSION');
  const { x, t, instance } = setupRunning();
  for (const [seq, status] of ['running', 'idle'].entries()) {
    const e = convertDshObservation(sdk('session.status', 'NOTIFICATION', { sessionId: 'session', status }), {
      ...ingress, association: binding(t, instance, 'status-' + seq, seq, { expectedSession: 'session' }),
    });
    assert.equal(e.lifecycle, status === 'running' ? 'EXECUTION_OBSERVED' : null);
    assert.equal(e.envelope.semantics, 'UNKNOWN');
    assert.equal(x.bridge.consume(e.envelope, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
  }
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'RUNNING');
  assert.equal(research('fx01-running-terminal')[0].scope, 'SESSION');
  assert.equal(research('fx01-running-terminal')[1].envelope.semantics, 'UNKNOWN');
});

test('INT-D native command completion is scoped and has no WF5 result', () => {
  const sample = example('03');
  const { x, t, instance } = setupRunning();
  const converted = convertDshObservation(sample.raw, {
    ...ingress, association: binding(t, instance, 'query-completed', 3, { expectedSession: 'sess-example-03' }),
  });
  assert.equal(converted.lifecycle, 'EXECUTION_OUTCOME');
  assert.equal(converted.scope, 'COMMAND');
  assert.equal(converted.envelope.semantics, 'UNKNOWN');
  assert.equal(x.bridge.consume(converted.envelope, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'RUNNING');
});

test('INT-E launch response loss preserves the Dispatch and entails reconciliation', () => {
  assert.equal(example('06').dispatch_ref, 'DSP-EXAMPLE-06');
  const known = research('fx02-ack-lost-known-instance');
  assert.deepEqual(known.map(r => r.category), ['INSTANCE_RECORDED', 'INTENT_PERSISTED']);
  assert.ok(known.every(r => r.dispatch_ref === 'dispatch-fx02-01' && r.envelope.execution_instance_id === null));
  const missing = research('fx02-ack-lost-unknown-execution')[0];
  assert.equal(missing.dispatch_ref, 'dispatch-fx02-02');
  assert.equal(missing.envelope.launch_observation, 'ACK_LOST');
  assert.equal(missing.envelope.semantics, 'UNKNOWN');
  for (const fault of ['response-lost', 'in-flight'] as const) {
    const x = fixture();
    const t = task({ dispatch_id: missing.dispatch_ref! });
    x.approve(t);
    assert.ok(x.core.claim(t));
    assert.equal(x.bridge.start(t, x.projection(t), { launch: fault }).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(x.bridge.consume(missing.envelope, null).status, 'HISTORY_UNCORRELATED');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'UNKNOWN');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.resolution, 'SUBMISSION_UNKNOWN');
    assert.equal(x.bridge.reconcile(t.dispatch_id, true).status, 'UNKNOWN');
    assert.equal(x.bridge.replay(t, x.projection(t), null, true).status, 'REPLAY_EVIDENCE');
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, fault === 'response-lost' ? 'MATCHED' : 'UNKNOWN');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.dispatch_id, missing.dispatch_ref);
    assert.equal(x.runtime.metrics().start_request_count, 1);
  }
});

test('INT-F duplicate and lower sequence observations keep their distinct history classifications', () => {
  assert.equal(example('05').envelope.native_sequence, 41);
  const [archived, journal] = research('fx03-duplicate-late-event');
  const { x, t, instance } = setupRunning();
  const wire = archived.raw as ReturnType<typeof sdk>;
  const timed = (id: string, seq: number) => ({
    ...ingress, association: binding(t, instance, id, seq, { expectedSession: 'synthetic-session-fx03' }),
  });
  const apply = (seq: number, id: string) => convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'RUNNING' }, timed(id, seq)).envelope;
  assert.equal(x.bridge.consume(apply(9, 'newer'), x.source).status, 'APPLIED');
  assert.equal(x.bridge.consume(apply(9, 'newer'), x.source).status, 'DUPLICATE_EVENT');
  const late = convertDshObservation(wire, timed('late-unique', 4));
  assert.equal(x.bridge.consume(late.envelope, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(journal.category, 'HISTORY_RECORDED');
  assert.deepEqual(x.bridge.journal.read().events.map(r => r.disposition), [
    'APPLIED', 'DUPLICATE_EVENT', 'IGNORED_ORDER_OR_REGRESSION',
  ]);
  assert.equal(x.bridge.find(t.dispatch_id)?.sequence, 9);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);

  const a = wire.payload as { sessionId: string; event: unknown };
  const b = { event: a.event, sessionId: a.sessionId };
  assert.deepEqual(convertDshObservation({ ...wire, payload: a }, timed('same', 4)).envelope,
    convertDshObservation({ ...wire, payload: b }, timed('same', 4)).envelope);
});

test('INT-G only an authenticated current binding conflict blocks advancement', () => {
  assert.equal(example('08').envelope.identity_correlation, 'UNKNOWN');
  const [source] = research('fx04-trusted-binding-conflict');
  const { x, t, instance } = setupRunning();
  const e = convertDshObservation(source.raw, {
    ...ingress, association: binding(t, instance, 'verified-conflict', null,
      { expectedSession: 'synthetic-shared-session', conflict: true }),
  }).envelope;
  assert.equal(x.bridge.consume(e, {}).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);
  assert.equal(x.bridge.consume(e, x.source).status, 'TRUSTED_IDENTITY_CONFLICT');
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t), false);
  assert.equal(x.core.claim(successor()), null);
  assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
});

test('INT-H contradictory terminals for the same current instance remain conflict evidence at lower sequence', () => {
  const [first, second] = research('fx03-conflicting-terminal');
  const { x, t, instance } = setupRunning();
  const a = convertDshObservation(first.raw, { ...ingress, association: binding(t, instance, 'terminal-a', 10) }).envelope;
  const b = convertDshObservation(second.raw, { ...ingress, association: binding(t, instance, 'terminal-b', 7) }).envelope;
  assert.equal(x.bridge.consume(a, x.source).status, 'APPLIED');
  assert.equal(x.bridge.consume(b, x.source).status, 'TERMINAL_OR_EVENT_CONFLICT');
  assert.deepEqual(x.bridge.journal.read().events.map(row => row.event?.semantics), ['SUCCEEDED', 'FAILED']);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'SUCCEEDED');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, true);
  assert.equal(x.release(t), false);
});

test('INT-I unbound, unverified, old Attempt, old epoch and unrelated events cannot change current state', () => {
  const { x, t: first, instance: oldInstance } = setupRunning();
  x.runtime.observe(oldInstance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(first.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(first.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(first), true);
  const t = successor();
  x.approve(t);
  assert.ok(x.core.claim(t));
  const bytes = Buffer.from('synthetic candidate patch');
  trustCandidate(x, first, t, bytes);
  const resumed = x.bridge.resume(t, x.projection(t), checkpoint(first, t, bytes), () => bytes);
  assert.ok(resumed.instance_id);
  const active = resumed.instance_id;
  const raw = research('fx04-trusted-binding-conflict')[0].raw;
  const conflict = { conflict: true, expectedSession: 'synthetic-shared-session' };
  const cases = [
    [binding(first, oldInstance, 'old-attempt', null, conflict), x.source, 'HISTORY_STALE'],
    [binding(t, oldInstance, 'old-instance', null, conflict), x.source, 'HISTORY_STALE'],
    [binding(t, active, 'old-epoch', null, { ...conflict, epoch: 'epoch-old' }), x.source, 'HISTORY_STALE'],
    [binding({ ...t, logical_task_id: 'unrelated' }, active, 'unrelated', null, conflict), x.source, 'HISTORY_STALE'],
    [binding(t, active, 'unverified', null, conflict), null, 'HISTORY_UNVERIFIED_SOURCE'],
  ] as const;
  for (const [association, source, expected] of cases) {
    assert.equal(x.bridge.consume(convertDshObservation(raw, { ...ingress, association }).envelope, source).status, expected);
  }
  for (const e of [example('04'), research('fx04-unassociable-instance')[0]]) {
    assert.equal(x.bridge.consume(e.envelope, x.source).status, 'HISTORY_UNCORRELATED');
  }
  const mismatched = convertDshObservation(raw, { ...ingress,
    association: binding(t, active, 'other-session', null, { ...conflict, expectedSession: 'different-session' }) });
  assert.equal(mismatched.envelope.identity_correlation, 'UNKNOWN');
  assert.equal(mismatched.envelope.binding, null);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'RUNNING');
});

test('INT-J unsupported Session cancel yields no success receipt or state change', () => {
  const [cancel] = research('fx05-cancel-no-native-rpc');
  assert.equal(cancel.category, 'CANCEL_UNSUPPORTED');
  assert.equal(cancel.envelope.semantics, 'UNKNOWN');
  assert.equal(cancel.envelope.stop_observation, null);
  assert.equal(cancel.envelope.launch_observation, null);
  assert.throws(() => convertDshObservation(sdk('session/cancel', 'RESPONSE', { accepted: true }), ingress),
    /INVALID_DSH_OBSERVATION/);
  assert.equal(normalizeDshCapabilities(100).find(row => row.operation === 'cancel')?.support, 'UNSUPPORTED');
});

test('INT-K protocol shutdown, EOF, termination request, process exit and downstream proof are distinct', () => {
  const shutdown = example('07');
  const { x, t, instance } = setupRunning();
  assert.deepEqual(SHUTDOWN_STEPS, ['PROTOCOL_SHUTDOWN', 'STDIN_EOF', 'PLATFORM_TERMINATION',
    'PROCESS_EXIT_OBSERVED', 'DOWNSTREAM_STOP_OBSERVATION']);
  assert.equal(shutdown.category, 'PROTOCOL_SHUTDOWN_ACKNOWLEDGED');
  assert.equal(shutdown.envelope.stop_observation, null);
  const signals = [{ kind: 'STDIN_EOF' },
    { kind: 'PLATFORM_TERMINATION', platform: 'POSIX', mechanism: 'SIGTERM' },
    { kind: 'PLATFORM_TERMINATION', platform: 'POSIX', mechanism: 'SIGKILL' },
    { kind: 'PLATFORM_TERMINATION', platform: 'WINDOWS', mechanism: 'TERMINATE_PROCESS' },
  ];
  for (const raw of signals) assert.equal(convertDshObservation(raw, ingress).envelope.stop_observation, null);
  assert.throws(() => convertDshObservation({ kind: 'PLATFORM_TERMINATION', platform: 'WINDOWS', mechanism: 'SIGTERM' },
    ingress), /INVALID_DSH_OBSERVATION/);
  const exit = shutdown.additional[0];
  assert.equal(exit.category, 'PROCESS_EXIT_OBSERVED');
  assert.equal(exit.envelope.stop_observation?.scopes.instance, 'STOPPED');
  assert.ok(STOP_SCOPES.slice(1).every(key => exit.envelope.stop_observation?.scopes[key] === 'UNKNOWN'));
  const all = convertDshObservation({ kind: 'STOP_SCOPE_OBSERVATION', scopes: stopped }, {
    ...ingress, association: binding(t, instance, 'asserted-stop', 2),
  });
  assert.equal(x.bridge.consume(all.envelope, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
  assert.equal(x.release(t), false);
});

test('INT-L every synthetic downstream snapshot has six scopes and unknowns prevent stop proof', () => {
  const [exit, tree] = research('fx05-stop-partial-observation');
  assert.equal(exit.envelope.stop_observation?.scopes.instance, 'STOPPED');
  assert.equal(tree.envelope.stop_observation?.scopes.process_tree, 'ACTIVE');
  const jobs = research('fx06-process-tree-jobs-unknown');
  assert.ok(jobs.every(e => e.envelope.stop_observation?.scopes.background_jobs === 'UNKNOWN'));
  const remote = research('fx06-remote-other-writers');
  assert.equal(jobs[0].envelope.stop_observation?.scopes.process_tree, 'STOPPED');
  assert.equal(jobs[1].envelope.stop_observation?.scopes.process_tree, 'UNKNOWN');
  assert.ok(remote.every(e => e.envelope.stop_observation?.scopes.other_writers === 'UNKNOWN'));
  assert.equal(remote[0].envelope.stop_observation?.scopes.remote_runs, 'ACTIVE');
  assert.equal(remote[1].envelope.stop_observation?.scopes.remote_runs, 'UNKNOWN');
  const { x, t, instance } = setupRunning();
  for (const row of [exit, tree, ...jobs, ...remote]) {
    const scopes = row.envelope.stop_observation!.scopes;
    assert.deepEqual(Object.keys(scopes).sort(), [...STOP_SCOPES].sort());
    assert.ok(Object.values(scopes).some(scope => scope !== 'STOPPED'));
    x.runtime.observe(instance, 'RUNNING', Object.fromEntries(Object.entries(scopes).filter(([, status]) => status !== null)));
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
    assert.equal(x.release(t), false);
  }
  for (const key of STOP_SCOPES) {
    x.runtime.observe(instance, 'RUNNING', { ...stopped, [key]: 'UNKNOWN' });
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
  }
  const [childStarted, childFinished] = research('fx04-subagent-lineage');
  assert.equal(childStarted.category, 'CHILD_SESSION_CREATED');
  assert.equal(childFinished.category, 'LOCAL_CHILD_RUN_FINISHED');
  assert.equal(childFinished.envelope.stop_observation, null);
  assert.deepEqual(childStarted.envelope.lineage, childFinished.envelope.lineage);
});

test('INT-M native Session restoration cannot validate an engineering checkpoint', () => {
  const [resumed] = research('fx07-session-resume-vs-checkpoint');
  assert.equal(resumed.category, 'SESSION_RESTORED');
  assert.equal(resumed.lifecycle, null);
  assert.equal(resumed.envelope.semantics, 'UNKNOWN');
  const { x, t, instance } = setupRunning();
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t), true);
  const next = successor();
  x.approve(next);
  assert.ok(x.core.claim(next));
  assert.equal(x.start(next).status, 'CHECKPOINT_REQUIRED');
  assert.equal(x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => assert.fail('untrusted artifact read')).status,
    'CHECKPOINT_TRUST_MISSING');
  trustCandidate(x, t, next);
  assert.equal(x.bridge.resume(next, x.projection(next), checkpoint(t, next),
    () => Buffer.from('synthetic candidate patch')).status, 'RUNNING');
});

test('INT-N missing quota or cost evidence blocks execution and timeout proves no rollback', () => {
  const [timeout, resource] = research('fx08-error-resource-unknown');
  assert.equal(timeout.category, 'REQUEST_TIMEOUT');
  assert.equal(resource.category, 'RESOURCE_UNKNOWN');
  assert.equal(timeout.envelope.semantics, 'UNKNOWN');
  assert.equal(timeout.envelope.stop_observation, null);
  const base = normalizeDshCapabilities(100);
  assert.ok(validateDescriptor(dshDescriptor));
  assert.equal(base.length, 11);
  for (const normalized of base) {
    assert.equal(normalized.availability, 'UNKNOWN');
    assert.equal(normalized.admission, 'PENDING');
  }
  const x = fixture();
  const t = task({ quota_required: true, max_cost: 10 });
  x.approve(t);
  assert.ok(x.core.claim(t));
  const scope = JSON.stringify([t.provider, t.node, t.workspace]);
  assert.equal(x.start(t).status, 'RESOURCE_UNKNOWN');
  const measurement = { scope, value: 1, observed_at: 99, expires_at: 110, reliable: true };
  x.options.quota = { ...measurement, unit: 'slots', source: 'fixture:quota' };
  assert.equal(x.bridge.quota(t).quota.status, 'KNOWN');
  assert.equal(x.start(t).status, 'RESOURCE_UNKNOWN');
  x.options.cost = { ...measurement, unit: 'mock-unit', source: 'fixture:cost' };
  x.options.quota = null;
  assert.equal(x.bridge.quota(t).cost.status, 'KNOWN');
  assert.equal(x.start(t).status, 'RESOURCE_UNKNOWN');
  assert.equal(x.runtime.metrics().start_request_count, 0);
  x.options.quota = { ...measurement, unit: 'slots', source: 'fixture:quota' };
  assert.equal(x.start(t).status, 'RUNNING');
});

test('INT-O invalid structure, version, identity and enum fail closed', () => {
  const wire = sdk('session.status', 'NOTIFICATION', { sessionId: 's', status: 'running' });
  for (const raw of [null, [], sdk('session.status', 'NOTIFICATION', { status: 'running' }),
    sdk('session.status', 'NOTIFICATION', { sessionId: 's', status: 'SUCCEEDED' }),
    sdk('session.status', 'RESPONSE', { sessionId: 's', status: 'running' }),
    sdk('session.event', 'NOTIFICATION', { sessionId: 's', event: { type: 'turn/end', seq: -1 } }),
    { kind: 'STOP_SCOPE_OBSERVATION', scopes: { instance: 'STOPPED' } },
    { kind: 'STOP_SCOPE_OBSERVATION', scopes: { ...stopped, remote_runs: 'STOP_CONFIRMED' } },
  ]) assert.throws(() => convertDshObservation(raw, ingress), /INVALID_DSH_OBSERVATION/);
  for (const c of [ { ...ingress, interface_version: '0.2.0-experimental.2' }, { ...ingress, input_sha: 'wrong' },
    { ...ingress, evidence_refs: [] }, { ...ingress, observation: { ...ingress.observation, kind: 'CONTROL_DECISION' } },
    { ...ingress, association: { ...binding(task(), 'i', 'e', 1, { expectedSession: 's' }), native_event_id: '' } },
  ]) assert.throws(() => convertDshObservation(wire, c as typeof ingress), /INVALID_DSH_OBSERVATION/);
  const forged = convertDshObservation(sdk('session.status', 'NOTIFICATION', {
    sessionId: 's', status: 'idle', dispatch_id: 'forged', execution_instance_id: 'forged', semantics: 'SUCCEEDED',
  }), ingress);
  assert.equal(forged.envelope.binding, null);
  assert.equal(forged.envelope.execution_instance_id, null);
  assert.equal(forged.envelope.semantics, 'UNKNOWN');
  assert.throws(() => convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'SUCCEEDED' }, {
    ...ingress, observation: { ...ingress.observation, kind: 'NATIVE' }, association: binding(task(), 'i', 'e', 1),
  }), /INVALID_DSH_OBSERVATION/);
});

test('INT-P valid synthetic lifecycle releases only after independent Mock stop evidence and Core decision', () => {
  assert.equal(research('fx01-handshake-ready')[0].lifecycle, 'RUNTIME_READY');
  assert.equal(research('fx01-input-enqueued')[0].lifecycle, 'INPUT_ENQUEUED');
  const { x, t, instance } = setupRunning();
  for (const [i, state] of ['RUNNING', 'SUCCEEDED'].entries()) {
    const r = convertDshObservation({ kind: 'MOCK_EXECUTION', state }, {
      ...ingress, association: binding(t, instance, 'int-p-' + i, i),
    });
    assert.equal(r.scope, 'DISPATCH');
    assert.equal(r.lifecycle, i === 0 ? 'EXECUTION_OBSERVED' : 'EXECUTION_OUTCOME');
    assert.ok(validateEnvelope(r.envelope));
    assert.equal(x.bridge.consume(r.envelope, x.source).status, 'APPLIED');
  }
  assert.equal(x.release(t), false);
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  assert.equal(x.release(t), true);
  assert.equal(x.bridge.receipt(t.dispatch_id)?.ownership, 'RELEASED');
});

test('INT-Q J05 observations and decisions have independent environment, version and time windows', () => {
  const { adapter_id, adapter_version, environment, runtime_version } = dshDescriptor;
  const common = { operation: 'start' as const, adapter_id, adapter_version, environment, runtime_version,
    observed_at: 95, valid_from: 90, valid_until: 110 };
  const sources = new DshCapabilitySources();
  const supervisor = {};
  const controller = {};
  const seen = { ...common, availability: 'AVAILABLE' as const, evidence_ref: 'fixture:observation' };
  const ruling = { ...common, admission: 'ALLOWED' as const, decision_ref: 'fixture:decision' };
  const observation = (row: typeof seen) => sources.issue(
    sources.register(supervisor,'observation',row,row.evidence_ref),'observation',row);
  const decision = (row: typeof ruling) => sources.issue(
    sources.register(controller,'decision',row,row.decision_ref),'decision',row);
  const result = (now: number, observations: (typeof seen)[], decisions: (typeof ruling)[]) =>
    normalizeDshCapabilities(now, observations, decisions, sources).find(row => row.operation === 'start')!;
  assert.equal(result(100, [observation(seen)], []).admission, 'PENDING');
  assert.equal(result(100, [], [decision(ruling)]).availability, 'UNKNOWN');
  assert.equal(result(100, [observation(seen)], [decision(ruling)]).availability, 'AVAILABLE');
  assert.equal(result(100, [observation(seen)], [decision(ruling)]).admission, 'ALLOWED');
  assert.equal(result(100, [observation(seen), observation(seen)], [decision(ruling), decision(ruling)]).availability, 'UNKNOWN');
  assert.equal(result(100, [observation(seen), observation(seen)], [decision(ruling), decision(ruling)]).admission, 'BLOCKED');
  const invalid = [{ environment: 'other' }, { adapter_version: 'prior' }, { runtime_version: 'prior' },
    { observed_at: 101 }, { valid_until: 100 }, { valid_from: 101 }, { valid_until: Infinity }];
  for (const change of invalid) {
    assert.equal(result(100, [observation({ ...seen, ...change })], [decision(ruling)]).availability, 'UNKNOWN');
    assert.equal(result(100, [observation(seen)], [decision({ ...ruling, ...change })]).admission, 'PENDING');
  }
  assert.equal(result(100, [observation({ ...seen, valid_from:96 })], [decision({ ...ruling, valid_from:96 })]).admission, 'ALLOWED');
  assert.equal(result(Number.NaN, [observation(seen)], [decision(ruling)]).admission, 'PENDING');
});

test('INT-R fixed wire surface includes both directory methods and all declared request and notification families', () => {
  const requestParams = [
    { cwd: '/synthetic', model: 'example', provider: 'example' },
    { sessionId: 's', contentBlocks: [] }, { sessionId: 's', contentBlocks: [] },
    { sessionId: 's' }, { sessionId: 's' }, { sessionId: 's' }, { sessionId: 's', path: 'relative' }, {},
  ];
  const responseParams = [
    { serverInfo: { name: 'deepseek-harness-sdk-runtime', version: '0.0.1' } },
    { messageId: 'm' }, { kind: 'command', execution: {} }, {}, {}, { cwd: '/synthetic' }, { cwd: '/synthetic' }, {},
  ];
  for (const [i, name] of REQUESTS.entries()) {
    assert.equal(convertDshObservation(sdk(name, 'REQUEST', requestParams[i]), ingress).envelope.semantics, 'UNKNOWN');
    const converted = convertDshObservation(sdk(name, 'RESPONSE', responseParams[i]), ingress);
    assert.equal(converted.envelope.semantics, 'UNKNOWN');
    if (i === 5) assert.equal(converted.category, 'WORKING_DIRECTORY_READ');
    if (i === 6) assert.equal(converted.category, 'WORKING_DIRECTORY_CHANGED');
  }
  const validLog = convertDshObservation(sdk('session.event', 'NOTIFICATION', {
    sessionId: 's', event: { type: 'step/start', seq: 9, time: 999, data: { turn: 2, step: 1 } },
  }), ingress);
  assert.equal(validLog.lifecycle, 'EXECUTION_OBSERVED');
  assert.equal(validLog.scope, 'SESSION');
  assert.equal(validLog.envelope.turn_id, null);
  assert.equal(validLog.envelope.semantics, 'UNKNOWN');
  const partialLog = convertDshObservation(sdk('session.event', 'NOTIFICATION', {
    sessionId: 's', event: { type: 'step/start', seq: 9 },
  }), ingress);
  assert.equal(partialLog.lifecycle, null);
  const notifyParams = [
    { sessionId: 's', event: { type: 'turn/end', seq: 3 } },
    { sessionId: 's', status: 'idle' },
    { sessionId: 's', commandId: 'c', finalResponse: '', finishReason: '' },
    { parentSessionId: 'p', childSessionId: 'c' },
    { parentSessionId: 'p', childSessionId: 'c', status: 'ok', provider: 'p', agentId: 'c', stopReason: {} },
    { requestId: 'r', sessionId: 's' },
  ];
  for (const [i, name] of NOTIFICATIONS.entries()) {
    assert.equal(convertDshObservation(sdk(name, 'NOTIFICATION', notifyParams[i]), ingress).envelope.semantics, 'UNKNOWN');
  }
  const hostParams = [{ requestId: 'q', sessionId: 's', questions: [] }, { sessionId: 's', toolName: 'example' }];
  const hostResults = [{ cancelled: true }, { outcome: 'allowed-once' }];
  for (const [i, name] of HOST_REQUESTS.entries()) {
    assert.equal(convertDshObservation(sdk(name, 'HOST_REQUEST', hostParams[i]), ingress).category, 'HOST_INTERACTION');
    const reply = convertDshObservation(sdk(name, 'HOST_RESPONSE', hostResults[i]), ingress);
    assert.equal(reply.category, 'HOST_INTERACTION_RESPONSE');
    assert.equal(reply.envelope.semantics, 'UNKNOWN');
  }
});

test('INT-S all archived samples are rederived with source, original unknowns and explicit synthetic provenance', () => {
  assert.equal(m02.length, 8);
  assert.equal(m03.length, 16);
  const observations = m03.flatMap(row => row.observations);
  assert.equal(observations.length, 25);
  assert.equal(new Set(observations.map(row => row.original.evidence_ref)).size, 25);
  for (const r of [...m02, ...observations]) {
    assert.equal(r.envelope.observation.kind, 'SYNTHETIC');
    assert.ok(validateEnvelope(r.envelope));
    assert.deepEqual(convertDshObservation(r.raw, r.control).envelope, r.envelope);
  }
  for (const r of observations) {
    assert.deepEqual(r.envelope.evidence_refs, [r.original.evidence_ref]);
    assert.equal(r.envelope.observed_at, r.original.observed_at);
    assert.equal(r.envelope.observation.source_ref, 'fixture:m03:' + r.original.source);
  }
  assert.ok([...m02, ...m03].every(row => row.unknowns.length > 0 && row.tests.length > 0));
});

test('INT-T Bridge reconciliation preserves a trusted lower-sequence terminal that conflicts with the Ledger', () => {
  const { x, t, instance } = setupRunning();
  function deliver(state: string, seq: number) {
    const converted = convertDshObservation({ kind: 'MOCK_EXECUTION', state }, {
      ...ingress, association: binding(t, instance, 'cross-source-' + seq, seq),
    });
    return x.bridge.consume(converted.envelope, x.source).status;
  }
  assert.equal(deliver('RUNNING', 8), 'APPLIED');
  assert.equal(deliver('FAILED', 3), 'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'RUNNING');
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t), false);
  assert.equal(x.core.claim(successor()), null);
});

test('INT-U a current missing stop scope blocks Core release despite a cached complete stop', () => {
  const { x, t, instance } = setupRunning();
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  x.runtime.observe(instance, 'SUCCEEDED', { remote_runs: 'UNKNOWN' });
  assert.equal(x.bridge.receipt(t.dispatch_id)?.stop_observation, 'STOP_CONFIRMED');
  assert.equal(x.release(t), false);
  assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
});
