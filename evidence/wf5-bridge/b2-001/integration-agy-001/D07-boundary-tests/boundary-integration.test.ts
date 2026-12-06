import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const B2_ROOT = process.env.CANDIDATE_B2_ROOT;
if (!B2_ROOT) throw new Error('CANDIDATE_B2_ROOT env var required');

const load = (rel: string) => import(pathToFileURL(join(B2_ROOT, rel)).href);

const { dshDescriptor, normalizeDshCapabilities } = await load('src/dsh/capabilities.ts');
const { convertDshObservation } = await load('src/dsh/events.ts');
const { INPUT_SHA, INTERFACE_VERSION } = await load('src/capabilities.ts');
const { validateEnvelope } = await load('src/interfaces.ts');
const { globalKey, terminal } = await load('src/model.ts');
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
  review_id: 'WF5-BR-B2-INTEGRATION-AGY-001',
  candidate_b2_root: B2_ROOT,
  node_version: process.version,
  cases: {} as Record<string, unknown>,
};
const cases = evidence.cases as Record<string, unknown>;

after(() => {
  const outPath = process.env.BOUNDARY_EVIDENCE_OUT;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(evidence, null, 2) + '\n', 'utf8');
  }
});

test('B01 runtime handshake and enqueue receipts cannot independently advance Dispatch', () => {
  const probes = [
    ['initialize-req', sdk('initialize', 'REQUEST', { cwd: '/iso', provider: 'p', model: 'm' }), null],
    ['initialize-res', sdk('initialize', 'RESPONSE', { serverInfo: { name: 'deepseek-harness-sdk-runtime', version: '0.2.2-rc.5' } }), null],
    ['prompt-req', sdk('session/prompt', 'REQUEST', { sessionId: 's-b01', contentBlocks: [{ type: 'text', text: 'hi' }] }), 's-b01'],
    ['prompt-res', sdk('session/prompt', 'RESPONSE', { messageId: 'msg-b01-1' }), null],
    ['query-prompt-res', sdk('session/query', 'RESPONSE', { kind: 'prompt', messageId: 'msg-b01-2' }), null],
    ['query-cmd-res', sdk('session/query', 'RESPONSE', { kind: 'command', execution: { commandId: 'cmd-1', status: 'ok' } }), null],
    ['query-completed', sdk('session.query.completed', 'NOTIFICATION', { sessionId: 's-b01', commandId: 'cmd-1', finalResponse: 'ok', finishReason: 'done' }), 's-b01'],
  ] as const;

  // Scenario A: SUBMISSION_UNKNOWN (launch in-flight)
  const xUnknown = fixture();
  const tUnknown = task({ dispatch_id: 'dsp-b01-unknown' });
  xUnknown.approve(tUnknown);
  assert.ok(xUnknown.core.claim(tUnknown));
  const unknownStart = xUnknown.bridge.start(tUnknown, xUnknown.projection(tUnknown), { launch: 'in-flight' });
  assert.equal(unknownStart.status, 'RUNTIME_RESULT_UNKNOWN');
  const unknownConsumeStatuses: Record<string, string> = {};
  for (const [idx, [label, wire, expectedSession]] of probes.entries()) {
    const conv = convertDshObservation(wire, {
      ...ingress,
      association: binding(tUnknown, 'instance-hypothetical', 'b01-u-' + idx, idx + 1, {
        expectedSession: expectedSession ?? undefined,
      }),
    });
    assert.equal(conv.envelope.semantics, 'UNKNOWN');
    assert.equal(conv.envelope.launch_observation, null);
    unknownConsumeStatuses[label] = xUnknown.bridge.consume(conv.envelope, xUnknown.source).status;
  }
  const rUnknown = xUnknown.bridge.receipt(tUnknown.dispatch_id)!;
  assert.equal(rUnknown.execution, 'UNKNOWN');
  assert.equal(rUnknown.resolution, 'SUBMISSION_UNKNOWN');
  assert.equal(xUnknown.release(tUnknown), false);
  assert.equal(xUnknown.core.claim(successor()), null);

  // Scenario B: RUNNING dispatch
  const { x: xRun, t: tRun, instance } = startRunning(task({ dispatch_id: 'dsp-b01-run' }));
  const runConsumeStatuses: Record<string, string> = {};
  for (const [idx, [label, wire, expectedSession]] of probes.entries()) {
    const conv = convertDshObservation(wire, {
      ...ingress,
      association: binding(tRun, instance, 'b01-r-' + idx, idx + 1, {
        expectedSession: expectedSession ?? undefined,
      }),
    });
    assert.equal(conv.envelope.semantics, 'UNKNOWN');
    assert.equal(conv.envelope.launch_observation, null);
    runConsumeStatuses[label] = xRun.bridge.consume(conv.envelope, xRun.source).status;
  }
  const rRun = xRun.bridge.receipt(tRun.dispatch_id)!;
  assert.equal(rRun.execution, 'RUNNING');
  assert.equal(xRun.bridge.find(tRun.dispatch_id)?.sequence, -1);
  assert.equal(xRun.release(tRun), false);
  assert.equal(xRun.core.claim(successor()), null);

  cases.B01 = {
    status: 'PASS',
    defect_reproduced: false,
    unknown_dispatch: {
      consume_statuses: unknownConsumeStatuses,
      execution: rUnknown.execution,
      resolution: rUnknown.resolution,
      ownership: rUnknown.ownership,
      release_allowed: false,
      successor_claimed: false,
      metrics: xUnknown.runtime.metrics(),
    },
    running_dispatch: {
      consume_statuses: runConsumeStatuses,
      execution: rRun.execution,
      sequence: xRun.bridge.find(tRun.dispatch_id)?.sequence,
      ownership: rRun.ownership,
      release_allowed: false,
      successor_claimed: false,
      metrics: xRun.runtime.metrics(),
    },
  };
});

