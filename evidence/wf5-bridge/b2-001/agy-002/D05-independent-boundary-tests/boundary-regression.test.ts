import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { attemptKey, digest, globalKey } from '../repo-fix01/experiments/wf5-bridge-b2/src/model.ts';
import type { Task } from '../repo-fix01/experiments/wf5-bridge-b2/src/model.ts';
import { EventSources } from '../repo-fix01/experiments/wf5-bridge-b2/src/events.ts';
import type { NativeEvent } from '../repo-fix01/experiments/wf5-bridge-b2/src/events.ts';
import { validateDescriptor, validateEnvelope, validateFixture } from '../repo-fix01/experiments/wf5-bridge-b2/src/interfaces.ts';
import { INPUT_SHA, INTERFACE_VERSION, normalize } from '../repo-fix01/experiments/wf5-bridge-b2/src/capabilities.ts';
import { MockRuntimeAdapter } from '../repo-fix01/experiments/wf5-bridge-b2/src/runtime.ts';
import {
  checkpoint,
  descriptor,
  fixture,
  idem,
  nativeEvent,
  stopped,
  successor,
  task,
  trustCandidate,
} from '../repo-fix01/experiments/wf5-bridge-b2/test/fixtures.ts';

type Fixture = ReturnType<typeof fixture>;

const origBytes = Buffer.from('synthetic candidate patch');
const tamperedBytes = Buffer.from('TAMPERED_MALICIOUS_CANDIDATE_PATCH');
const allActions = ['START', 'REPLAY', 'RELEASE', 'RESUME', 'CHECKPOINT', 'CANCEL'] as const;

const evidence: Record<string, unknown> = {};

const claim = (x: Fixture, t: Task) => {
  x.approve(t);
  assert.ok(x.core.claim(t));
};

const doStart = (x: Fixture, t: Task) => {
  const r = x.start(t);
  assert.equal(r.status, 'RUNNING');
  assert.ok(r.instance_id);
  return r.instance_id;
};

const finish = (x: Fixture, t: Task, id: string, expectedReconcile = 'MATCHED') => {
  x.runtime.observe(id, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, expectedReconcile);
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
};

function prepHandoff(
  firstOverrides: Partial<Task> = {},
  nextOverrides: Partial<Task> = {},
  registerTrust = true,
) {
  const x = fixture();
  const first = task(firstOverrides);
  claim(x, first);
  const firstInstance = doStart(x, first);
  finish(x, first, firstInstance);
  assert.equal(x.release(first), true);
  const next = successor(nextOverrides);
  claim(x, next);
  if (registerTrust) trustCandidate(x, first, next, origBytes);
  return { x, first, firstInstance, next };
}

// =========================================================================
// F01 — Checkpoint Trust Binding (Negative Adversarial + Positive Controls)
// =========================================================================

test('F01-neg-1: AGY-001 paired tamper of bytes + candidate_digest + candidate_patch_sha256 is rejected without reader call', () => {
  const { x, first, next } = prepHandoff();
  const cp = checkpoint(first, next, origBytes);
  const tamperedCp = {
    ...cp,
    candidate_digest: digest(tamperedBytes),
    candidate_patch_sha256: digest(tamperedBytes),
  };
  let readerCalled = 0;
  const res = x.bridge.resume(next, x.projection(next), tamperedCp, () => {
    readerCalled++;
    return tamperedBytes;
  });

  assert.equal(res.status, 'CHECKPOINT_BINDING');
  assert.equal(readerCalled, 0);
  assert.equal(x.bridge.find(next.dispatch_id), null);
  assert.equal(x.bridge.metrics().created_instance_count, 1);

  evidence['F01_paired_tamper'] = {
    resume_result: res,
    reader_called: readerCalled,
    next_intent_persisted: false,
    metrics: x.bridge.metrics(),
  };
});

test('F01-neg-2: fixed candidate_commit_sha with swapped artifact_ref and tampered digest is rejected without reader call', () => {
  const sha40 = 'a'.repeat(40);
  const { x, first, next } = prepHandoff({ candidate_commit_sha: sha40 }, { candidate_commit_sha: sha40 });
  const cp = {
    ...checkpoint(first, next, tamperedBytes),
    artifact_ref: 'fixture:untrusted-swapped-artifact',
  };
  let readerCalled = 0;
  const res = x.bridge.resume(next, x.projection(next), cp, () => {
    readerCalled++;
    return tamperedBytes;
  });

  assert.equal(res.status, 'CHECKPOINT_BINDING');
  assert.equal(readerCalled, 0);
  assert.equal(x.bridge.find(next.dispatch_id), null);
  assert.equal(x.bridge.metrics().created_instance_count, 1);

  evidence['F01_fixed_commit_swapped_ref'] = {
    resume_result: res,
    reader_called: readerCalled,
    metrics: x.bridge.metrics(),
  };
});

