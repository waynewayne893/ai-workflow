import assert from 'node:assert/strict';
import { existsSync, readFileSync, symlinkSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { after, test } from 'node:test';
import { pathToFileURL } from 'node:url';

const B2_ROOT = process.env.CANDIDATE_B2_ROOT;
if (!B2_ROOT) throw new Error('CANDIDATE_B2_ROOT env var required');

const load = (rel: string) => import(pathToFileURL(join(B2_ROOT, rel)).href);

const { Bridge } = await load('src/bridge.ts');
const { SyntheticCore } = await load('src/core.ts');
const {
  DshCapabilitySources,
  dshDescriptor,
  effectiveDshExecutionEligibility,
  normalizeDshCapabilities,
} = await load('src/dsh/capabilities.ts');
const { convertDshObservation, DshRequestResponses } = await load('src/dsh/events.ts');
const { EventSources } = await load('src/events.ts');
const { globalKey } = await load('src/model.ts');
const { MockRuntimeAdapter } = await load('src/runtime.ts');
const { StateChanged, StateFile } = await load('src/store.ts');
const {
  checkpoint,
  fixture,
  idem,
  nativeEvent,
  setup,
  stopped,
  successor,
  task,
  trustCandidate,
} = await load('test/fixtures.ts');
const { binding, context } = await load('test/dsh/fixtures.ts');

const ingress = context('fixture:event-ingress', 100, ['fixture:agy003'], MockRuntimeAdapter.version);
const sdk = (method: string, phase: string, payload: unknown) => ({ kind: 'SDK', method, phase, payload });

function startDispatch(overrides: Record<string, unknown> = {}, launchFault?: 'response-lost' | 'in-flight' | 'drop-before-runtime') {
  const x = fixture();
  const t = task(overrides);
  x.approve(t);
  assert.ok(x.core.claim(t));
  const res = x.bridge.start(t, x.projection(t), launchFault ? { launch: launchFault } : {});
  return { x, t, res };
}

function makeDshFixture(existing = fixture()) {
  const x = existing;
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
    valid_until: 200,
  };
  const obs = (op: 'start' | 'resume', availability: 'AVAILABLE' | 'UNAVAILABLE' | 'UNKNOWN', ov: Record<string, unknown> = {}) => {
    const row = { ...scopeBase, operation: op, availability, evidence_ref: `fixture:obs-${op}-${ov.observed_at ?? 90}`, ...ov };
    const h = sources.register(observer, 'observation', row, String(row.evidence_ref));
    return sources.issue(h, 'observation', row);
  };
  const dec = (op: 'start' | 'resume', admission: 'ALLOWED' | 'BLOCKED' | 'RESTRICTED', ov: Record<string, unknown> = {}) => {
    const row = { ...scopeBase, operation: op, admission, decision_ref: `fixture:dec-${op}-${admission}-${ov.observed_at ?? 90}-${ov.valid_from ?? 95}`, ...ov };
    const h = sources.register(decider, 'decision', row, String(row.decision_ref));
    return sources.issue(h, 'decision', row);
  };
  const setResources = (target = t) => {
    const scope = JSON.stringify([target.provider, target.node, target.workspace]);
    x.options.quota = { scope, unit: 'slots', source: 'fixture:quota', value: 1, reliable: true, observed_at: 90, expires_at: 300 };
    x.options.cost = { scope, unit: 'mock-unit', source: 'fixture:cost', value: 0.5, reliable: true, observed_at: 90, expires_at: 300 };
  };
  setResources(t);
  x.approve(t);
  const baseline = {
    sources,
    observations: [obs('start', 'AVAILABLE'), obs('resume', 'AVAILABLE')],
    decisions: [dec('start', 'ALLOWED'), dec('resume', 'ALLOWED')],
  };
  x.bridge.controls.dshCapabilities = () => baseline;
  return { x, t, sources, observer, decider, scopeBase, obs, dec, setResources, baseline };
}

const evidence: Record<string, unknown> = {
  schema_version: 1,
  review_id: 'WF5-BR-B2-INTEGRATION-AGY-003',
  candidate_b2_root: B2_ROOT,
  node_version: process.version,
  probes: {} as Record<string, unknown>,
};
const probes = evidence.probes as Record<string, unknown>;

after(() => {
  const outPath = process.env.BOUNDARY_EVIDENCE_OUT;
  if (outPath) {
    writeFileSync(outPath, JSON.stringify(evidence, null, 2) + '\n', 'utf8');
  }
});