test('B02 native message/session identity vs control binding and DEFECT-4 sessionless association bypass', () => {
  const { x, t, instance } = startRunning(task({ dispatch_id: 'dsp-b02' }));

  // 1. Forged wire control fields without independent association
  const forged = convertDshObservation(
    sdk('session.status', 'NOTIFICATION', {
      sessionId: 's-forged',
      status: 'idle',
      dispatch_id: t.dispatch_id,
      execution_instance_id: instance,
      runtime_epoch: 'epoch-1',
      identity_correlation: 'MATCHED',
      semantics: 'SUCCEEDED',
      binding: {
        project_id: t.project_id,
        logical_task_id: t.logical_task_id,
        stage: t.stage,
        attempt: t.attempt,
        ownership_version: t.owner_version,
        dispatch_id: t.dispatch_id,
      },
    }),
    ingress,
  );
  assert.equal(forged.envelope.binding, null);
  assert.equal(forged.envelope.identity_correlation, 'UNKNOWN');
  assert.equal(forged.envelope.semantics, 'UNKNOWN');
  assert.equal(x.bridge.consume(forged.envelope, x.source).status, 'HISTORY_UNCORRELATED');

  // 2. Session mismatch drops binding
  const mismatch = convertDshObservation(
    sdk('session.event', 'NOTIFICATION', { sessionId: 'sess-actual', event: { type: 'turn/end', seq: 1 } }),
    { ...ingress, association: binding(t, instance, 'b02-mismatch', 1, { expectedSession: 'sess-expected' }) },
  );
  assert.equal(mismatch.envelope.binding, null);
  assert.equal(mismatch.envelope.identity_correlation, 'UNKNOWN');
  assert.equal(mismatch.dispatch_ref, null);

  // 3. Subagent child event binds to childSessionId, NOT parentSessionId
  const childWire = sdk('subagent.started', 'NOTIFICATION', { parentSessionId: 'p-sess', childSessionId: 'c-sess' });
  const parentMatch = convertDshObservation(childWire, {
    ...ingress,
    association: binding(t, instance, 'b02-sub-p', 2, { expectedSession: 'p-sess' }),
  });
  const childMatch = convertDshObservation(childWire, {
    ...ingress,
    association: binding(t, instance, 'b02-sub-c', 3, { expectedSession: 'c-sess' }),
  });
  assert.equal(parentMatch.envelope.identity_correlation, 'UNKNOWN');
  assert.equal(parentMatch.envelope.binding, null);
  assert.equal(childMatch.envelope.identity_correlation, 'MATCHED');
  assert.equal(childMatch.envelope.session_id, 'c-sess');

  // 4. dispatch_ref conflict with association throws
  assert.throws(
    () =>
      convertDshObservation(
        sdk('session.status', 'NOTIFICATION', { sessionId: 's', status: 'running' }),
        { ...ingress, dispatch_ref: 'other-dispatch', association: binding(t, instance, 'b02-d', 4, { expectedSession: 's' }) },
      ),
    /INVALID_DSH_OBSERVATION/,
  );

  // 5. DEFECT-4: sessionless message satisfies non-null expected_session_id and can trigger TRUSTED_IDENTITY_CONFLICT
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
  assert.equal(sessionlessPromptRes.envelope.identity_correlation, 'CONFLICT');
  assert.ok(sessionlessPromptRes.envelope.binding !== null);
  const consumeDefect4 = x.bridge.consume(sessionlessPromptRes.envelope, x.source);
  assert.equal(consumeDefect4.status, 'TRUSTED_IDENTITY_CONFLICT');
  const receiptAfter = x.bridge.receipt(t.dispatch_id)!;
  assert.equal(receiptAfter.conflict, true);
  assert.equal(x.release(t), false);

  cases.B02 = {
    status: 'PASS',
    defect_reproduced: true,
    defect_id: 'DEFECT-4',
    forged_wire_binding: forged.envelope.binding,
    forged_consume: 'HISTORY_UNCORRELATED',
    session_mismatch_correlation: mismatch.envelope.identity_correlation,
    subagent_parent_correlation: parentMatch.envelope.identity_correlation,
    subagent_child_correlation: childMatch.envelope.identity_correlation,
    defect4_sessionless_expected_session_bypass: {
      wire_method: 'session/prompt RESPONSE',
      envelope_session_id: sessionlessPromptRes.envelope.session_id,
      expected_session_id: 'expected-nonempty-session',
      envelope_binding_attached: sessionlessPromptRes.envelope.binding !== null,
      consume_status: consumeDefect4.status,
      receipt_conflict: receiptAfter.conflict,
      release_blocked: true,
      metrics: x.runtime.metrics(),
    },
  };
});