test('F01-neg-3: missing trusted candidate, throwing lookup, corrupt trusted binding, and bad remaining_criteria fail closed', () => {
  // Missing trust + self-declared verified flag
  const hMissing = prepHandoff({}, {}, false);
  let reads = 0;
  const resMissing = hMissing.x.bridge.resume(
    hMissing.next,
    hMissing.x.projection(hMissing.next),
    { ...checkpoint(hMissing.first, hMissing.next, origBytes), verified: true } as ReturnType<typeof checkpoint>,
    () => { reads++; return origBytes; },
  );
  assert.equal(resMissing.status, 'CHECKPOINT_TRUST_MISSING');
  assert.equal(reads, 0);

  // Throwing trustedCandidate provider
  const hThrow = prepHandoff();
  hThrow.x.bridge.controls.trustedCandidate = () => { throw new Error('REGISTRY_DOWN'); };
  const resThrow = hThrow.x.bridge.resume(
    hThrow.next,
    hThrow.x.projection(hThrow.next),
    checkpoint(hThrow.first, hThrow.next, origBytes),
    () => { reads++; return origBytes; },
  );
  assert.equal(resThrow.status, 'CHECKPOINT_TRUST_UNAVAILABLE');
  assert.equal(reads, 0);

  // Corrupt trusted record: candidate_commit_sha=null yet candidate_patch_sha256 !== candidate_digest
  const hCorrupt1 = prepHandoff({}, {}, false);
  hCorrupt1.x.candidates.register({
    global_key: globalKey(hCorrupt1.first),
    source_attempt: attemptKey(hCorrupt1.first),
    source_dispatch: hCorrupt1.first.dispatch_id,
    input_sha: hCorrupt1.first.input_sha,
    candidate_commit_sha: null,
    candidate_patch_sha256: digest(tamperedBytes),
    candidate_digest: digest(origBytes),
    artifact_ref: 'fixture:patch',
    recipient: hCorrupt1.next.node,
    workspace: hCorrupt1.next.workspace,
    access_scope: 'ENGINEERING_READ',
    authorization_ref: hCorrupt1.next.authorization_ref,
    target_dispatch: hCorrupt1.next.dispatch_id,
    trust_ref: 'fixture:corrupt-1',
  });
  const resCorrupt1 = hCorrupt1.x.bridge.resume(
    hCorrupt1.next,
    hCorrupt1.x.projection(hCorrupt1.next),
    checkpoint(hCorrupt1.first, hCorrupt1.next, origBytes),
    () => { reads++; return origBytes; },
  );
  assert.equal(resCorrupt1.status, 'CHECKPOINT_TRUST_BINDING');

  // Corrupt trusted record: non-null candidate_commit_sha yet non-null candidate_patch_sha256
  const sha40 = 'b'.repeat(40);
  const hCorrupt2 = prepHandoff({ candidate_commit_sha: sha40 }, { candidate_commit_sha: sha40 }, false);
  hCorrupt2.x.candidates.register({
    global_key: globalKey(hCorrupt2.first),
    source_attempt: attemptKey(hCorrupt2.first),
    source_dispatch: hCorrupt2.first.dispatch_id,
    input_sha: hCorrupt2.first.input_sha,
    candidate_commit_sha: sha40,
    candidate_patch_sha256: digest(origBytes),
    candidate_digest: digest(origBytes),
    artifact_ref: 'fixture:patch',
    recipient: hCorrupt2.next.node,
    workspace: hCorrupt2.next.workspace,
    access_scope: 'ENGINEERING_READ',
    authorization_ref: hCorrupt2.next.authorization_ref,
    target_dispatch: hCorrupt2.next.dispatch_id,
    trust_ref: 'fixture:corrupt-2',
  });
  const resCorrupt2 = hCorrupt2.x.bridge.resume(
    hCorrupt2.next,
    hCorrupt2.x.projection(hCorrupt2.next),
    checkpoint(hCorrupt2.first, hCorrupt2.next, origBytes),
    () => { reads++; return origBytes; },
  );
  assert.equal(resCorrupt2.status, 'CHECKPOINT_TRUST_BINDING');

  // Invalid remaining_criteria identifier
  const hBadCrit = prepHandoff();
  const badCp = { ...checkpoint(hBadCrit.first, hBadCrit.next, origBytes), remaining_criteria: ['invalid space'] };
  const resBadCrit = hBadCrit.x.bridge.resume(
    hBadCrit.next,
    hBadCrit.x.projection(hBadCrit.next),
    badCp,
    () => { reads++; return origBytes; },
  );
  assert.equal(resBadCrit.status, 'CHECKPOINT_BINDING');
  assert.equal(reads, 0);

  evidence['F01_edge_boundaries'] = {
    missing_trust: resMissing.status,
    throwing_trust: resThrow.status,
    corrupt_null_commit_patch_mismatch: resCorrupt1.status,
    corrupt_commit_with_patch_hash: resCorrupt2.status,
    invalid_remaining_criteria: resBadCrit.status,
    total_reader_calls: reads,
  };
});