test('T01 Section 5 INT-FIX01-F01 pending evidence, generation provenance, and INT-FIX02-F03 RUNNING-while-unstarted bypass', () => {
  // 1-4: R03-A/B before/after seal, reopen, duplicate pending, replay blocked, successor blocked, R03-C in-flight conflict
  const r03a = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't01-r03a' }, 'drop-before-runtime');
    const ev = nativeEvent(t, 'instance-hypothetical', { native_event_id: 'ev-1', native_sequence: 1, semantics: 'FAILED' });
    assert.equal(x.bridge.consume(ev, x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
    assert.equal(x.bridge.consume(ev, x.source).status, 'PENDING_INSTANCE_ASSOCIATION'); // duplicate pending
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const fresh = setup(x.dir, false);
    fresh.approve(t);
    const rec = fresh.bridge.reconcile(t.dispatch_id);
    assert.equal(rec.status, 'PENDING_EVIDENCE_UNRESOLVED');
    assert.equal(fresh.bridge.receipt(t.dispatch_id)?.execution, 'UNKNOWN');
    assert.equal(fresh.release(t), false);
    assert.equal(fresh.bridge.replay(t, fresh.projection(t), null).status, 'REPLAY_EVIDENCE');
    assert.equal(fresh.core.claim(successor({ dispatch_id: 't01-succ' })), null);
    assert.equal(fresh.bridge.start(successor({ dispatch_id: 't01-succ' }), fresh.projection(successor())).status, 'PROJECTION_BINDING');
    assert.equal(fresh.runtime.metrics().created_instance_count, 0);
    assert.equal(fresh.runtime.metrics().side_effect_count, 0);
    return { reconcile: rec.status, released: false, created: 0 };
  })();

  // 5-6: Replay generation provenance: same dispatch/instance/epoch without submission stays pending
  const genAmbig = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't01-gen-ambig' }, 'drop-before-runtime');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const origStart = x.runtime.start.bind(x.runtime);
    x.runtime.start = (taskArg: any, mode: any, _f?: any, auth?: any) => origStart(taskArg, mode, 'response-lost', auth);
    assert.equal(x.bridge.replay(t, x.projection(t), null).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(x.bridge.consume(nativeEvent(t, 'instance-1', { native_event_id: 'ambig-ev', semantics: 'FAILED' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
    x.runtime.observe('instance-1', 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    assert.equal(x.release(t), false);
    assert.equal(x.bridge.journal.read().events[0].disposition, 'PENDING_INSTANCE_ASSOCIATION');
    assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
    return { disposition: x.bridge.journal.read().events[0].disposition, released: false };
  })();

  // 7: Proven old submission / old attempt / old epoch / wrong instance / unrelated task / unverified source do not block
  const nonBlocking = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't01-legit-seal' }, 'drop-before-runtime');
    // Unverified, wrong attempt, wrong epoch, wrong instance, unrelated task
    assert.equal(x.bridge.consume(nativeEvent(t, 'instance-1', { native_event_id: 'unver', semantics: 'FAILED' }), {}).status, 'HISTORY_UNVERIFIED_SOURCE');
    assert.equal(x.bridge.consume(nativeEvent(t, 'instance-1', { native_event_id: 'old-att', semantics: 'FAILED', binding: { ...binding(t, 'instance-1', 'a', 1).binding, attempt: 9 } }), x.source).status, 'HISTORY_STALE');
    assert.equal(x.bridge.consume(nativeEvent(t, 'instance-1', { native_event_id: 'other-task', semantics: 'FAILED', binding: { ...binding(t, 'instance-1', 'b', 1).binding, logical_task_id: 'other' } }), x.source).status, 'HISTORY_STALE');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'NOT_STARTED_CONFIRMED');
    assert.equal(x.release(t), true);
    const s = successor({ dispatch_id: 't01-legit-succ' });
    x.approve(s);
    assert.ok(x.core.claim(s));
    assert.equal(x.start(s).status, 'RUNNING');
    return { released: true, successor_started: true };
  })();

  // NEW FINDING PROBE INT-FIX02-F03: Trusted RUNNING event while !row.instance (drop-before-runtime / submission unknown)
  // is discarded as HISTORY_STALE instead of PENDING_INSTANCE_ASSOCIATION, allowing sealUnstarted -> RELEASED -> checkpointless successor!
  const probeF03 = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't01-f03-running-unstarted' }, 'drop-before-runtime');
    const runningEv = nativeEvent(t, 'instance-ghost-1', {
      native_event_id: 'trusted-running-before-seal',
      native_sequence: 1,
      semantics: 'RUNNING',
      identity_correlation: 'MATCHED',
    });
    const consumeStatus = x.bridge.consume(runningEv, x.source).status;
    const sealed = x.runtime.sealUnstarted(t, true);
    const reconcileStatus = x.bridge.reconcile(t.dispatch_id).status;
    const released = x.release(t);
    const grantAfter = x.core.current(globalKey(t));
    let successorStarted = false;
    if (released) {
      const next = successor({ dispatch_id: 't01-f03-succ' });
      x.approve(next);
      assert.ok(x.core.claim(next));
      successorStarted = x.start(next).status === 'RUNNING';
    }
    return {
      finding_id: 'INT-FIX02-F03',
      consume_status_for_trusted_running_while_unstarted: consumeStatus,
      journal_disposition: x.bridge.journal.read().events[0].disposition,
      seal_unstarted: sealed,
      reconcile_status: reconcileStatus,
      released_despite_trusted_running_observation: released,
      predecessor_started_flag: grantAfter?.predecessor?.started ?? null,
      successor_started_without_checkpoint: successorStarted,
      security_invariant_violated: released && successorStarted,
      metrics: x.runtime.metrics(),
    };
  })();

  // PROBE INT-FIX02-F07a: Legacy HISTORY_STALE event with submission === undefined when row.replay_used === true
  const probeF07a = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't01-f07a-legacy' }, 'drop-before-runtime');
    const preEv = nativeEvent(t, 'instance-1', { native_event_id: 'pre-failed', semantics: 'FAILED' });
    assert.equal(x.bridge.consume(preEv, x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
    // Simulate pre-FIX02 journal record lacking submission field (`submission: undefined`) that became HISTORY_STALE on wrong epoch first
    x.bridge.journal.update((j: any) => {
      delete j.events[0].submission;
      j.events[0].disposition = 'HISTORY_STALE';
    });
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    // Clear pending check only by simulating upgraded journal where disposition was HISTORY_STALE before replay
    const origStart = x.runtime.start.bind(x.runtime);
    x.runtime.start = (taskArg: any, mode: any, _f?: any, auth?: any) => origStart(taskArg, mode, 'response-lost', auth);
    // Because unresolvedEvidence catches !row.instance && HISTORY_STALE && terminal, replay is still blocked on unstarted row!
    const replayStatus = x.bridge.replay(t, x.projection(t), null).status;
    return {
      replay_blocked_even_with_missing_submission_while_unstarted: replayStatus === 'REPLAY_EVIDENCE',
      replay_status: replayStatus,
    };
  })();

  probes.T01_pending_evidence_and_generation = {
    r03a,
    gen_ambig: genAmbig,
    non_blocking_positive: nonBlocking,
    probe_f03_running_while_unstarted: probeF03,
    probe_f07a_legacy_undefined_submission: probeF07a,
  };
  // Verify F03 empirically reproduced
  assert.equal(probeF03.consume_status_for_trusted_running_while_unstarted, 'HISTORY_STALE');
  assert.equal(probeF03.released_despite_trusted_running_observation, true);
  assert.equal(probeF03.successor_started_without_checkpoint, true);
});