test('B03 cross-source contradictory terminals across all 6 terminal pairs, orders, DEFECT-1, and DEFECT-2', () => {
  const orderedPairs = TERMINALS.flatMap(a => TERMINALS.filter(b => b !== a).map(b => [a, b] as const));
  assert.equal(orderedPairs.length, 6);

  const order1Results: unknown[] = [];
  const order2Results: unknown[] = [];
  const defect1AResults: unknown[] = [];

  for (const [evTerm, ledTerm] of orderedPairs) {
    // Order 1: Event terminal -> Ledger opposite -> reconcile()
    {
      const { x, t, instance } = startRunning(task({ dispatch_id: `b03-o1-${evTerm}-${ledTerm}` }));
      const ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: evTerm }, {
        ...ingress,
        association: binding(t, instance, 'ev-1', 5),
      });
      assert.equal(x.bridge.consume(ev.envelope, x.source).status, 'APPLIED');
      x.runtime.observe(instance, ledTerm, stopped);
      const rec = x.bridge.reconcile(t.dispatch_id);
      assert.equal(rec.status, 'RECONCILIATION_CONFLICT');
      assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      const released = x.release(t);
      assert.equal(released, false);
      order1Results.push({
        pair: [evTerm, ledTerm],
        reconcile: rec.status,
        conflict: x.bridge.receipt(t.dispatch_id)?.conflict,
        released,
        starts: x.runtime.metrics().start_request_count,
      });
    }

    // Order 2: Ledger terminal -> reconcile() -> Event opposite
    {
      const { x, t, instance } = startRunning(task({ dispatch_id: `b03-o2-${evTerm}-${ledTerm}` }));
      x.runtime.observe(instance, ledTerm, stopped);
      assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
      const ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: evTerm }, {
        ...ingress,
        association: binding(t, instance, 'ev-2', 5),
      });
      const cons = x.bridge.consume(ev.envelope, x.source);
      assert.equal(cons.status, 'TERMINAL_OR_EVENT_CONFLICT');
      assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
      const released = x.release(t);
      assert.equal(released, false);
      order2Results.push({
        pair: [evTerm, ledTerm],
        consume: cons.status,
        conflict: x.bridge.receipt(t.dispatch_id)?.conflict,
        released,
        starts: x.runtime.metrics().start_request_count,
      });
    }

    // DEFECT-1A: reconcile() while RUNNING -> Event terminal evTerm -> Ledger ledTerm + stopped -> verify_stop() -> release()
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
      const released = x.release(t);
      const receipt = x.bridge.receipt(t.dispatch_id)!;
      const ledgerState = x.runtime.status(instance)!.execution;
      assert.equal(released, true);
      assert.equal(receipt.conflict, false);
      assert.equal(receipt.execution, evTerm);
      assert.equal(ledgerState, ledTerm);
      assert.notEqual(receipt.execution, ledgerState);
      assert.equal(receipt.ownership, 'RELEASED');
      defect1AResults.push({
        pair: [evTerm, ledTerm],
        bridge_execution: receipt.execution,
        ledger_execution: ledgerState,
        conflict: receipt.conflict,
        released,
        ownership: receipt.ownership,
        starts: x.runtime.metrics().start_request_count,
      });
    }
  }

  // DEFECT-1B: start -> Event terminal FAILED -> reconcile() while Ledger RUNNING -> Ledger SUCCEEDED -> release()
  const d1b = startRunning(task({ dispatch_id: 'b03-d1b' }));
  const evD1b = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(d1b.t, d1b.instance, 'ev-d1b', 5),
  });
  assert.equal(d1b.x.bridge.consume(evD1b.envelope, d1b.x.source).status, 'APPLIED');
  assert.equal(d1b.x.bridge.reconcile(d1b.t.dispatch_id).status, 'MATCHED');
  d1b.x.runtime.observe(d1b.instance, 'SUCCEEDED', stopped);
  assert.equal(d1b.x.bridge.verify_stop(d1b.t.dispatch_id).status, 'STOP_CONFIRMED');
  const d1bReleased = d1b.x.release(d1b.t);
  assert.equal(d1bReleased, true);
  assert.equal(d1b.x.bridge.receipt(d1b.t.dispatch_id)?.ownership, 'RELEASED');

  // DEFECT-2: response-lost -> pre-reconcile trusted FAILED@3 -> HISTORY_STALE -> Ledger SUCCEEDED -> reconcile() -> release()
  const xD2 = fixture();
  const tD2 = task({ dispatch_id: 'b03-d2' });
  xD2.approve(tD2);
  assert.ok(xD2.core.claim(tD2));
  assert.equal(xD2.bridge.start(tD2, xD2.projection(tD2), { launch: 'response-lost' }).status, 'RUNTIME_RESULT_UNKNOWN');
  const evD2 = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(tD2, 'instance-1', 'ev-d2-pre', 3),
  });
  const preConsume = xD2.bridge.consume(evD2.envelope, xD2.source);
  assert.equal(preConsume.status, 'HISTORY_STALE');
  xD2.runtime.observe('instance-1', 'SUCCEEDED', stopped);
  const d2Reconcile = xD2.bridge.reconcile(tD2.dispatch_id);
  assert.equal(d2Reconcile.status, 'MATCHED');
  assert.equal(xD2.bridge.verify_stop(tD2.dispatch_id).status, 'STOP_CONFIRMED');
  const d2Released = xD2.release(tD2);
  assert.equal(d2Released, true);
  assert.equal(xD2.bridge.receipt(tD2.dispatch_id)?.conflict, false);
  assert.equal(xD2.bridge.receipt(tD2.dispatch_id)?.ownership, 'RELEASED');

  cases.B03 = {
    status: 'PASS',
    defect_reproduced: true,
    defect_ids: ['DEFECT-1', 'DEFECT-2'],
    invariants_violated: ['WF5-INV-009', 'WF5-INV-015'],
    order1_caught_all_6: order1Results,
    order2_caught_all_6: order2Results,
    defect1A_reconcile_before_terminals_all_6_bypassed: defect1AResults,
    defect1B_event_then_reconcile_while_running_then_ledger_bypassed: {
      bridge_execution: d1b.x.bridge.receipt(d1b.t.dispatch_id)?.execution,
      ledger_execution: d1b.x.runtime.status(d1b.instance)?.execution,
      conflict: d1b.x.bridge.receipt(d1b.t.dispatch_id)?.conflict,
      released: d1bReleased,
      ownership: d1b.x.bridge.receipt(d1b.t.dispatch_id)?.ownership,
    },
    defect2_response_lost_pre_reconcile_event_dropped_bypassed: {
      pre_reconcile_consume_status: preConsume.status,
      reconcile_status: d2Reconcile.status,
      archived_trusted_terminal_in_journal: xD2.bridge.journal.read().events[0]?.event?.semantics,
      bridge_execution: xD2.bridge.receipt(tD2.dispatch_id)?.execution,
      ledger_execution: xD2.runtime.status('instance-1')?.execution,
      conflict: xD2.bridge.receipt(tD2.dispatch_id)?.conflict,
      released: d2Released,
      ownership: xD2.bridge.receipt(tD2.dispatch_id)?.ownership,
    },
  };
});