test('F01-pos: legitimate patch-only AND fixed-commit handoffs (including reopen) succeed and bind trust_ref', () => {
  // Patch-only handoff after reopen
  const hPatch = prepHandoff();
  const reopened = hPatch.x.reopen();
  const cpPatch = checkpoint(hPatch.first, hPatch.next, origBytes);
  const resPatch = reopened.resume(hPatch.next, hPatch.x.projection(hPatch.next), cpPatch, () => origBytes);
  assert.equal(resPatch.status, 'RUNNING');
  assert.ok(resPatch.instance_id);

  // Fixed candidate_commit_sha handoff
  const sha40 = 'c'.repeat(40);
  const hCommit = prepHandoff({ candidate_commit_sha: sha40 }, { candidate_commit_sha: sha40 });
  const cpCommit = checkpoint(hCommit.first, hCommit.next, origBytes);
  const resCommit = hCommit.x.bridge.resume(hCommit.next, hCommit.x.projection(hCommit.next), cpCommit, () => origBytes);
  assert.equal(resCommit.status, 'RUNNING');
  assert.ok(resCommit.instance_id);

  const cpEntry = hCommit.x.bridge.journal.read().entries.find(
    e => e.type === 'CHECKPOINT_VERIFICATION' && e.dispatch_id === hCommit.next.dispatch_id,
  );
  assert.equal((cpEntry?.detail as { trust_ref?: string; status?: string })?.trust_ref, 'fixture:trusted-candidate');
  assert.equal((cpEntry?.detail as { status?: string })?.status, 'VERIFIED');

  evidence['F01_positive_handoffs'] = {
    patch_reopen_result: resPatch,
    fixed_commit_result: resCommit,
    trust_ref_recorded: (cpEntry?.detail as { trust_ref?: string })?.trust_ref,
  };
});

// =========================================================================
// F02 — Trusted Identity Conflict & Source Authentication
// =========================================================================