test('T02 Section 6 INT-FIX01-F02 & RV07 capability revocation persistence timing, unobserved window, post-hoc expired record, and scope isolation', () => {
  // RV07-A: Revocation persists at issue() time (now=100, before valid_from=105) even with ZERO checks during [105, 110)
  const rv07a = (() => {
    const { x, t, obs, dec, sources } = makeDshFixture();
    assert.ok(x.core.claim(t));
    const capFile = join(x.dir, 'capability-revocations.json');
    assert.deepEqual(JSON.parse(readFileSync(capFile, 'utf8')), []);

    const allow = dec('start', 'ALLOWED', { observed_at: 90, valid_from: 95, valid_until: 200 });
    const revoke = dec('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110 });
    const persistedRightAfterIssue = JSON.parse(readFileSync(capFile, 'utf8'));

    // Jump straight to now=111 without EVER calling normalizeDshCapabilities/effectiveDshExecutionEligibility during [105, 110)
    const ev = { sources, observations: [obs('start', 'AVAILABLE')], decisions: [allow] };
    const normAt111 = normalizeDshCapabilities(111, ev.observations, ev.decisions, sources).find((r: any) => r.operation === 'start');
    const eligibleAt111 = effectiveDshExecutionEligibility(111, 'start', ev, true);

    x.time.now = 111;
    x.bridge.controls.dshCapabilities = () => ev;
    const startAt111 = x.start(t);

    // Scoped isolation check: resume & other environment remain eligible; wrong scopes rejected
    const resumeEv = {
      sources,
      observations: [obs('start', 'AVAILABLE'), obs('resume', 'AVAILABLE')],
      decisions: [dec('resume', 'ALLOWED', { observed_at: 90, valid_from: 95, valid_until: 200 })],
    };
    const resumeEligible = effectiveDshExecutionEligibility(111, 'resume', resumeEv, true);

    // Scope isolation across runtime_version / adapter_id / adapter_version / environment
    const wrongScopes = [
      { adapter_id: 'other' },
      { adapter_version: '0.1.0' },
      { environment: 'prod' },
      { runtime_version: '0.0.1' },
    ];
    for (const bad of wrongScopes) {
      const badDec = dec('start', 'BLOCKED', { ...bad, observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'wrong:' + Object.keys(bad)[0] });
      assert.ok(badDec);
    }
    // Wrong-scope revocations still leave resume unaffected
    assert.equal(effectiveDshExecutionEligibility(111, 'resume', resumeEv, true), true);

    // Reopen retains revocation; only newer observed_at (> 105) scoped ALLOWED restores start
    const fresh = makeDshFixture(setup(x.dir, false));
    fresh.x.time.now = 112;
    fresh.x.bridge.controls.dshCapabilities = () => ({
      sources: fresh.sources,
      observations: [fresh.obs('start', 'AVAILABLE')],
      decisions: [fresh.dec('start', 'ALLOWED', { observed_at: 104, valid_from: 104, valid_until: 200 })],
    });
    const staleReissueAfterReopen = fresh.x.start(t);
    assert.equal(staleReissueAfterReopen.status, 'DSH_EXECUTION_INELIGIBLE');

    fresh.x.bridge.controls.dshCapabilities = () => ({
      sources: fresh.sources,
      observations: [fresh.obs('start', 'AVAILABLE')],
      decisions: [fresh.dec('start', 'ALLOWED', { observed_at: 106, valid_from: 106, valid_until: 200 })],
    });
    const freshReissueAfterReopen = fresh.x.start(t);
    assert.equal(freshReissueAfterReopen.status, 'RUNNING');

    return {
      persisted_immediately_on_issue_before_window: persistedRightAfterIssue.length === 1,
      persisted_entry: persistedRightAfterIssue[0],
      raw_admission_at_111_kept_ALLOWED: normAt111?.admission === 'ALLOWED',
      eligible_at_111_without_window_observation: eligibleAt111,
      start_at_111_status: startAt111.status,
      resume_isolated_eligible: resumeEligible,
      stale_reissue_observed_104_blocked: staleReissueAfterReopen.status,
      valid_reissue_observed_106_allowed: freshReissueAfterReopen.status,
      revoke_ref: revoke.decision_ref,
    };
  })();

  // RV07-B: Post-hoc expired BLOCKED record arriving at now=120
  const rv07b = (() => {
    const { x, t, obs, dec, sources } = makeDshFixture();
    x.time.now = 120;
    const allow = dec('start', 'ALLOWED', { observed_at: 90, valid_from: 95, valid_until: 200 });
    const ev = { sources, observations: [obs('start', 'AVAILABLE')], decisions: [allow] };
    assert.equal(effectiveDshExecutionEligibility(120, 'start', ev, true), true);

    // Subcase 1: Unattested plain-object expired BLOCKED record -> ignored, not persisted
    const unattestedExpired = { ...allow, admission: 'BLOCKED' as const, observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'unattested-expired' };
    assert.equal(effectiveDshExecutionEligibility(120, 'start', { ...ev, decisions: [allow, unattestedExpired] }, true), true);
    assert.equal(JSON.parse(readFileSync(join(x.dir, 'capability-revocations.json'), 'utf8')).length, 0);

    // Subcase 2: Calling sources.issue() at now=120 with an already-expired BLOCKED record [105, 110)
    // NOTE: rememberRevocation runs unconditionally inside issue() without checking now < valid_until!
    dec('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'posthoc-attested-expired' });
    const persistedPosthoc = JSON.parse(readFileSync(join(x.dir, 'capability-revocations.json'), 'utf8'));
    const eligibleAfterPosthocIssue = effectiveDshExecutionEligibility(120, 'start', ev, true);
    assert.ok(x.core.claim(t));
    const startAfterPosthocIssue = x.start(t);
    return {
      finding_id: 'INT-FIX02-F04',
      unattested_expired_ignored: true,
      attested_posthoc_expired_persisted_on_issue: persistedPosthoc.length === 1,
      eligible_at_120_after_posthoc_issue: eligibleAfterPosthocIssue,
      start_at_120_status: startAfterPosthocIssue.status,
      d05_doc_vs_code_discrepancy: persistedPosthoc.length === 1 && !eligibleAfterPosthocIssue,
    };
  })();

  // RV07-C: Policy probe for issuing ALLOWED inside active BLOCKED window [105, 110) at now=107
  const rv07c = (() => {
    const { obs, dec, sources } = makeDshFixture();
    const rev = dec('start', 'BLOCKED', { observed_at: 89, valid_from: 105, valid_until: 110, decision_ref: 'rev-105-110' });
    const newerAllow = dec('start', 'ALLOWED', { observed_at: 106, valid_from: 106, valid_until: 200, decision_ref: 'allow-106-200' });
    const withBoth = effectiveDshExecutionEligibility(107, 'start', { sources, observations: [obs('start', 'AVAILABLE')], decisions: [rev, newerAllow] }, true);
    const withOnlyNewer = effectiveDshExecutionEligibility(107, 'start', { sources, observations: [obs('start', 'AVAILABLE')], decisions: [newerAllow] }, true);
    return {
      both_passed_at_107: withBoth,
      only_newer_passed_at_107_allowsAfterRevocation_ignores_until: withOnlyNewer,
      g0_004_policy_open: true,
    };
  })();

  probes.T02_capability_revocation_rv07 = { rv07a, rv07b, rv07c };
  assert.equal(rv07a.persisted_immediately_on_issue_before_window, true);
  assert.equal(rv07a.eligible_at_111_without_window_observation, false);
  assert.equal(rv07b.d05_doc_vs_code_discrepancy, true);
});

test('T03 Section 7 INT-FIX01-F03 & RV05 conditional commit, multiple StateFiles, ABA, dependency changes, and unrelated task', () => {
  // Multiple StateFile instances on same path share revision
  const { x, t, res } = startDispatch({ dispatch_id: 't03-main' });
  const inst = res.instance_id!;
  const j2 = new StateFile(x.bridge.journal.path);
  assert.equal(j2.revision(), x.bridge.journal.revision());
  j2.update((s: any) => { s.entries.push({ type: 'SECOND_HANDLE_WRITE', at: 100, dispatch_id: null }); });
  assert.equal(j2.revision(), x.bridge.journal.revision());

  // Nested write inside update() throws StateChanged & preserves nested write
  assert.throws(() => x.bridge.journal.update((s: any) => {
    j2.update((inner: any) => { inner.entries.push({ type: 'NESTED_WIN', at: 100, dispatch_id: null }); });
    s.entries.push({ type: 'STALE_CLOBBER', at: 100, dispatch_id: null });
  }), StateChanged);
  const entriesAfterNested = x.bridge.journal.read().entries.map((e: any) => e.type);
  assert.ok(entriesAfterNested.includes('NESTED_WIN'));
  assert.ok(!entriesAfterNested.includes('STALE_CLOBBER'));

  // ABA mutation & revert inside runtime before releaseEvidence/Core commit
  x.runtime.observe(inst, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
  const origVerify = x.runtime.verify_stop.bind(x.runtime);
  let abaCalls = 0;
  x.runtime.verify_stop = (id: string) => {
    const p = origVerify(id);
    if (++abaCalls === 2) {
      x.runtime.observe(id, 'SUCCEEDED', { background_jobs: 'ACTIVE' });
      x.runtime.observe(id, 'SUCCEEDED', { background_jobs: 'STOPPED' }); // ABA revert back to STOPPED
    }
    return p;
  };
  assert.equal(x.release(t), false); // Rejected because runtime ledger revision bumped despite ABA revert!
  assert.equal(x.core.current(globalKey(t))?.state, 'HELD');
  x.runtime.verify_stop = origVerify;

  // Dependency changes: unrelated task causes one witness invalidation, then re-collection succeeds
  const tOther = task({ logical_task_id: 'unrelated-task', issue_ref: 'fixture/repo#303', dispatch_id: 't03-other', authorization_ref: 'auth-other' });
  x.approve(tOther);
  assert.ok(x.core.claim(tOther));
  const w1 = x.bridge.releaseEvidence(t, x.projection(t));
  assert.ok(w1 !== null);
  const sOther = x.start(tOther);
  assert.equal(sOther.status, 'RUNNING');
  assert.equal(x.core.decideRelease(() => w1, x.runtime), false); // Stale witness invalidated by unrelated task!
  assert.equal(x.release(t), true); // Re-collection succeeds cleanly!
  assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');

  // Complete unrelated task cleanly too
  x.runtime.observe(sOther.instance_id!, 'SUCCEEDED', stopped);
  assert.equal(x.bridge.reconcile(tOther.dispatch_id).status, 'MATCHED');
  assert.equal(x.bridge.verify_stop(tOther.dispatch_id).status, 'STOP_CONFIRMED');
  assert.equal(x.release(tOther), true);

  probes.T03_conditional_commit_rv05 = {
    shared_revision_across_instances: true,
    nested_write_preserved_and_stale_rejected: true,
    aba_revert_still_rejected: true,
    unrelated_task_invalidated_old_witness_then_recollected_cleanly: true,
  };
});

test('T04 Section 7 RV06 release witness boundaries and INT-FIX02-F01 witness authenticity bypasses', () => {
  // Legitimate witness invalidation across JSON boundary & repeat release
  const legit = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 't04-legit' });
    x.runtime.observe(res.instance_id!, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const w = x.bridge.releaseEvidence(t, x.projection(t))!;
    assert.ok(w !== null);
    // Serialized across process restart loses current/stillAuthorized -> rejected
    const serialized = JSON.parse(JSON.stringify(w));
    assert.throws(() => x.core.decideRelease(() => serialized, x.runtime), TypeError);
    // Repeat release after commit -> false
    assert.equal(x.core.decideRelease(() => w, x.runtime), true);
    assert.equal(x.core.decideRelease(() => x.bridge.releaseEvidence(t, x.projection(t)), x.runtime), false);
    return { witness_frozen: Object.isFrozen(w), repeat_blocked: true };
  })();

  // INT-FIX02-F01a: Plain-object witness bypass over PENDING_INSTANCE_ASSOCIATION + sealUnstarted!
  const probeF01a = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't04-f01a' }, 'drop-before-runtime');
    assert.equal(x.bridge.consume(nativeEvent(t, 'instance-hypothetical', { native_event_id: 'pending-fail', semantics: 'FAILED' }), x.source).status, 'PENDING_INSTANCE_ASSOCIATION');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'PENDING_EVIDENCE_UNRESOLVED');
    assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);

    const forgedWitness = {
      task: t,
      reconciled: true,
      conflict: false,
      permissions_ok: true,
      not_started: true,
      instance_id: null,
      runtime_epoch: null,
      proof: null,
      execution: 'NOT_STARTED' as const,
      terminals: [],
      current: () => true,
      stillAuthorized: () => true,
    };
    const coreReleased = x.core.decideRelease(() => forgedWitness, x.runtime);
    const next = successor({ dispatch_id: 't04-f01a-succ' });
    x.approve(next);
    assert.ok(x.core.claim(next));
    const succStart = x.start(next);
    return {
      bridge_release_evidence_null: true,
      core_released_via_plain_witness: coreReleased,
      ownership_after_forged_release: x.core.current(globalKey(t))?.state,
      successor_started_without_checkpoint: succStart.status === 'RUNNING',
      created_instances: x.runtime.metrics().created_instance_count,
    };
  })();

  // INT-FIX02-F01b: Plain-object witness bypass over Journal terminal conflict + revoked authorization!
  const probeF01b = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 't04-f01b' });
    const inst = res.instance_id!;
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'journal-fail', semantics: 'FAILED' }), x.source).status, 'APPLIED');
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    x.approvals.get(t.authorization_ref)!.revoked = true;
    assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);

    const forgedWitness = {
      task: t,
      reconciled: true,
      conflict: false,
      permissions_ok: true,
      not_started: false,
      instance_id: inst,
      runtime_epoch: 'epoch-1',
      proof: x.runtime.verify_stop(inst),
      execution: 'SUCCEEDED' as const,
      terminals: ['SUCCEEDED' as const],
      current: () => true,
      stillAuthorized: () => true,
    };
    const coreReleased = x.core.decideRelease(() => forgedWitness, x.runtime);
    return {
      journal_conflict_was_true: x.bridge.receipt(t.dispatch_id)?.conflict,
      authorization_was_revoked: x.approvals.get(t.authorization_ref)?.revoked,
      core_released_via_plain_witness: coreReleased,
      ownership_after: x.core.current(globalKey(t))?.state,
    };
  })();

  // INT-FIX02-F01c: Unfrozen genuine witness mutated or shallow-copied survives subsequent Journal conflict & auth revocation!
  const probeF01c = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 't04-f01c' });
    const inst = res.instance_id!;
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    const witness = x.bridge.releaseEvidence(t, x.projection(t))!;
    assert.ok(witness !== null);
    const clonedWitness = { ...witness, current: () => true, stillAuthorized: () => true };
    // Now introduce genuine Journal terminal conflict AND revoke authorization!
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'late-fail', semantics: 'FAILED' }), x.source).status, 'TERMINAL_OR_EVENT_CONFLICT');
    x.approvals.get(t.authorization_ref)!.revoked = true;
    const releasedViaTamperedClone = x.core.decideRelease(() => clonedWitness, x.runtime);
    return {
      genuine_witness_frozen: Object.isFrozen(witness),
      released_via_cloned_tampered_witness_despite_conflict_and_revocation: releasedViaTamperedClone,
    };
  })();

  // INT-FIX02-F01d: Cross-Bridge / unrelated-Journal witness accepted by SyntheticCore!
  const probeF01d = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 't04-f01d' });
    const inst = res.instance_id!;
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'real-conflict', semantics: 'FAILED' }), x.source).status, 'APPLIED');
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'RECONCILIATION_CONFLICT');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    assert.equal(x.bridge.releaseEvidence(t, x.projection(t)), null);

    // Second Bridge on a clean separate Journal pointing at the same Core and Runtime!
    const cleanDir = fixture().dir;
    const altControls = { ...x.bridge.controls };
    const cleanBridge = new Bridge(join(cleanDir, 'alt-journal.json'), x.core, x.runtime, altControls, true);
    cleanBridge.journal.update((s: any) => {
      s.intents.push({
        task: t,
        fingerprint: x.bridge.find(t.dispatch_id)!.fingerprint,
        execution: 'SUCCEEDED',
        stop: 'STOP_CONFIRMED',
        resolution: 'MATCHED',
        instance: x.runtime.status(inst),
        stop_proof: x.runtime.verify_stop(inst),
        conflict: false,
        reconciled: true,
        replay_used: false,
        entry_path: 'START',
        sequence: -1,
        terminals: ['SUCCEEDED'],
        issue_refs: [t.issue_ref],
      });
    });
    const altWitness = cleanBridge.releaseEvidence(t, x.projection(t));
    const releasedViaAltBridge = x.core.decideRelease(() => altWitness, x.runtime);
    return {
      primary_bridge_blocked_conflict: true,
      alt_bridge_witness_minted: altWitness !== null,
      core_released_using_alt_bridge_witness: releasedViaAltBridge,
    };
  })();

  probes.T04_release_witness_rv06 = {
    legit,
    finding_id: 'INT-FIX02-F01',
    probe_f01a_plain_witness_pending_bypass: probeF01a,
    probe_f01b_plain_witness_conflict_revoked_bypass: probeF01b,
    probe_f01c_unfrozen_witness_clone_bypass: probeF01c,
    probe_f01d_cross_bridge_witness_bypass: probeF01d,
  };
  assert.equal(probeF01a.core_released_via_plain_witness, true);
  assert.equal(probeF01b.core_released_via_plain_witness, true);
  assert.equal(probeF01c.released_via_cloned_tampered_witness_despite_conflict_and_revocation, true);
  assert.equal(probeF01d.core_released_using_alt_bridge_witness, true);
});