test('B04 low-sequence archived contradictory terminal reconciliation and DEFECT-1C/DEFECT-2 variants', () => {
  const orderedPairs = TERMINALS.flatMap(a => TERMINALS.filter(b => b !== a).map(b => [a, b] as const));
  const caughtWithReopen: unknown[] = [];

  for (const [lowTerm, ledTerm] of orderedPairs) {
    const { x, t, instance } = startRunning(task({ dispatch_id: `b04-c-${lowTerm}-${ledTerm}` }));
    const run8 = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'RUNNING' }, {
      ...ingress,
      association: binding(t, instance, 'b04-r8', 8),
    });
    const low0 = convertDshObservation({ kind: 'MOCK_EXECUTION', state: lowTerm }, {
      ...ingress,
      association: binding(t, instance, 'b04-low0', 0),
    });
    assert.equal(x.bridge.consume(run8.envelope, x.source).status, 'APPLIED');
    assert.equal(x.bridge.consume(low0.envelope, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.execution, 'RUNNING');
    const reopened = x.reopen();
    x.runtime.observe(instance, ledTerm, stopped);
    const rec = reopened.reconcile(t.dispatch_id);
    assert.equal(rec.status, 'RECONCILIATION_CONFLICT');
    assert.equal(reopened.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const released = x.core.decideRelease(() => reopened.releaseEvidence(t, x.projection(t)), x.runtime);
    assert.equal(released, false);
    caughtWithReopen.push({
      pair: [lowTerm, ledTerm],
      reconcile_after_reopen: rec.status,
      released,
      starts: x.runtime.metrics().start_request_count,
    });
  }

  // DEFECT-1C: reconcile while RUNNING -> RUNNING@8 -> low-seq FAILED@3 -> Ledger SUCCEEDED -> FAILED@9 -> release() true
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
  const d1cReleased = d1c.x.release(d1c.t);
  assert.equal(d1cReleased, true);

  // DEFECT-2 low-seq variant: response-lost -> RUNNING@8 & FAILED@3 both archived as HISTORY_STALE -> reconcile MATCHED -> release() true
  const xD2 = fixture();
  const tD2 = task({ dispatch_id: 'b04-d2' });
  xD2.approve(tD2);
  assert.ok(xD2.core.claim(tD2));
  assert.equal(xD2.bridge.start(tD2, xD2.projection(tD2), { launch: 'response-lost' }).status, 'RUNTIME_RESULT_UNKNOWN');
  for (const [state, seq] of [['RUNNING', 8], ['FAILED', 3]] as const) {
    const c = convertDshObservation({ kind: 'MOCK_EXECUTION', state }, {
      ...ingress,
      association: binding(tD2, 'instance-1', 'b04-d2-' + seq, seq),
    });
    assert.equal(xD2.bridge.consume(c.envelope, xD2.source).status, 'HISTORY_STALE');
  }
  xD2.runtime.observe('instance-1', 'SUCCEEDED', stopped);
  assert.equal(xD2.bridge.reconcile(tD2.dispatch_id).status, 'MATCHED');
  assert.equal(xD2.bridge.verify_stop(tD2.dispatch_id).status, 'STOP_CONFIRMED');
  const d2Released = xD2.release(tD2);
  assert.equal(d2Released, true);

  cases.B04 = {
    status: 'PASS',
    defect_reproduced: true,
    defect_ids: ['DEFECT-1', 'DEFECT-2'],
    invariants_violated: ['WF5-INV-009', 'WF5-INV-015'],
    caught_with_reopen_all_6: caughtWithReopen,
    defect1C_reconcile_while_running_low_seq_bypassed: {
      bridge_execution: d1c.x.bridge.receipt(d1c.t.dispatch_id)?.execution,
      ledger_execution: d1c.x.runtime.status(d1c.instance)?.execution,
      conflict: d1c.x.bridge.receipt(d1c.t.dispatch_id)?.conflict,
      released: d1cReleased,
    },
    defect2_response_lost_low_seq_bypassed: {
      journal_event_dispositions: xD2.bridge.journal.read().events.map((e: { disposition: string }) => e.disposition),
      bridge_execution: xD2.bridge.receipt(tD2.dispatch_id)?.execution,
      ledger_execution: xD2.runtime.status('instance-1')?.execution,
      released: d2Released,
    },
  };
});

test('B05 unresolved contradictory terminal blocks release/successor when caught, but DEFECT-1 and DEFECT-2 permit illegal successor launch', () => {
  // 1. Caught path
  const caught = startRunning(task({ dispatch_id: 'b05-caught' }));
  const evCaught = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(caught.t, caught.instance, 'b05-ev', 4),
  });
  assert.equal(caught.x.bridge.consume(evCaught.envelope, caught.x.source).status, 'APPLIED');
  caught.x.runtime.observe(caught.instance, 'SUCCEEDED', stopped);
  assert.equal(caught.x.bridge.reconcile(caught.t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
  assert.equal(caught.x.bridge.verify_stop(caught.t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(caught.x.release(caught.t), false);
  assert.equal(caught.x.core.claim(successor()), null);
  assert.equal(caught.x.runtime.metrics().start_request_count, 1);

  // 2. DEFECT-1 full illegal successor launch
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
  const d1Released = d1.release(t1);
  assert.equal(d1Released, true);
  const t1Succ = successor({ dispatch_id: 'b05-d1-a2' });
  d1.approve(t1Succ);
  const d1Claim2 = d1.core.claim(t1Succ);
  assert.ok(d1Claim2 !== null);
  const patchBytes = Buffer.from('synthetic candidate patch');
  trustCandidate(d1, t1, t1Succ, patchBytes);
  const d1Resume = d1.bridge.resume(t1Succ, d1.projection(t1Succ), checkpoint(t1, t1Succ, patchBytes), () => patchBytes);
  assert.equal(d1Resume.status, 'RUNNING');
  assert.equal(d1Resume.instance_id, 'instance-2');
  assert.equal(d1.runtime.metrics().start_request_count, 2);
  assert.equal(d1.runtime.metrics().created_instance_count, 2);

  // 3. DEFECT-2 full illegal successor launch
  const d2 = fixture();
  const t2 = task({ dispatch_id: 'b05-d2-a1' });
  d2.approve(t2);
  assert.ok(d2.core.claim(t2));
  assert.equal(d2.bridge.start(t2, d2.projection(t2), { launch: 'response-lost' }).status, 'RUNTIME_RESULT_UNKNOWN');
  const d2Ev = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'FAILED' }, {
    ...ingress,
    association: binding(t2, 'instance-1', 'b05-d2-fail', 3),
  });
  assert.equal(d2.bridge.consume(d2Ev.envelope, d2.source).status, 'HISTORY_STALE');
  d2.runtime.observe('instance-1', 'SUCCEEDED', stopped);
  assert.equal(d2.bridge.reconcile(t2.dispatch_id).status, 'MATCHED');
  assert.equal(d2.bridge.verify_stop(t2.dispatch_id).status, 'STOP_CONFIRMED');
  const d2Released = d2.release(t2);
  assert.equal(d2Released, true);
  const t2Succ = successor({ dispatch_id: 'b05-d2-a2' });
  d2.approve(t2Succ);
  const d2Claim2 = d2.core.claim(t2Succ);
  assert.ok(d2Claim2 !== null);
  trustCandidate(d2, t2, t2Succ, patchBytes);
  const d2Resume = d2.bridge.resume(t2Succ, d2.projection(t2Succ), checkpoint(t2, t2Succ, patchBytes), () => patchBytes);
  assert.equal(d2Resume.status, 'RUNNING');
  assert.equal(d2Resume.instance_id, 'instance-2');
  assert.equal(d2.runtime.metrics().start_request_count, 2);
  assert.equal(d2.runtime.metrics().created_instance_count, 2);

  cases.B05 = {
    status: 'PASS',
    defect_reproduced: true,
    defect_ids: ['DEFECT-1', 'DEFECT-2'],
    invariants_violated: ['WF5-INV-009', 'WF5-INV-015'],
    caught_conflict: {
      released: false,
      ownership: caught.x.core.current(globalKey(caught.t))?.state,
      successor_claimed: false,
      metrics: caught.x.runtime.metrics(),
    },
    defect1_illegal_successor_takeover: {
      released: d1Released,
      ownership_after_release: d1.bridge.receipt(t1.dispatch_id)?.ownership,
      successor_claimed: d1Claim2 !== null,
      successor_resume_status: d1Resume.status,
      successor_instance_id: d1Resume.instance_id,
      metrics: d1.runtime.metrics(),
    },
    defect2_illegal_successor_takeover: {
      released: d2Released,
      ownership_after_release: d2.bridge.receipt(t2.dispatch_id)?.ownership,
      successor_claimed: d2Claim2 !== null,
      successor_resume_status: d2Resume.status,
      successor_instance_id: d2Resume.instance_id,
      metrics: d2.runtime.metrics(),
    },
  };
});

