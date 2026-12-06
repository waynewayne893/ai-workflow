import test from 'node:test';
import assert from 'node:assert/strict';
import { writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { digest, globalKey } from '../repo-candidate/experiments/wf5-bridge-b2/src/model.ts';
import type { Task } from '../repo-candidate/experiments/wf5-bridge-b2/src/model.ts';
import { INTERFACE_VERSION, normalize, OPERATIONS } from '../repo-candidate/experiments/wf5-bridge-b2/src/capabilities.ts';
import { checkpoint, descriptor, fixture, nativeEvent, stopped, successor, task } from '../repo-candidate/experiments/wf5-bridge-b2/test/fixtures.ts';

type Fixture = ReturnType<typeof fixture>;

const origBytes = Buffer.from('synthetic candidate patch');
const tamperedBytes = Buffer.from('TAMPERED_MALICIOUS_CANDIDATE_PATCH');

const observations: Record<string, unknown> = {};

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

const finish = (x: Fixture, t: Task, id: string) => {
  x.runtime.observe(id, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
};

function prepHandoff(firstOverrides: Partial<Task> = {}, nextOverrides: Partial<Task> = {}) {
  const x = fixture();
  const first = task(firstOverrides);
  claim(x, first);
  const firstInstance = doStart(x, first);
  finish(x, first, firstInstance);
  assert.equal(x.release(first), true);
  const next = successor(nextOverrides);
  claim(x, next);
  return { x, first, firstInstance, next };
}

test('BR-REV-F01 control: tampered bytes with original candidate_digest fails with CHECKPOINT_HASH', () => {
  const { x, first, next } = prepHandoff();
  const cp = checkpoint(first, next, origBytes);
  const res = x.bridge.resume(next, x.projection(next), cp, () => tamperedBytes);
  const m = x.bridge.metrics();
  const receiptNext = x.bridge.receipt(next.dispatch_id);
  const entries = x.bridge.journal.read().entries.filter(e => e.dispatch_id === next.dispatch_id);

  assert.equal(res.status, 'CHECKPOINT_HASH');
  assert.equal(receiptNext, null);
  assert.equal(m.start_request_count, 1);
  assert.equal(m.created_instance_count, 1);

  observations['F01_control'] = {
    resume_result: res,
    next_intent_persisted: receiptNext !== null,
    metrics: m,
    next_journal_entries: entries,
  };
});

test('BR-REV-F01 counterexample: paired tampering of artifact bytes AND self-declared candidate_digest bypasses verifyCheckpoint', () => {
  const { x, first, next } = prepHandoff();
  const legitimateCp = checkpoint(first, next, origBytes);
  // Attacker/compromised transport replaces BOTH artifact bytes and checkpoint's self-reported candidate_digest.
  const tamperedCp = { ...legitimateCp, candidate_digest: digest(tamperedBytes) };

  const res = x.bridge.resume(next, x.projection(next), tamperedCp, () => tamperedBytes);
  const m = x.bridge.metrics();
  const receiptNext = x.bridge.receipt(next.dispatch_id);
  const cpEntry = x.bridge.journal.read().entries.find(
    e => e.type === 'CHECKPOINT_VERIFICATION' && e.dispatch_id === next.dispatch_id,
  );

  observations['F01_paired_tamper'] = {
    legitimate_digest: legitimateCp.candidate_digest,
    tampered_digest: tamperedCp.candidate_digest,
    resume_result: res,
    checkpoint_verification_entry: cpEntry,
    next_intent_persisted: receiptNext !== null,
    next_instance_id: receiptNext?.instance_id ?? null,
    metrics: m,
    reproduced_bypass: res.status === 'RUNNING' && receiptNext !== null && m.created_instance_count === 2,
  };

  assert.equal(res.status, 'RUNNING');
  assert.ok(receiptNext?.instance_id);
  assert.equal(m.created_instance_count, 2);
});

test('BR-REV-F01 counterexample with fixed candidate_commit_sha and swapped artifact_ref still bypasses verification', () => {
  const fixedCandidateSha = 'a'.repeat(40);
  const { x, first, next } = prepHandoff(
    { candidate_commit_sha: fixedCandidateSha },
    { candidate_commit_sha: fixedCandidateSha },
  );
  const cp = {
    ...checkpoint(first, next, tamperedBytes),
    artifact_ref: 'fixture:untrusted-swapped-artifact',
  };

  const res = x.bridge.resume(next, x.projection(next), cp, () => tamperedBytes);
  const m = x.bridge.metrics();
  const receiptNext = x.bridge.receipt(next.dispatch_id);

  observations['F01_fixed_candidate_sha_and_swapped_ref'] = {
    first_candidate_commit_sha: first.candidate_commit_sha,
    next_candidate_commit_sha: next.candidate_commit_sha,
    swapped_artifact_ref: cp.artifact_ref,
    resume_result: res,
    next_intent_persisted: receiptNext !== null,
    next_instance_id: receiptNext?.instance_id ?? null,
    metrics: m,
    reproduced_bypass: res.status === 'RUNNING' && receiptNext !== null && m.created_instance_count === 2,
  };

  assert.equal(res.status, 'RUNNING');
  assert.equal(m.created_instance_count, 2);
});

test('BR-REV-F02: UNKNOWN, old-Attempt, unrelated, and current-binding CONFLICT events with concurrent second task isolation', () => {
  const x = fixture();
  const t1 = task({ logical_task_id: 'task-one', dispatch_id: 'dispatch-t1-a1', issue_ref: 'fixture/repo#201', authorization_ref: 'auth-t1-a1' });
  const t2 = task({ logical_task_id: 'task-two', dispatch_id: 'dispatch-t2-a1', issue_ref: 'fixture/repo#202', authorization_ref: 'auth-t2-a1' });

  claim(x, t1);
  claim(x, t2);
  const id1 = doStart(x, t1);
  const id2 = doStart(x, t2);

  // Case A: Ordinary UNKNOWN event on active t1
  const evtUnknown = nativeEvent(t1, id1, {
    native_event_id: 'evt-unknown-1',
    native_sequence: 1,
    identity_correlation: 'UNKNOWN',
    evidence_refs: ['adapter:unknown-corr'],
  });
  const resUnknown = x.bridge.consume(evtUnknown);

  // Case C: Untrusted / unrelated CONFLICT events (null binding, nonexistent dispatch, wrong epoch/instance)
  const evtNullBinding = nativeEvent(t1, id1, {
    native_event_id: 'evt-conflict-null-binding',
    native_sequence: 2,
    identity_correlation: 'CONFLICT',
    binding: null,
    evidence_refs: ['adapter:untrusted-null'],
  });
  const resNullBinding = x.bridge.consume(evtNullBinding);

  const evtUnknownDispatch = nativeEvent(t1, id1, {
    native_event_id: 'evt-conflict-nonexistent-dispatch',
    native_sequence: 3,
    identity_correlation: 'CONFLICT',
    binding: {
      project_id: t1.project_id,
      logical_task_id: t1.logical_task_id,
      stage: t1.stage,
      attempt: t1.attempt,
      ownership_version: t1.owner_version,
      dispatch_id: 'dispatch-does-not-exist',
    },
    evidence_refs: ['adapter:untrusted-dispatch'],
  });
  const resUnknownDispatch = x.bridge.consume(evtUnknownDispatch);

  const evtWrongInstance = nativeEvent(t1, 'instance-999', {
    native_event_id: 'evt-conflict-wrong-instance',
    native_sequence: 4,
    runtime_epoch: 'epoch-999',
    identity_correlation: 'CONFLICT',
    evidence_refs: ['adapter:untrusted-instance'],
  });
  const resWrongInstance = x.bridge.consume(evtWrongInstance);

  // Case D: Current-binding CONFLICT event from adapter envelope targeting active t1
  const evtCurrentConflict = nativeEvent(t1, id1, {
    native_event_id: 'evt-current-binding-conflict',
    native_sequence: 5,
    runtime_epoch: 'epoch-1',
    semantics: 'RUNNING',
    identity_correlation: 'CONFLICT',
    evidence_refs: ['adapter:trusted-identity-conflict-evidence'],
  });
  const resCurrentConflict = x.bridge.consume(evtCurrentConflict);

  const journalAfterConflict = x.bridge.journal.read();
  const preservedRawConflictEvent = journalAfterConflict.events.find(
    e => e.event.native_event_id === 'evt-current-binding-conflict',
  );
  const conflictEntriesAfterD = journalAfterConflict.entries.filter(e => e.type === 'CONFLICT');
  const t1ReceiptAfterD = x.bridge.receipt(t1.dispatch_id)!;

  // Attempt to release t1 and launch successor t1_next despite current-binding identity CONFLICT
  finish(x, t1, id1);
  const t1ReleasedAfterConflict = x.release(t1);
  const t1Next = successor({
    logical_task_id: 'task-one',
    dispatch_id: 'dispatch-t1-a2',
    issue_ref: 'fixture/repo#201',
    authorization_ref: 'auth-t1-a2',
  });
  x.approve(t1Next);
  const t1NextClaim = x.core.claim(t1Next);
  const t1NextResume = x.bridge.resume(t1Next, x.projection(t1Next), checkpoint(t1, t1Next, origBytes), () => origBytes);

  // Case B: Old Attempt (t1 attempt 1) events arriving while attempt 2 is active
  const evtOldMatched = nativeEvent(t1, id1, {
    native_event_id: 'evt-old-attempt-matched',
    native_sequence: 6,
    semantics: 'FAILED',
    identity_correlation: 'MATCHED',
    evidence_refs: ['adapter:late-old-attempt'],
  });
  const resOldMatched = x.bridge.consume(evtOldMatched);

  const evtOldConflict = nativeEvent(t1, id1, {
    native_event_id: 'evt-old-attempt-conflict',
    native_sequence: 7,
    semantics: 'FAILED',
    identity_correlation: 'CONFLICT',
    evidence_refs: ['adapter:late-old-attempt-conflict'],
  });
  const resOldConflict = x.bridge.consume(evtOldConflict);

  // Check unrelated t2 remains completely clean and unaffected
  const t2Receipt = x.bridge.receipt(t2.dispatch_id)!;
  finish(x, t2, id2);
  const t2Released = x.release(t2);

  observations['F02_identity_conflict'] = {
    case_A_unknown_disposition: resUnknown.status,
    case_C_null_binding_disposition: resNullBinding.status,
    case_C_unknown_dispatch_disposition: resUnknownDispatch.status,
    case_C_wrong_instance_disposition: resWrongInstance.status,
    case_D_current_binding_conflict_disposition: resCurrentConflict.status,
    case_D_raw_event_preserved: Boolean(preservedRawConflictEvent),
    case_D_preserved_disposition: preservedRawConflictEvent?.disposition ?? null,
    case_D_preserved_evidence_refs: preservedRawConflictEvent?.event.evidence_refs ?? [],
    case_D_journal_conflict_entries_count: conflictEntriesAfterD.length,
    case_D_t1_receipt_conflict_flag: t1ReceiptAfterD.conflict,
    case_D_t1_release_succeeded_despite_conflict: t1ReleasedAfterConflict,
    case_D_t1_successor_claimed: Boolean(t1NextClaim),
    case_D_t1_successor_resume_result: t1NextResume,
    case_B_old_attempt_matched_disposition: resOldMatched.status,
    case_B_old_attempt_conflict_disposition: resOldConflict.status,
    t1_attempt2_execution_after_old_events: x.bridge.receipt(t1Next.dispatch_id)?.execution,
    unrelated_t2_conflict_flag: t2Receipt.conflict,
    unrelated_t2_execution: t2Receipt.execution,
    unrelated_t2_released_cleanly: t2Released,
  };

  assert.equal(resUnknown.status, 'HISTORY_UNCORRELATED');
  assert.equal(resNullBinding.status, 'HISTORY_UNCORRELATED');
  assert.equal(resUnknownDispatch.status, 'HISTORY_UNCORRELATED');
  assert.equal(resWrongInstance.status, 'HISTORY_UNCORRELATED');
  assert.equal(resOldMatched.status, 'HISTORY_STALE');
  assert.equal(resOldConflict.status, 'HISTORY_UNCORRELATED');
  assert.equal(t2Receipt.conflict, false);
  assert.equal(t2Released, true);
  // Documented defect behavior:
  assert.equal(resCurrentConflict.status, 'HISTORY_UNCORRELATED');
  assert.equal(t1ReceiptAfterD.conflict, false);
  assert.equal(t1ReleasedAfterConflict, true);
  assert.equal(t1NextResume.status, 'RUNNING');
});

for (const [label, mutation, expectedBlocked] of [
  ['F03_revoke_RESUME_only', { actions: ['START', 'REPLAY', 'RELEASE', 'CHECKPOINT', 'CANCEL'] }, false],
  ['F03_revoke_CHECKPOINT_only', { actions: ['START', 'REPLAY', 'RELEASE', 'RESUME', 'CANCEL'] }, false],
  ['F03_revoke_RESUME_and_CHECKPOINT', { actions: ['START'] }, false],
  ['F03_control_revoke_START', { actions: ['REPLAY', 'RELEASE', 'RESUME', 'CHECKPOINT', 'CANCEL'] }, true],
  ['F03_control_revoked_true', { revoked: true }, true],
] as const) {
  test(`BR-REV-F03: ${label} during checkpoint reader`, () => {
    const { x, first, next } = prepHandoff();
    const cp = checkpoint(first, next, origBytes);

    let mutatedDuringRead = false;
    const res = x.bridge.resume(next, x.projection(next), cp, () => {
      x.approve(next, {
        ...('actions' in mutation ? { actions: [...mutation.actions] } : {}),
        ...('revoked' in mutation ? { revoked: mutation.revoked } : {}),
      });
      mutatedDuringRead = true;
      return origBytes;
    });

    const m = x.bridge.metrics();
    const receiptNext = x.bridge.receipt(next.dispatch_id);
    const allBlocked = x.bridge.journal.read().entries.filter(e => e.type === 'BLOCKED');

    observations[label] = {
      mutated_during_reader: mutatedDuringRead,
      mutation,
      resume_result: res,
      next_intent_persisted: receiptNext !== null,
      next_instance_id: receiptNext?.instance_id ?? null,
      metrics: m,
      all_blocked_entries: allBlocked,
    };

    if (expectedBlocked) {
      assert.equal(res.status, 'AUTHORIZATION_OR_DEPENDENCY');
      assert.equal(receiptNext, null);
      assert.equal(m.start_request_count, 1);
      assert.equal(m.created_instance_count, 1);
      assert.equal(allBlocked.length, 1);
    } else {
      assert.equal(res.status, 'RUNNING');
      assert.ok(receiptNext?.instance_id);
      assert.equal(m.start_request_count, 2);
      assert.equal(m.created_instance_count, 2);
      assert.equal(m.side_effect_count, 2);
      assert.equal(allBlocked.length, 0);
    }
  });
}

test('V06 runtime probes: schema-valid inputs vs normalize() and consume() runtime behavior', () => {
  // 1. field_sources: [] passes capability schema (minItems missing) but fails runtime normalize()
  const dEmptyFieldSources = descriptor();
  dEmptyFieldSources.operations.start.field_sources = [];
  const normEmptyFs = normalize(dEmptyFieldSources).find(r => r.operation === 'start')!;

  // 2. whitespace-only string passes both schema minLength: 1 and runtime nonempty()
  const dWhitespace = descriptor();
  dWhitespace.provider_id = '   ';
  const normWhitespace = normalize(dWhitespace).find(r => r.operation === 'start')!;

  // 3. event with evidence_refs: [] passes event schema (minItems missing) but is rejected by eventUsable()
  const x = fixture();
  const t = task();
  claim(x, t);
  const inst = doStart(x, t);

  const evtEmptyEvidence = nativeEvent(t, inst, { native_event_id: 'evt-empty-ev', evidence_refs: [] });
  const resEmptyEvidence = x.bridge.consume(evtEmptyEvidence);

  // 4. event with vendor native_event_id containing '@' or space passes schema minLength: 1 but fails id() regex in eventUsable()
  const evtAtId = nativeEvent(t, inst, { native_event_id: 'vendor@evt 1', evidence_refs: ['fixture:ev'] });
  const resAtId = x.bridge.consume(evtAtId);

  // 5. event with native_event_id > 128 chars passes schema minLength: 1 but fails id() {1,128} limit
  const evtLongId = nativeEvent(t, inst, { native_event_id: 'e'.repeat(129), evidence_refs: ['fixture:ev'] });
  const resLongId = x.bridge.consume(evtLongId);

  observations['V06_runtime_probes'] = {
    capability_empty_field_sources_normalized: normEmptyFs,
    capability_whitespace_provider_normalized: normWhitespace,
    event_empty_evidence_refs_consume: resEmptyEvidence,
    event_vendor_at_space_id_consume: resAtId,
    event_129_char_id_consume: resLongId,
    operations_count: OPERATIONS.length,
    interface_version: INTERFACE_VERSION,
  };

  assert.equal(normEmptyFs.admission, 'BLOCKED');
  assert.deepEqual(normEmptyFs.limits, ['INVALID_DESCRIPTOR']);
  assert.equal(normWhitespace.support, 'NATIVE');
  assert.equal(resEmptyEvidence.status, 'HISTORY_UNCORRELATED');
  assert.equal(resAtId.status, 'HISTORY_UNCORRELATED');
  assert.equal(resLongId.status, 'HISTORY_UNCORRELATED');
});

test.after(() => {
  const outPath = process.env.COUNTEREXAMPLE_EVIDENCE_PATH;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(observations, null, 2) + '\n', 'utf8');
  }
});