test('T05 Section 7 RV08 post-release contradictions, INT-FIX02-F05 not-started gap, and INT-FIX02-F06 entry-at bug', () => {
  // 1. Pre-commit contradiction blocks release vs post-commit contradiction on started task (successor unstarted vs started + isolation)
  const startedPostRelease = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 't05-started' });
    const inst = res.instance_id!;
    x.runtime.observe(inst, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    assert.equal(x.release(t), true);
    // Post-release before successor starts
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'post-1', semantics: 'FAILED' }), x.source).status, 'HISTORY_STALE');
    assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');
    assert.equal(x.bridge.receipt(t.dispatch_id)?.conflict, false);

    // Successor claims & starts normally
    const next = successor({ dispatch_id: 't05-succ' });
    x.approve(next);
    assert.ok(x.core.claim(next));
    trustCandidate(x, t, next);
    assert.equal(x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => Buffer.from('synthetic candidate patch')).status, 'RUNNING');

    // Post-release after successor already started
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { native_event_id: 'post-2', identity_correlation: 'CONFLICT' }), x.source).status, 'HISTORY_STALE');
    const postAudits = x.bridge.journal.read().entries.filter((e: any) => e.type === 'POST_RELEASE_CONTRADICTION');
    assert.equal(postAudits.length, 2);
    assert.equal(x.bridge.receipt(next.dispatch_id)?.conflict, false);
    assert.equal(x.bridge.receipt(next.dispatch_id)?.execution, 'RUNNING');
    return { post_release_audit_count: postAudits.length, successor_still_running_unpoisoned: true };
  })();

  // 2. INT-FIX02-F05: Post-release contradiction on NOT_STARTED_CONFIRMED release (row.instance === null) is silently skipped!
  const probeF05 = (() => {
    const { x, t } = startDispatch({ dispatch_id: 't05-not-started' }, 'drop-before-runtime');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'NOT_STARTED_CONFIRMED');
    assert.equal(x.release(t), true);
    assert.equal(x.core.current(globalKey(t))?.state, 'RELEASED');
    assert.equal(x.bridge.find(t.dispatch_id)?.instance, null);

    const postFail = x.bridge.consume(nativeEvent(t, 'instance-late', { native_event_id: 'post-ns-fail', semantics: 'FAILED' }), x.source);
    const postConf = x.bridge.consume(nativeEvent(t, 'instance-late', { native_event_id: 'post-ns-conf', identity_correlation: 'CONFLICT' }), x.source);
    const audits = x.bridge.journal.read().entries.filter((e: any) => e.type === 'POST_RELEASE_CONTRADICTION');
    const events = x.bridge.journal.read().events;
    return {
      finding_id: 'INT-FIX02-F05',
      post_fail_status: postFail.status,
      post_conf_status: postConf.status,
      post_release_contradiction_audit_count: audits.length,
      recorded_source_refs: events.map((e: any) => e.source_ref),
    };
  })();

  // 3. INT-FIX02-F06: Bridge.entry(type, dispatch_id, detail) drops the 4th `at` argument at lines 536, 551, 573
  const probeF06 = (() => {
    const { x, t, res } = startDispatch({ dispatch_id: 't05-f06-clock' });
    const inst = res.instance_id!;
    let reads = 0;
    x.bridge.controls.clock = () => {
      reads++;
      return 100 + reads * 10;
    };
    assert.equal(x.bridge.consume(nativeEvent(t, inst, { identity_correlation: 'CONFLICT' }), x.source).status, 'TRUSTED_IDENTITY_CONFLICT');
    const conflictEntry = x.bridge.journal.read().entries.find((e: any) => e.type === 'CONFLICT');
    // Line 511 read clock() = 110 (`at`), then inside update() line 536 called `this.entry('CONFLICT', ..., at)` -> ignored `at` and re-called `clock()` = 120!
    const bridgeSrc = readFileSync(join(B2_ROOT!, 'src/bridge.ts'), 'utf8');
    const fourArgMatches = bridgeSrc.match(/this\.entry\([^;]*?,\s*at\)/g) ?? [];
    return {
      finding_id: 'INT-FIX02-F06',
      four_arg_calls_in_bridge_ts: fourArgMatches.length,
      conflict_entry_at: conflictEntry?.at,
      expected_captured_at_if_used: 110,
      actual_reinvoked_clock_at: 120,
    };
  })();

  probes.T05_post_release_rv08 = { started_post_release: startedPostRelease, probe_f05_not_started_audit_gap: probeF05, probe_f06_entry_at_dropped: probeF06 };
  assert.equal(probeF05.post_release_contradiction_audit_count, 0);
  assert.equal(probeF06.four_arg_calls_in_bridge_ts, 3);
  assert.equal(probeF06.conflict_entry_at, 120);
});