test('B06 stale, unrelated, unverified, and duplicate events never block a valid current Attempt', () => {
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
  assert.equal(res.status, 'RUNNING');
  const inst2 = res.instance_id as string;

  // Unverified sources
  const conflictEvent = convertDshObservation(
    sdk('session.status', 'NOTIFICATION', { sessionId: 's-b06', status: 'idle' }),
    { ...ingress, association: binding(t2, inst2, 'b06-c', null, { expectedSession: 's-b06', conflict: true }) },
  ).envelope;
  const wrongProjectHandle = new (x.source.constructor as never)();
  assert.equal(x.bridge.consume(conflictEvent, null).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume(conflictEvent, {}).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.ok(wrongProjectHandle !== undefined);

  // Stale / unrelated trusted conflict events
  const staleTargets = [
    ['old-attempt', binding(t1, inst1, 'b06-old-att', null, { expectedSession: 's-b06', conflict: true })],
    ['old-instance', binding(t2, inst1, 'b06-old-inst', null, { expectedSession: 's-b06', conflict: true })],
    ['old-epoch', binding(t2, inst2, 'b06-old-epoch', null, { expectedSession: 's-b06', conflict: true, epoch: 'epoch-old' })],
    ['other-task', binding({ ...t2, logical_task_id: 'other-task' }, inst2, 'b06-other-task', null, { expectedSession: 's-b06', conflict: true })],
  ] as const;
  const staleDispositions: Record<string, string> = {};
  for (const [label, assoc] of staleTargets) {
    const e = convertDshObservation(
      sdk('session.status', 'NOTIFICATION', { sessionId: 's-b06', status: 'idle' }),
      { ...ingress, association: assoc },
    ).envelope;
    staleDispositions[label] = x.bridge.consume(e, x.source).status;
    assert.equal(staleDispositions[label], 'HISTORY_STALE');
  }

  // Ordinary duplicate event + canonical JSON key permutation for RUNNING and SUCCEEDED
  const dupRunA = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'RUNNING' }, {
    ...ingress,
    association: binding(t2, inst2, 'b06-dup-run', 2),
  }).envelope;
  const dupRunB = convertDshObservation({ state: 'RUNNING', kind: 'MOCK_EXECUTION' }, {
    ...ingress,
    association: binding(t2, inst2, 'b06-dup-run', 2),
  }).envelope;
  assert.equal(x.bridge.consume(dupRunA, x.source).status, 'APPLIED');
  assert.equal(x.bridge.consume(dupRunB, x.source).status, 'DUPLICATE_EVENT');

  const dupSuccA = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'SUCCEEDED' }, {
    ...ingress,
    association: binding(t2, inst2, 'b06-dup-succ', 3),
  }).envelope;
  const dupSuccB = convertDshObservation({ state: 'SUCCEEDED', kind: 'MOCK_EXECUTION' }, {
    ...ingress,
    association: binding(t2, inst2, 'b06-dup-succ', 3),
  }).envelope;
  assert.equal(x.bridge.consume(dupSuccA, x.source).status, 'APPLIED');
  assert.equal(x.bridge.consume(dupSuccB, x.source).status, 'DUPLICATE_EVENT');

  x.runtime.observe(inst2, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t2.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t2.dispatch_id).status, 'STOP_CONFIRMED');
  const released2 = x.release(t2);
  assert.equal(released2, true);
  assert.equal(x.bridge.receipt(t2.dispatch_id)?.conflict, false);

  cases.B06 = {
    status: 'PASS',
    defect_reproduced: false,
    stale_dispositions: staleDispositions,
    duplicate_run: 'DUPLICATE_EVENT',
    duplicate_succeeded: 'DUPLICATE_EVENT',
    attempt2_released: released2,
    attempt2_conflict: x.bridge.receipt(t2.dispatch_id)?.conflict,
    attempt2_ownership: x.bridge.receipt(t2.dispatch_id)?.ownership,
  };
});

test('B07 missing, active, or epoch-mismatched stop scopes block release despite cached STOP_CONFIRMED', () => {
  const { x, t, instance } = startRunning(task({ dispatch_id: 'dsp-b07' }));
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');

  const scopeBlocks: Record<string, unknown> = {};
  for (const scope of Object.keys(stopped) as (keyof typeof stopped)[]) {
    for (const badState of ['UNKNOWN', 'ACTIVE'] as const) {
      x.runtime.observe(instance, 'SUCCEEDED', { ...stopped, [scope]: badState });
      // Bridge receipt stays stale STOP_CONFIRMED and releaseEvidence still returns non-null before verify_stop()!
      const staleReceiptStop = x.bridge.receipt(t.dispatch_id)?.stop_observation;
      const staleBridgeEvidence = x.bridge.releaseEvidence(t, x.projection(t));
      const released = x.release(t);
      assert.equal(staleReceiptStop, 'STOP_CONFIRMED');
      assert.ok(staleBridgeEvidence !== null);
      assert.equal(released, false);
      assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
      scopeBlocks[`${scope}:${badState}`] = {
        stale_bridge_receipt: staleReceiptStop,
        stale_bridge_evidence_submitted: staleBridgeEvidence !== null,
        core_release_blocked: !released,
        ownership: x.core.current(globalKey(t))?.state,
      };
    }
  }

  // Epoch mismatch invalidates Bridge stop proof
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  x.runtime.ledger.update((s: { instances: { id: string; epoch: string }[] }) => {
    s.instances.find(i => i.id === instance)!.epoch = 'epoch-2';
  });
  const epochProof = x.bridge.verify_stop(t.dispatch_id);
  assert.equal(epochProof.status, 'STOP_UNKNOWN');
  assert.equal(x.release(t), false);

  cases.B07 = {
    status: 'PASS',
    defect_reproduced: false,
    note_j03_stale_bridge_evidence: 'Bridge.releaseEvidence() emits non-null stale STOP_CONFIRMED evidence; Core.decideRelease() catches live mismatch via direct runtime.verify_stop() call.',
    scope_blocks_count: Object.keys(scopeBlocks).length,
    scope_blocks: scopeBlocks,
    epoch_mismatch_verify_stop: epochProof.status,
    ownership_after_epoch_mismatch: x.core.current(globalKey(t))?.state,
  };
});