test('F02-neg-and-pos: trusted current conflict blocks release/takeover; spoofed/cross-project/stale sources rejected; unrelated task and normal execution succeed', () => {
  const x = fixture();
  const t1 = task({ logical_task_id: 'task-one', dispatch_id: 'dispatch-t1-a1', issue_ref: 'fixture/repo#201', authorization_ref: 'auth-t1-a1' });
  const t2 = task({ logical_task_id: 'task-two', dispatch_id: 'dispatch-t2-a1', issue_ref: 'fixture/repo#202', authorization_ref: 'auth-t2-a1' });

  claim(x, t1);
  claim(x, t2);
  const id1 = doStart(x, t1);
  const id2 = doStart(x, t2);

  // Register separate handles for cross-project / cross-provider spoofing probes
  const otherProjHandle = x.bridge.controls.eventSources.register
    ? null
    : null;
  const sources = new EventSources();
  const wrongProjSource = sources.register({
    kind: 'SYNTHETIC',
    source_ref: 'fixture:event-ingress',
    project_id: 'other-project',
    provider: t1.provider,
    runtime_version: MockRuntimeAdapter.version,
  });
  // Actually register on x's EventSources instance!
  const crossProjOnX = (x.bridge.controls.eventSources as EventSources).register({
    kind: 'SYNTHETIC',
    source_ref: 'fixture:event-ingress',
    project_id: 'other-project',
    provider: t1.provider,
    runtime_version: MockRuntimeAdapter.version,
  });
  const crossProvOnX = (x.bridge.controls.eventSources as EventSources).register({
    kind: 'SYNTHETIC',
    source_ref: 'fixture:event-ingress',
    project_id: t1.project_id,
    provider: 'other-provider',
    runtime_version: MockRuntimeAdapter.version,
  });
  assert.ok(wrongProjSource);
  assert.equal(otherProjHandle, null);

  const conflictEvt = nativeEvent(t1, id1, {
    native_event_id: 'evt-conflict-current',
    native_sequence: null,
    identity_correlation: 'CONFLICT',
    evidence_refs: ['adapter:trusted-conflict'],
  });

  // 1. Unverified / spoofed / cross-project / cross-provider / null runtime_version must be rejected
  assert.equal(x.bridge.consume(conflictEvt, null).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume(conflictEvt, { ...x.source }).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume(conflictEvt, crossProjOnX).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume(conflictEvt, crossProvOnX).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.consume({ ...conflictEvt, runtime_version: null }, x.source).status, 'HISTORY_UNVERIFIED_SOURCE');
  assert.equal(x.bridge.receipt(t1.dispatch_id)?.conflict, false);

  // 2. Trusted stop_observation claiming all 6 scopes STOPPED must NOT grant STOP_CONFIRMED
  const fakeStopEvt = nativeEvent(t1, id1, {
    native_event_id: 'evt-stop-claim',
    native_sequence: 2,
    stop_observation: { scopes: { ...stopped }, evidence_refs: ['adapter:claimed-stop'] },
  });
  assert.equal(x.bridge.consume(fakeStopEvt, x.source).status, 'APPLIED');
  assert.equal(x.bridge.receipt(t1.dispatch_id)?.stop_observation, 'NOT_REQUESTED');
  assert.equal(x.bridge.verify_stop(t1.dispatch_id).status, 'STOP_UNKNOWN');

  // 3. Trusted current-binding CONFLICT triggers TRUSTED_IDENTITY_CONFLICT & blocks release/takeover
  const resTrustedConflict = x.bridge.consume(conflictEvt, x.source);
  assert.equal(resTrustedConflict.status, 'TRUSTED_IDENTITY_CONFLICT');
  assert.equal(x.bridge.receipt(t1.dispatch_id)?.conflict, true);
  assert.ok(x.bridge.journal.read().entries.some(e => e.type === 'CONFLICT' && e.dispatch_id === t1.dispatch_id));

  finish(x, t1, id1, 'RECONCILIATION_CONFLICT');
  assert.equal(x.release(t1), false);
  assert.equal(x.core.claim(successor()), null);
  assert.equal(x.bridge.replay(t1, x.projection(t1), null).status, 'REPLAY_BINDING_OR_STATE');

  // 4. Concurrent unrelated t2 remains unpolluted, advances via trusted consume(), releases, and resumes normally
  assert.equal(x.bridge.receipt(t2.dispatch_id)?.conflict, false);
  const t2SuccessEvt = nativeEvent(t2, id2, {
    native_event_id: 'evt-t2-succeeded',
    native_sequence: 2,
    semantics: 'SUCCEEDED',
  });
  assert.equal(x.bridge.consume(t2SuccessEvt, x.source).status, 'APPLIED');
  assert.equal(x.bridge.receipt(t2.dispatch_id)?.execution, 'SUCCEEDED');
  finish(x, t2, id2);
  assert.equal(x.release(t2), true);

  const t2Next = successor({
    logical_task_id: 'task-two',
    dispatch_id: 'dispatch-t2-a2',
    issue_ref: 'fixture/repo#202',
    authorization_ref: 'auth-t2-a2',
  });
  x.approve(t2Next);
  assert.ok(x.core.claim(t2Next));
  trustCandidate(x, t2, t2Next, origBytes);
  const t2Resume = x.bridge.resume(t2Next, x.projection(t2Next), checkpoint(t2, t2Next, origBytes), () => origBytes);
  assert.equal(t2Resume.status, 'RUNNING');

  // 5. Old attempt conflict on t2 Attempt 1 must stay HISTORY_STALE and not pollute t2 Attempt 2
  const resOldT2Conflict = x.bridge.consume(
    nativeEvent(t2, id2, { native_event_id: 'evt-t2-old-conflict', identity_correlation: 'CONFLICT' }),
    x.source,
  );
  assert.equal(resOldT2Conflict.status, 'HISTORY_STALE');
  assert.equal(x.bridge.receipt(t2Next.dispatch_id)?.conflict, false);

  evidence['F02_boundaries'] = {
    trusted_conflict_status: resTrustedConflict.status,
    t1_conflict_flag: x.bridge.receipt(t1.dispatch_id)?.conflict,
    t1_release_blocked: true,
    t2_resume_status: t2Resume.status,
    t2_old_attempt_conflict: resOldT2Conflict.status,
    t2_attempt2_conflict_flag: x.bridge.receipt(t2Next.dispatch_id)?.conflict,
  };
});