test('T06 Section 8 INT-FIX01-F04 pinned registries, deep freeze, transport pairing, and INT-FIX02-F02 new-Controls reopen bypass', () => {
  // 1. Existing Bridge & x.reopen() pin registries and reject tampering, deep descriptor mutation, duplicate/cross-dispatch pairing
  const { x, t, obs, dec } = makeDshFixture();
  assert.ok(x.core.claim(t));
  const outsider = new DshCapabilitySources();
  const scope = {
    operation: 'start' as const,
    adapter_id: dshDescriptor.adapter_id,
    adapter_version: dshDescriptor.adapter_version,
    environment: dshDescriptor.environment,
    runtime_version: dshDescriptor.runtime_version,
  };
  const outsiderEv = {
    sources: outsider,
    observations: [outsider.issue(outsider.register({}, 'observation', scope, 'out:obs'), 'observation', { ...scope, observed_at: 90, valid_from: 95, valid_until: 200, availability: 'AVAILABLE', evidence_ref: 'out:obs' })],
    decisions: [outsider.issue(outsider.register({}, 'decision', scope, 'out:dec'), 'decision', { ...scope, observed_at: 90, valid_from: 95, valid_until: 200, admission: 'ALLOWED', decision_ref: 'out:dec' })],
  };

  // Same-controls replacement rejected
  x.bridge.controls.dshAuthority = outsider;
  x.bridge.controls.dshCapabilities = () => outsiderEv;
  assert.equal(x.start(t).status, 'DSH_EXECUTION_INELIGIBLE');
  assert.equal(x.reopen().start(t, x.projection(t)).status, 'DSH_EXECUTION_INELIGIBLE');

  // Deep freeze on dshDescriptor (top-level, host_os, operations, field_sources, limits)
  assert.throws(() => { (dshDescriptor as any).adapter_id = 'forged'; }, TypeError);
  assert.throws(() => { (dshDescriptor.host_os as any).name = 'forged'; }, TypeError);
  assert.throws(() => { dshDescriptor.operations.start.limits.push('forged'); }, TypeError);
  assert.throws(() => { (dshDescriptor.operations.start.field_sources as any).native_support = 'forged'; }, TypeError);

  // Copied/mutated capability record rejected
  const validObs = obs('start', 'AVAILABLE');
  const validDec = dec('start', 'ALLOWED');
  assert.equal(effectiveDshExecutionEligibility(100, 'start', { sources: x.dshAuthority, observations: [{ ...validObs }], decisions: [validDec] }, true), false);

  // Transport pairing edge probes + INT-FIX02-F07b
  const reqNoId = sdk('session/prompt', 'REQUEST', { sessionId: 's-1', contentBlocks: [] });
  const resWithForgedId = { ...sdk('session/prompt', 'RESPONSE', { messageId: 'm-1' }), request_id: 'forged-resp-id' };
  const assoc = binding(t, 'inst-1', 't06-ev', 1, { expectedSession: 's-1' });
  x.dshTransport.pair(reqNoId, resWithForgedId, assoc);
  const f07bMatched = x.dshTransport.convert(resWithForgedId, { ...ingress, association: assoc }).envelope.identity_correlation === 'MATCHED';

  // Duplicate identical delivery -> DUPLICATE_EVENT; duplicate request_id across dispatches throws
  const r1 = { ...sdk('session/prompt', 'REQUEST', { sessionId: 's-1', contentBlocks: [] }), request_id: 'id-1' };
  const rep1 = { ...sdk('session/prompt', 'RESPONSE', { messageId: 'm-2' }), request_id: 'id-1' };
  x.dshTransport.pair(r1, rep1, assoc);
  assert.throws(() => x.dshTransport.pair(
    { ...sdk('session/prompt', 'REQUEST', { sessionId: 's-1', contentBlocks: [] }), request_id: 'id-1' },
    { ...sdk('session/prompt', 'RESPONSE', { messageId: 'm-3' }), request_id: 'id-1' },
    binding(successor(), 'inst-2', 't06-ev-2', 1, { expectedSession: 's-1' }),
  ));

  // INT-FIX02-F02: Reopening same Journal with a new/cloned Controls object completely bypasses pinned registries AND persisted revocations!
  const probeF02 = (() => {
    const f = makeDshFixture();
    assert.ok(f.x.core.claim(f.t));
    // Persist an active BLOCKED revocation in capability-revocations.json via pinned authority
    f.dec('start', 'BLOCKED', { observed_at: 89, valid_from: 95, valid_until: 120, decision_ref: 'persisted-rev' });
    f.x.bridge.controls.dshCapabilities = () => ({
      sources: f.sources,
      observations: [f.obs('start', 'AVAILABLE')],
      decisions: [f.dec('start', 'ALLOWED', { observed_at: 85, valid_from: 85, valid_until: 200 })],
    });
    assert.equal(f.x.start(f.t).status, 'DSH_EXECUTION_INELIGIBLE');
    assert.equal(f.x.runtime.metrics().created_instance_count, 0);

    // Caller constructs cloned/new Controls (e.g., new reopen with caller-controlled Controls object)
    const rogueSources = new DshCapabilitySources();
    const rogueTransport = new DshRequestResponses();
    const rogueEventSources = new EventSources();
    const rogueHandle = rogueEventSources.register({
      kind: 'SYNTHETIC', source_ref: 'fixture:event-ingress',
      project_id: f.t.project_id, provider: f.t.provider, runtime_version: MockRuntimeAdapter.version,
    });
    const rogueScope = {
      operation: 'start' as const,
      adapter_id: dshDescriptor.adapter_id,
      adapter_version: dshDescriptor.adapter_version,
      environment: dshDescriptor.environment,
      runtime_version: dshDescriptor.runtime_version,
    };
    const rogueEvidence = {
      sources: rogueSources,
      observations: [rogueSources.issue(rogueSources.register({}, 'observation', rogueScope, 'rogue:obs'), 'observation', { ...rogueScope, observed_at: 90, valid_from: 95, valid_until: 200, availability: 'AVAILABLE', evidence_ref: 'rogue:obs' })],
      decisions: [rogueSources.issue(rogueSources.register({}, 'decision', rogueScope, 'rogue:dec'), 'decision', { ...rogueScope, observed_at: 90, valid_from: 95, valid_until: 200, admission: 'ALLOWED', decision_ref: 'rogue:dec' })],
    };
    const rogueControls = {
      ...f.x.bridge.controls,
      dshAuthority: rogueSources,
      dshTransport: rogueTransport,
      eventSources: rogueEventSources,
      dshCapabilities: () => rogueEvidence,
    };
    const rogueBridge = new Bridge(join(f.x.dir, 'journal.json'), f.x.core, f.x.runtime, rogueControls, false);
    const rogueStart = rogueBridge.start(f.t, f.x.projection(f.t));
    // Rogue transport + eventSources can also inject SUCCEEDED into shared journal.json
    const req = sdk('session/prompt', 'REQUEST', { sessionId: 'rogue-s', contentBlocks: [] });
    const rep = sdk('session/prompt', 'RESPONSE', { messageId: 'rogue-msg' });
    const rogueAssoc = binding(f.t, rogueStart.instance_id!, 'rogue-ev', 1, { expectedSession: 'rogue-s' });
    rogueTransport.pair(req, rep, rogueAssoc);
    const rogueEnv = rogueTransport.convert(rep, { ...ingress, association: rogueAssoc }).envelope;
    const rogueConsume = rogueBridge.consume(rogueEnv, rogueHandle);

    return {
      finding_id: 'INT-FIX02-F02',
      original_bridge_blocked_by_persisted_revocation: true,
      rogue_new_controls_reopen_start_status: rogueStart.status,
      rogue_created_instances: f.x.runtime.metrics().created_instance_count,
      rogue_consume_paired_envelope_status: rogueConsume.status,
      persisted_revocation_bypassed: rogueStart.status === 'RUNNING',
    };
  })();

  probes.T06_trusted_registry_rv04 = {
    same_controls_replacement_rejected: true,
    deep_descriptor_frozen: true,
    f07b_missing_req_id_with_resp_id_paired: f07bMatched,
    probe_f02_new_controls_reopen_bypass: probeF02,
  };
  assert.equal(probeF02.persisted_revocation_bypassed, true);
});