test('B08 shutdown, single-process exit, six-scope stop observation, and Core release remain separated', () => {
  const { x, t, instance } = startRunning(task({ dispatch_id: 'dsp-b08' }));

  const shutdownReq = convertDshObservation(sdk('shutdown', 'REQUEST', {}), ingress);
  const shutdownRes = convertDshObservation(sdk('shutdown', 'RESPONSE', {}), ingress);
  const eof = convertDshObservation({ kind: 'STDIN_EOF' }, ingress);
  const termPosix = convertDshObservation({ kind: 'PLATFORM_TERMINATION', platform: 'POSIX', mechanism: 'SIGTERM' }, ingress);
  const termWin = convertDshObservation({ kind: 'PLATFORM_TERMINATION', platform: 'WINDOWS', mechanism: 'TERMINATE_PROCESS' }, ingress);
  assert.throws(
    () => convertDshObservation({ kind: 'PLATFORM_TERMINATION', platform: 'WINDOWS', mechanism: 'SIGTERM' }, ingress),
    /INVALID_DSH_OBSERVATION/,
  );
  const procExit = convertDshObservation({ kind: 'PROCESS_EXIT_OBSERVED' }, ingress);
  assert.equal(shutdownReq.envelope.stop_observation, null);
  assert.equal(shutdownRes.envelope.stop_observation, null);
  assert.equal(eof.envelope.stop_observation, null);
  assert.equal(termPosix.envelope.stop_observation, null);
  assert.equal(termWin.envelope.stop_observation, null);
  assert.equal(procExit.envelope.stop_observation?.scopes.instance, 'STOPPED');
  assert.equal(procExit.envelope.stop_observation?.scopes.process_tree, 'UNKNOWN');

  // Wire STOP_SCOPE_OBSERVATION claiming all 6 STOPPED cannot make verify_stop confirm
  const forgedStop = convertDshObservation({ kind: 'STOP_SCOPE_OBSERVATION', scopes: stopped }, {
    ...ingress,
    association: binding(t, instance, 'b08-stop-wire', 2),
  });
  assert.equal(x.bridge.consume(forgedStop.envelope, x.source).status, 'IGNORED_ORDER_OR_REGRESSION');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
  assert.equal(x.release(t), false);

  // 5 of 6 scopes stopped -> still STOP_UNKNOWN
  x.runtime.observe(instance, 'SUCCEEDED', { ...stopped, remote_runs: 'UNKNOWN' });
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_UNKNOWN');
  assert.equal(x.release(t), false);

  // 6 of 6 scopes stopped -> STOP_CONFIRMED, Core STILL HELD until decideRelease
  x.runtime.observe(instance, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.core.current(globalKey(t))?.state, 'HELD');

  // Core release decision transitions to RELEASED
  assert.equal(x.release(t), true);
  assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');
  assert.ok(x.bridge.receipt(t.dispatch_id)?.core_release_ref);

  cases.B08 = {
    status: 'PASS',
    defect_reproduced: false,
    shutdown_stop_observation: shutdownRes.envelope.stop_observation,
    process_exit_scopes: procExit.envelope.stop_observation?.scopes,
    five_of_six_verify_stop: 'STOP_UNKNOWN',
    six_of_six_before_core_ownership: 'HELD',
    after_core_release_ownership: x.core.current(globalKey(t))?.state,
    core_release_ref: x.bridge.receipt(t.dispatch_id)?.core_release_ref,
  };
});

test('B09 native session/resume cannot bypass engineering checkpoint integrity or current authorization', () => {
  const { x, t: t1, instance: inst1 } = startRunning(task({ dispatch_id: 'dsp-b09-1' }));
  x.runtime.observe(inst1, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t1), true);

  // Native session/resume wire observation has no checkpoint trust or continuation authority
  const nativeResume = convertDshObservation(sdk('session/resume', 'RESPONSE', {}), {
    ...ingress,
    association: binding(t1, inst1, 'b09-nat-res', 2),
  });
  assert.equal(nativeResume.category, 'SESSION_RESTORED');
  assert.equal(nativeResume.envelope.semantics, 'UNKNOWN');

  const t2 = successor({ dispatch_id: 'dsp-b09-2' });
  x.approve(t2);
  assert.ok(x.core.claim(t2));

  let readerCalls = 0;
  const goodBytes = Buffer.from('synthetic candidate patch');
  const countingReader = () => {
    readerCalls++;
    return goodBytes;
  };

  // 1. Direct start bypasses checkpoint -> CHECKPOINT_REQUIRED
  assert.equal(x.start(t2).status, 'CHECKPOINT_REQUIRED');
  // 2. Missing trusted candidate -> CHECKPOINT_TRUST_MISSING (reader not called)
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), countingReader).status, 'CHECKPOINT_TRUST_MISSING');
  assert.equal(readerCalls, 0);

  // 3. Trusted candidate registered, but tampered artifact -> CHECKPOINT_HASH
  trustCandidate(x, t1, t2, goodBytes);
  assert.equal(
    x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), () => Buffer.from('tampered')).status,
    'CHECKPOINT_HASH',
  );

  // 4. Revoked authorization -> AUTHORIZATION_OR_DEPENDENCY
  x.approve(t2, { revoked: true });
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), countingReader).status, 'AUTHORIZATION_OR_DEPENDENCY');

  // 5. Expired authorization -> AUTHORIZATION_OR_DEPENDENCY
  x.approve(t2, { expires_at: 100 });
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), countingReader).status, 'AUTHORIZATION_OR_DEPENDENCY');

  // 6. Missing RESUME action -> AUTHORIZATION_OR_DEPENDENCY
  x.approve(t2, { actions: ['START', 'CHECKPOINT', 'RELEASE'] });
  assert.equal(x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), countingReader).status, 'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(x.runtime.metrics().start_request_count, 1);

  // 7. Restore valid authorization -> resume succeeds
  x.approve(t2);
  const okResume = x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, goodBytes), countingReader);
  assert.equal(okResume.status, 'RUNNING');
  assert.equal(x.runtime.metrics().start_request_count, 2);

  cases.B09 = {
    status: 'PASS',
    defect_reproduced: false,
    native_resume_semantics: nativeResume.envelope.semantics,
    reader_calls_before_trust: 0,
    tampered_artifact_status: 'CHECKPOINT_HASH',
    revoked_auth_status: 'AUTHORIZATION_OR_DEPENDENCY',
    expired_auth_status: 'AUTHORIZATION_OR_DEPENDENCY',
    missing_resume_action_status: 'AUTHORIZATION_OR_DEPENDENCY',
    valid_resume_status: okResume.status,
    total_starts: x.runtime.metrics().start_request_count,
  };
});