// =========================================================================
// F03 — Authorization Revocation Across Resume Boundaries & Replay Anti-Evasion
// =========================================================================

test('F03-neg-and-pos: revoking RESUME/CHECKPOINT/START across all 3 boundaries blocks launch with dispatch-bound audit; replay cannot evade even without entry_path', () => {
  const results: Record<string, unknown> = {};

  // Test throwing authorization() inside reader()
  const hAuthThrow = prepHandoff();
  const origAuthFn = hAuthThrow.x.bridge.controls.authorization;
  let throwOnCall = false;
  hAuthThrow.x.bridge.controls.authorization = (ref: string) => {
    if (throwOnCall) throw new Error('AUTH_SERVICE_TIMEOUT');
    return origAuthFn(ref);
  };
  const resAuthThrow = hAuthThrow.x.bridge.resume(
    hAuthThrow.next,
    hAuthThrow.x.projection(hAuthThrow.next),
    checkpoint(hAuthThrow.first, hAuthThrow.next, origBytes),
    () => { throwOnCall = true; return origBytes; },
  );
  assert.equal(resAuthThrow.status, 'AUTHORIZATION_CONTEXT_UNAVAILABLE');
  assert.equal(hAuthThrow.x.bridge.find(hAuthThrow.next.dispatch_id), null);
  results['auth_throw_inside_reader'] = resAuthThrow.status;

  // Test revoking each action after INTENT_DURABLE and verifying replay() blocks evasion even when legacy intent lacks entry_path
  for (const revokedAction of ['RESUME', 'CHECKPOINT', 'START'] as const) {
    const h = prepHandoff();
    const cp = checkpoint(h.first, h.next, origBytes);
    const origUpdate = h.x.bridge.journal.update.bind(h.x.bridge.journal);
    h.x.bridge.journal.update = (change, fault) => {
      origUpdate(change, fault);
      if (h.x.bridge.find(h.next.dispatch_id)) {
        h.x.approve(h.next, { actions: allActions.filter(a => a !== revokedAction) });
      }
    };
    const resResume = h.x.bridge.resume(h.next, h.x.projection(h.next), cp, () => origBytes);
    h.x.bridge.journal.update = origUpdate;

    assert.equal(resResume.status, 'AUTHORIZATION_OR_DEPENDENCY');
    assert.equal(h.x.bridge.metrics().created_instance_count, 1);
    assert.equal(h.x.runtime.sealUnstarted(h.next, true), true);

    // Strip entry_path on disk to simulate legacy persisted Intent and verify replay() still defaults fail-closed to 'RESUME'
    const journalPath = join(h.x.dir, 'journal.json');
    const jObj = JSON.parse(readFileSync(journalPath, 'utf8'));
    for (const row of jObj.intents) {
      if (row.task.dispatch_id === h.next.dispatch_id) delete row.entry_path;
    }
    writeFileSync(journalPath, JSON.stringify(jObj) + '\n', 'utf8');

    const reopened = h.x.reopen();
    const resReplay = reopened.replay(h.next, h.x.projection(h.next), null);
    assert.equal(resReplay.status, 'AUTHORIZATION_OR_DEPENDENCY');
    assert.equal(h.x.bridge.metrics().created_instance_count, 1);

    const boundaries = reopened.journal.read().entries.filter(
      e => e.type === 'AUTHORIZATION_BOUNDARY' && e.dispatch_id === h.next.dispatch_id,
    );
    assert.ok(boundaries.some(b => (b.detail as { phase?: string; action?: string })?.phase === 'BEFORE_RUNTIME_SUBMIT'
      && (b.detail as { action?: string })?.action === revokedAction));
    assert.ok(boundaries.some(b => (b.detail as { phase?: string; action?: string })?.phase === 'BEFORE_REPLAY'
      && (b.detail as { action?: string })?.action === revokedAction));

    results[`revoke_${revokedAction}_post_intent_and_legacy_replay`] = {
      resume_status: resResume.status,
      replay_status: resReplay.status,
      boundaries_logged: boundaries.length,
      created_instances: h.x.bridge.metrics().created_instance_count,
    };
  }

  // Positive control: full permissions intact -> resume succeeds
  const hOk = prepHandoff();
  const resOk = hOk.x.bridge.resume(
    hOk.next,
    hOk.x.projection(hOk.next),
    checkpoint(hOk.first, hOk.next, origBytes),
    () => origBytes,
  );
  assert.equal(resOk.status, 'RUNNING');
  assert.equal(hOk.x.bridge.metrics().created_instance_count, 2);
  results['positive_resume_with_intact_auth'] = resOk;

  evidence['F03_boundaries'] = results;
});