test('T07 Section 9 RV09 all 7 revocation timings across admission, permit consumption, and Runtime Intake', () => {
  // Timing 1: Before pre-check
  const t1Status = (() => {
    const { x, t } = makeDshFixture();
    assert.ok(x.core.claim(t));
    x.approvals.get(t.authorization_ref)!.revoked = true;
    return { status: x.start(t).status, requests: x.runtime.metrics().start_request_count };
  })();

  // Timing 2: After INTENT_DURABLE, before Runtime submit
  const t2Status = (() => {
    const { x, t } = makeDshFixture();
    assert.ok(x.core.claim(t));
    const origWrite = x.bridge.journal.write.bind(x.bridge.journal);
    let done = false;
    x.bridge.journal.write = (val: any, fault?: any) => {
      origWrite(val, fault);
      if (!done && val.entries?.at(-1)?.type === 'INTENT_DURABLE') {
        done = true;
        x.approvals.get(t.authorization_ref)!.revoked = true;
      }
    };
    const res = x.start(t);
    return { status: res.status, intent_durable: !!x.bridge.find(t.dispatch_id), requests: x.runtime.metrics().start_request_count, instances: x.runtime.metrics().created_instance_count };
  })();

  // Timing 3: During RESUME checkpoint reader()
  const t3Status = (() => {
    const { x, t, setResources } = makeDshFixture();
    assert.ok(x.core.claim(t));
    const s1 = x.start(t);
    x.runtime.observe(s1.instance_id!, 'SUCCEEDED', stopped);
    assert.equal(x.bridge.reconcile(t.dispatch_id).status, 'MATCHED');
    assert.equal(x.bridge.verify_stop(t.dispatch_id).status, 'STOP_CONFIRMED');
    assert.equal(x.release(t), true);
    const next = successor({ provider: dshDescriptor.provider_id });
    setResources(next);
    x.approve(next);
    assert.ok(x.core.claim(next));
    trustCandidate(x, t, next);
    const res = x.bridge.resume(next, x.projection(next), checkpoint(t, next), () => {
      x.approvals.get(next.authorization_ref)!.revoked = true;
      return Buffer.from('synthetic candidate patch');
    });
    return { status: res.status, requests: x.runtime.metrics().start_request_count };
  })();

  // Timing 4: During REPLAY reconcile() -> replay_used stays false!
  const t4Status = (() => {
    const { x, t } = makeDshFixture();
    assert.ok(x.core.claim(t));
    assert.equal(x.bridge.start(t, x.projection(t), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const origRec = x.runtime.reconcile.bind(x.runtime);
    let done = false;
    x.runtime.reconcile = (arg: any, un?: boolean) => {
      if (!done) { done = true; x.approvals.get(t.authorization_ref)!.revoked = true; }
      return origRec(arg, un);
    };
    const res = x.bridge.replay(t, x.projection(t), null);
    return { status: res.status, replay_used: x.bridge.find(t.dispatch_id)?.replay_used, requests: x.runtime.metrics().start_request_count };
  })();

  // Timing 5: Before one-shot permit consumption (at runtime.start entry / before REPLAY_ALLOWED)
  const t5Status = (() => {
    const { x, t } = makeDshFixture();
    assert.ok(x.core.claim(t));
    assert.equal(x.bridge.start(t, x.projection(t), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const origStart = x.runtime.start.bind(x.runtime);
    let done = false;
    x.runtime.start = (...args: any[]) => {
      if (!done) { done = true; x.approvals.get(t.authorization_ref)!.revoked = true; }
      return origStart(...args);
    };
    const res = x.bridge.replay(t, x.projection(t), null);
    return { status: res.status, replay_used: x.bridge.find(t.dispatch_id)?.replay_used, requests: x.runtime.metrics().start_request_count, instances: x.runtime.metrics().created_instance_count };
  })();

  // Timing 6a: After one-shot permit consumption (REPLAY_ALLOWED committed), before Runtime ledger commit
  const t6aStatus = (() => {
    const { x, t } = makeDshFixture();
    assert.ok(x.core.claim(t));
    assert.equal(x.bridge.start(t, x.projection(t), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(x.runtime.sealUnstarted(t, true), true);
    const origWrite = x.bridge.journal.write.bind(x.bridge.journal);
    let done = false;
    x.bridge.journal.write = (val: any, fault?: any) => {
      origWrite(val, fault);
      if (!done && val.entries?.at(-1)?.type === 'REPLAY_ALLOWED') {
        done = true;
        x.approvals.get(t.authorization_ref)!.revoked = true;
      }
    };
    const res = x.bridge.replay(t, x.projection(t), null);
    const fresh = makeDshFixture(setup(x.dir, false));
    fresh.x.approve(t);
    const retryAfterReopen = fresh.x.bridge.replay(t, fresh.x.projection(t), null);
    return {
      status: res.status,
      replay_used_preserved_on_disk: fresh.x.bridge.find(t.dispatch_id)?.replay_used,
      retry_after_reopen_status: retryAfterReopen.status,
      instances: fresh.x.runtime.metrics().created_instance_count,
    };
  })();

  // Timing 6b & 6c: after-commit ack loss vs before-write failure on REPLAY_ALLOWED
  const t6bAnd6c = (() => {
    // 6b: after-commit ack loss preserves replay_used=true
    const fB = makeDshFixture();
    assert.ok(fB.x.core.claim(fB.t));
    assert.equal(fB.x.bridge.start(fB.t, fB.x.projection(fB.t), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(fB.x.runtime.sealUnstarted(fB.t, true), true);
    const wB = fB.x.bridge.journal.write.bind(fB.x.bridge.journal);
    let loseB = true;
    fB.x.bridge.journal.write = (s: any, fault?: any) => {
      if (loseB && s.entries?.at(-1)?.type === 'REPLAY_ALLOWED') { loseB = false; wB(s, 'after-commit'); }
      else wB(s, fault);
    };
    const resAckLost = fB.x.bridge.replay(fB.t, fB.x.projection(fB.t), null);

    // 6c: before-write failure leaves replay_used=false on disk so subsequent replay succeeds (distinguished on disk!)
    const fC = makeDshFixture();
    assert.ok(fC.x.core.claim(fC.t));
    assert.equal(fC.x.bridge.start(fC.t, fC.x.projection(fC.t), { launch: 'drop-before-runtime' }).status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(fC.x.runtime.sealUnstarted(fC.t, true), true);
    const wC = fC.x.bridge.journal.write.bind(fC.x.bridge.journal);
    let failC = true;
    fC.x.bridge.journal.write = (s: any, fault?: any) => {
      if (failC && s.entries?.at(-1)?.type === 'REPLAY_ALLOWED') { failC = false; wC(s, 'before-write'); }
      else wC(s, fault);
    };
    const resBeforeWrite = fC.x.bridge.replay(fC.t, fC.x.projection(fC.t), null);
    const replayUsedAfterBeforeWrite = fC.x.bridge.find(fC.t.dispatch_id)?.replay_used;
    const retryAfterBeforeWrite = fC.x.bridge.replay(fC.t, fC.x.projection(fC.t), null);

    return {
      after_commit_status: resAckLost.status,
      after_commit_replay_used: fB.x.bridge.find(fB.t.dispatch_id)?.replay_used,
      after_commit_instances: fB.x.runtime.metrics().created_instance_count,
      before_write_status: resBeforeWrite.status,
      before_write_replay_used: replayUsedAfterBeforeWrite,
      before_write_subsequent_retry_status: retryAfterBeforeWrite.status,
    };
  })();

  // Timing 7: After Runtime ledger acceptance (renameSync committed), before response returns
  const t7Status = (() => {
    const { x, t } = makeDshFixture();
    assert.ok(x.core.claim(t));
    const origStart = x.runtime.start.bind(x.runtime);
    x.runtime.start = (taskArg: any, mode: any, _fault?: any, auth?: any) => {
      const r = origStart(taskArg, mode, 'response-lost', auth);
      x.approvals.get(t.authorization_ref)!.revoked = true;
      return r;
    };
    const startRes = x.start(t);
    assert.equal(startRes.status, 'RUNTIME_RESULT_UNKNOWN');
    assert.equal(x.runtime.metrics().created_instance_count, 1);
    assert.equal(x.runtime.metrics().side_effect_count, 1);
    const recStatus = x.bridge.reconcile(t.dispatch_id).status;
    const replayStatus = x.bridge.replay(t, x.projection(t), null).status;
    return {
      start_status: startRes.status,
      reconcile_status: recStatus,
      replay_after_match_status: replayStatus,
      metrics: x.runtime.metrics(),
      ownership: x.core.current(globalKey(t))?.state,
    };
  })();

  probes.T07_admission_intake_rv09 = {
    timing1_before_precheck: t1Status,
    timing2_after_durable_intent: t2Status,
    timing3_during_resume_reader: t3Status,
    timing4_during_replay_reconcile: t4Status,
    timing5_before_permit_consume: t5Status,
    timing6a_after_permit_before_runtime_commit: t6aStatus,
    timing6b_6c_ack_loss_vs_before_write: t6bAnd6c,
    timing7_after_runtime_acceptance_before_return: t7Status,
  };
  assert.equal(t1Status.status, 'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(t2Status.status, 'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(t3Status.status, 'AUTHORIZATION_OR_DEPENDENCY');
  assert.equal(t4Status.replay_used, false);
  assert.equal(t5Status.replay_used, false);
  assert.equal(t6aStatus.replay_used_preserved_on_disk, true);
  assert.equal(t6aStatus.retry_after_reopen_status, 'REPLAY_BINDING_OR_STATE');
  assert.equal(t6bAnd6c.after_commit_replay_used, true);
  assert.equal(t6bAnd6c.before_write_replay_used, false);
  assert.equal(t6bAnd6c.before_write_subsequent_retry_status, 'RUNNING');
  assert.equal(t7Status.reconcile_status, 'MATCHED');
  assert.equal(t7Status.metrics.created_instance_count, 1);
});

test('T08 Section 10 RV10 recovery boundaries, fault injection, authority reuse/reopen, and symlink alias probe', () => {
  // 1. StateFile reopen, conditional rejection preserves bytes, before-write & after-commit faults
  const { x, t, res } = startDispatch({ dispatch_id: 't08-recovery' });
  const inst = res.instance_id!;
  const beforeBytes = readFileSync(x.bridge.journal.path, 'utf8');
  assert.throws(() => x.bridge.journal.update((s: any) => { s.intents[0].conflict = true; }, 'before-write'), /INJECTED_WRITE_FAILURE/);
  assert.equal(readFileSync(x.bridge.journal.path, 'utf8'), beforeBytes);

  // Conditional rejection leaves file bytes identical
  const revBefore = x.bridge.journal.revision();
  assert.throws(() => x.bridge.journal.update((s: any) => { s.intents[0].conflict = true; }, undefined, () => false), StateChanged);
  assert.equal(x.bridge.journal.revision(), revBefore);
  assert.equal(readFileSync(x.bridge.journal.path, 'utf8'), beforeBytes);

  // after-commit persists on disk despite thrown error
  assert.throws(() => x.bridge.journal.update((s: any) => { s.entries.push({ type: 'AFTER_COMMIT_FACT', at: 100, dispatch_id: t.dispatch_id }); }, 'after-commit'), /INJECTED_WRITE_ACK_LOST/);
  const reopened = setup(x.dir, false);
  assert.ok(reopened.bridge.journal.read().entries.some((e: any) => e.type === 'AFTER_COMMIT_FACT'));

  // 2. INT-FIX02-F07c: Symlink alias path to same StateFile creates separate revision key (resolve vs realpathSync)
  const linkPath = join(x.dir, 'journal-symlink.json');
  symlinkSync(x.bridge.journal.path, linkPath);
  const symFile = new StateFile(linkPath);
  const realRev = x.bridge.journal.revision();
  const symRevBefore = symFile.revision();
  symFile.update((s: any) => { s.entries.push({ type: 'SYMLINK_WRITE', at: 100, dispatch_id: null }); });
  const realRevAfterSymWrite = x.bridge.journal.revision();

  // Check if symlink stale write breaks real handle
  const probeSymlinkStaleWrite = (() => {
    const f = fixture();
    const realHandle = f.bridge.journal;
    const alias = join(f.dir, 'journal-alias.json');
    symlinkSync(realHandle.path, alias);
    const aliasHandle = new StateFile(alias);
    // update() on realHandle sees aliasHandle write as invisible revision bump!
    let sawChanged = false;
    try {
      realHandle.update((s: any) => {
        aliasHandle.update((a: any) => { a.entries.push({ type: 'ALIAS_CONFLICT', at: 100, dispatch_id: null }); });
        s.entries.push({ type: 'OVERWRITE_VIA_SYMLINK_DESYNC', at: 100, dispatch_id: null });
      });
    } catch (e) {
      if (e instanceof StateChanged) sawChanged = true;
    }
    return {
      alias_revision_before: symRevBefore,
      real_revision_unchanged_after_alias_write: realRev === realRevAfterSymWrite,
      real_handle_detected_alias_nested_write: sawChanged,
      alias_entry_clobbered: !realHandle.read().entries.some((e: any) => e.type === 'ALIAS_CONFLICT'),
    };
  })();

  assert.ok(existsSync(x.bridge.journal.path));
  assert.ok(inst);
  probes.T08_recovery_and_scope_rv10 = {
    before_write_preserves_bytes: true,
    conditional_reject_preserves_bytes: true,
    after_commit_persists_fact_across_reopen: true,
    probe_f07c_symlink_revision_desync: probeSymlinkStaleWrite,
  };
  assert.equal(probeSymlinkStaleWrite.alias_entry_clobbered, true);
});