test('B10 J05 capability validity, noise resistance, and DEFECT-3A/3B/3C findings', () => {
  const { adapter_id, adapter_version, environment, runtime_version } = dshDescriptor;
  const base = {
    operation: 'start' as const,
    adapter_id,
    adapter_version,
    environment,
    runtime_version,
    observed_at: 95,
    valid_from: 90,
    valid_until: 110,
  };
  const obsOk = { ...base, availability: 'AVAILABLE' as const, evidence_ref: 'supervisor:obs:1' };
  const decOk = { ...base, admission: 'ALLOWED' as const, decision_ref: 'core:decision:1' };

  // Valid positive pair
  const pos = normalizeDshCapabilities(100, [obsOk], [decOk]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(pos.availability, 'AVAILABLE');
  assert.equal(pos.admission, 'ALLOWED');

  // Expired/wrong-env noise does NOT corrupt valid current record
  const noiseObs = { ...obsOk, environment: 'other-env', evidence_ref: 'noise:1' };
  const expiredDec = { ...decOk, valid_until: 100, decision_ref: 'expired:1' };
  const noisyPos = normalizeDshCapabilities(100, [obsOk, noiseObs], [decOk, expiredDec]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(noisyPos.availability, 'AVAILABLE');
  assert.equal(noisyPos.admission, 'ALLOWED');

  // Same-window contradiction -> BLOCKED
  const blockSameWindow = { ...decOk, admission: 'BLOCKED' as const, decision_ref: 'core:block:1' };
  const contradicted = normalizeDshCapabilities(100, [obsOk], [decOk, blockSameWindow]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(contradicted.admission, 'BLOCKED');

  // DEFECT-3A: Revocation issued at observed_at=95 effective valid_from=100 is dropped because valid_from <= observed_at fails!
  const activeAllow = {
    ...decOk,
    observed_at: 90,
    valid_from: 90,
    valid_until: 200,
    admission: 'ALLOWED' as const,
    decision_ref: 'core:allow:prior',
  };
  const scheduledRevoke = {
    ...decOk,
    observed_at: 95,
    valid_from: 100,
    valid_until: 200,
    admission: 'BLOCKED' as const,
    decision_ref: 'core:revoke:effective-at-100',
  };
  const afterScheduledRevoke = normalizeDshCapabilities(105, [obsOk], [activeAllow, scheduledRevoke]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(afterScheduledRevoke.admission, 'ALLOWED');

  // DEFECT-3B: Same self-referential ref accepted for both observation and decision
  const selfRefObs = { ...obsOk, evidence_ref: dshDescriptor.source_ref };
  const selfRefDec = { ...decOk, decision_ref: dshDescriptor.source_ref };
  const selfRefResult = normalizeDshCapabilities(100, [selfRefObs], [selfRefDec]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(selfRefResult.availability, 'AVAILABLE');
  assert.equal(selfRefResult.admission, 'ALLOWED');

  // DEFECT-3C: UNAVAILABLE observation does not cross-gate ALLOWED decision
  const unavailObs = { ...obsOk, availability: 'UNAVAILABLE' as const, evidence_ref: 'supervisor:down' };
  const unavailVsAllow = normalizeDshCapabilities(100, [unavailObs], [decOk]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(unavailVsAllow.availability, 'UNAVAILABLE');
  assert.equal(unavailVsAllow.admission, 'ALLOWED');

  cases.B10 = {
    status: 'PASS',
    defect_reproduced: true,
    defect_id: 'DEFECT-3',
    positive_valid: { availability: pos.availability, admission: pos.admission },
    noisy_expired_filtered_cleanly: { availability: noisyPos.availability, admission: noisyPos.admission },
    same_window_contradiction: contradicted.admission,
    defect3A_scheduled_revocation_dropped_remains_ALLOWED: afterScheduledRevoke.admission,
    defect3B_non_independent_self_ref_accepted: {
      ref: dshDescriptor.source_ref,
      availability: selfRefResult.availability,
      admission: selfRefResult.admission,
    },
    defect3C_unavailable_obs_allows_admission: {
      availability: unavailVsAllow.availability,
      admission: unavailVsAllow.admission,
    },
  };
});

test('B11 missing, stale, wrong-scope, or over-limit quota/cost evidence blocks START, RESUME, and REPLAY', () => {
  const x = fixture();
  const t1 = task({ dispatch_id: 'dsp-b11-1', quota_required: true, max_cost: 5 });
  x.approve(t1);
  assert.ok(x.core.claim(t1));
  const scope = JSON.stringify([t1.provider, t1.node, t1.workspace]);

  // initialize handshake with model config supplies no quota/cost
  const initRes = convertDshObservation(
    sdk('initialize', 'RESPONSE', { serverInfo: { name: 'deepseek-harness-sdk-runtime', version: '0.2.2-rc.5' } }),
    ingress,
  );
  assert.equal(initRes.envelope.semantics, 'UNKNOWN');
  assert.equal(x.start(t1).status, 'RESOURCE_UNKNOWN');

  // Unreliable, expired, future, wrong-scope, wrong-unit, NaN, over-limit cost
  const validQuota = { scope, value: 2, unit: 'slots', source: 'fixture:q', observed_at: 95, expires_at: 120, reliable: true };
  const validCost = { scope, value: 4, unit: 'mock-unit', source: 'fixture:c', observed_at: 95, expires_at: 120, reliable: true };
  const badCostVariants = [
    ['unreliable', { ...validCost, reliable: false }, 'RESOURCE_UNKNOWN'],
    ['expired', { ...validCost, expires_at: 100 }, 'RESOURCE_UNKNOWN'],
    ['future', { ...validCost, observed_at: 101 }, 'RESOURCE_UNKNOWN'],
    ['wrong-scope', { ...validCost, scope: 'other-scope' }, 'RESOURCE_UNKNOWN'],
    ['wrong-unit', { ...validCost, unit: 'usd' }, 'RESOURCE_UNKNOWN'],
    ['nan-value', { ...validCost, value: Number.NaN }, 'RESOURCE_UNKNOWN'],
    ['over-max-cost', { ...validCost, value: 6 }, 'RESOURCE_LIMIT'],
  ] as const;

  const startGateResults: Record<string, string> = {};
  x.options.quota = validQuota;
  for (const [label, badCost, expected] of badCostVariants) {
    x.options.cost = badCost;
    const r = x.start(t1);
    assert.equal(r.status, expected);
    startGateResults[label] = r.status;
  }
  assert.equal(x.runtime.metrics().start_request_count, 0);

  // Also test REPLAY blocked when quota/cost missing
  x.options.cost = validCost;
  const xReplay = fixture();
  const tR = task({ dispatch_id: 'dsp-b11-replay', quota_required: true, max_cost: 5 });
  xReplay.approve(tR);
  assert.ok(xReplay.core.claim(tR));
  xReplay.options.quota = validQuota;
  xReplay.options.cost = validCost;
  assert.equal(xReplay.bridge.start(tR, xReplay.projection(tR), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
  xReplay.runtime.sealUnstarted(tR, true);
  xReplay.options.cost = null;
  const replayBlocked = xReplay.bridge.replay(tR, xReplay.projection(tR), idem(tR));
  assert.equal(replayBlocked.status, 'RESOURCE_UNKNOWN');
  assert.equal(xReplay.runtime.metrics().start_request_count, 1);

  // Positive START with valid quota + cost, then RESUME blocked when cost missing
  assert.equal(x.start(t1).status, 'RUNNING');
  x.runtime.observe('instance-1', 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t1), true);

  const t2 = successor({ dispatch_id: 'dsp-b11-2', quota_required: true, max_cost: 5 });
  x.approve(t2);
  assert.ok(x.core.claim(t2));
  const bytes = Buffer.from('synthetic candidate patch');
  trustCandidate(x, t1, t2, bytes);
  x.options.quota = null;
  const resumeBlocked = x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, bytes), () => bytes);
  assert.equal(resumeBlocked.status, 'RESOURCE_UNKNOWN');
  assert.equal(x.runtime.metrics().start_request_count, 1);

  cases.B11 = {
    status: 'PASS',
    defect_reproduced: false,
    start_gate_results: startGateResults,
    replay_blocked_status: replayBlocked.status,
    resume_blocked_status: resumeBlocked.status,
    zero_extra_launches_when_blocked: true,
  };
});

test('B12 clean end-to-end synthetic lifecycle, reconciliation, and authorized checkpoint continuation', () => {
  const { adapter_id, adapter_version, environment, runtime_version } = dshDescriptor;
  const capObs = {
    operation: 'start' as const,
    adapter_id,
    adapter_version,
    environment,
    runtime_version,
    observed_at: 95,
    valid_from: 90,
    valid_until: 200,
    availability: 'AVAILABLE' as const,
    evidence_ref: 'supervisor:b12:obs',
  };
  const capDec = {
    operation: 'start' as const,
    adapter_id,
    adapter_version,
    environment,
    runtime_version,
    observed_at: 95,
    valid_from: 90,
    valid_until: 200,
    admission: 'ALLOWED' as const,
    decision_ref: 'core:b12:dec',
  };
  const capStart = normalizeDshCapabilities(100, [capObs], [capDec]).find((r: { operation: string }) => r.operation === 'start')!;
  assert.equal(capStart.availability, 'AVAILABLE');
  assert.equal(capStart.admission, 'ALLOWED');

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

  for (const [i, state] of ['RUNNING', 'SUCCEEDED'].entries()) {
    const c = convertDshObservation({ kind: 'MOCK_EXECUTION', state }, {
      ...ingress,
      association: binding(t1, inst1, 'b12-1-' + i, i + 1),
    });
    assert.ok(validateEnvelope(c.envelope));
    assert.equal(x.bridge.consume(c.envelope, x.source).status, 'APPLIED');
  }
  x.runtime.observe(inst1, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t1.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t1), true);
  assert.equal(x.bridge.receipt(t1.dispatch_id)?.ownership, 'RELEASED');

  const t2 = successor({ dispatch_id: 'dsp-b12-2', quota_required: true, max_cost: 10 });
  const scope2 = JSON.stringify([t2.provider, t2.node, t2.workspace]);
  x.options.quota = { scope: scope2, value: 1, unit: 'slots', source: 'fixture:q', observed_at: 95, expires_at: 200, reliable: true };
  x.options.cost = { scope: scope2, value: 3, unit: 'mock-unit', source: 'fixture:c', observed_at: 95, expires_at: 200, reliable: true };
  x.approve(t2);
  assert.ok(x.core.claim(t2));
  const bytes = Buffer.from('clean-patch-b12');
  trustCandidate(x, t1, t2, bytes);
  const s2 = x.bridge.resume(t2, x.projection(t2), checkpoint(t1, t2, bytes), () => bytes);
  assert.equal(s2.status, 'RUNNING');
  const inst2 = s2.instance_id as string;
  const c2 = convertDshObservation({ kind: 'MOCK_EXECUTION', state: 'SUCCEEDED' }, {
    ...ingress,
    association: binding(t2, inst2, 'b12-2-succ', 1),
  });
  assert.equal(x.bridge.consume(c2.envelope, x.source).status, 'APPLIED');
  x.runtime.observe(inst2, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t2.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t2.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(t2), true);

  const m = x.runtime.metrics();
  assert.equal(m.start_request_count, 2);
  assert.equal(m.created_instance_count, 2);
  assert.equal(m.max_concurrent_instances, 1);
  assert.equal(x.bridge.receipt(t2.dispatch_id)?.conflict, false);
  assert.equal(x.bridge.receipt(t2.dispatch_id)?.ownership, 'RELEASED');

  cases.B12 = {
    status: 'PASS',
    defect_reproduced: false,
    attempt1_ownership: x.bridge.receipt(t1.dispatch_id)?.ownership,
    attempt2_ownership: x.bridge.receipt(t2.dispatch_id)?.ownership,
    attempt2_conflict: x.bridge.receipt(t2.dispatch_id)?.conflict,
    metrics: m,
  };
});