// =========================================================================
// V06 Cross-Engine Parity Probe Helper (Node side for Step 4 comparison)
// =========================================================================

test('Interface v0.2.0-experimental.3 parity probes (Node validators)', () => {
  const d = descriptor();
  const eBase = nativeEvent(task(), 'instance-1');
  const fBase = JSON.parse(
    readFileSync(
      new URL('../repo-fix01/experiments/wf5-bridge-b2/interfaces/example-fixture.json', import.meta.url),
      'utf8',
    ),
  );

  // Check normalize() behavior with blank observation/decision refs and duplicate decisions
  const obsBlankRef = [{
    operation: 'start',
    adapter_id: d.adapter_id,
    adapter_version: d.adapter_version,
    environment: d.environment,
    availability: 'AVAILABLE',
    evidence_ref: '   ',
  }] as const;
  const normBlankObs = normalize(d, obsBlankRef, []).find(r => r.operation === 'start')!;
  assert.equal(normBlankObs.availability, 'UNKNOWN');

  // Check descriptor with v2 version fails closed
  const dV2 = { ...d, interface_version: '0.2.0-experimental.2' };
  assert.equal(validateDescriptor(dV2), false);
  assert.equal(normalize(dV2).every(r => r.admission === 'BLOCKED'), true);

  // Check non-JSON JS values rejected by jsonValue / validateEnvelope
  const cyclic: Record<string, unknown> = {};
  cyclic.self = cyclic;
  assert.equal(validateEnvelope({ ...eBase, raw_status: Number.NaN }), false);
  assert.equal(validateEnvelope({ ...eBase, raw_status: undefined }), false);
  assert.equal(validateEnvelope({ ...eBase, raw_status: cyclic }), false);
  assert.equal(validateEnvelope({ ...eBase, raw_status: Symbol('x') }), false);

  // Check fixture schema vectors
  assert.equal(validateFixture(fBase), true);
  assert.equal(validateFixture({ ...fBase, interface_version: '0.2.0-experimental.2' }), false);

  // Check vendor IDs accepted on native_event_id and rejected on binding.dispatch_id
  assert.equal(validateEnvelope({ ...eBase, native_event_id: 'vendor@evt #1=é\n' }), true);
  assert.equal(validateEnvelope({ ...eBase, native_event_id: 'e'.repeat(200) }), true);
  assert.equal(validateEnvelope({ ...eBase, binding: { ...eBase.binding!, dispatch_id: 'dispatch-1\n' } }), false);
  assert.equal(validateEnvelope({ ...eBase, binding: { ...eBase.binding!, project_id: 'proj 1' } }), false);

  // Check input_sha pinned on all 3
  assert.equal(d.input_sha, INPUT_SHA);
  assert.equal(eBase.input_sha, INPUT_SHA);
  assert.equal(fBase.input_sha, INPUT_SHA);
  assert.equal(INTERFACE_VERSION, '0.2.0-experimental.3');

  evidence['V06_node_parity_probes'] = {
    descriptor_v3_valid: validateDescriptor(d),
    descriptor_v2_rejected: !validateDescriptor(dV2),
    blank_obs_ref_stays_unknown: normBlankObs.availability === 'UNKNOWN',
    non_json_raw_status_rejected: true,
    fixture_example_valid: validateFixture(fBase),
    vendor_special_event_id_accepted: validateEnvelope({ ...eBase, native_event_id: 'vendor@evt #1=é' }),
    binding_newline_rejected: !validateEnvelope({ ...eBase, binding: { ...eBase.binding!, dispatch_id: 'dispatch-1\n' } }),
  };
});

test.after(() => {
  const outPath = process.env.BOUNDARY_EVIDENCE_PATH;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(evidence, null, 2) + '\n', 'utf8');
  }
});
