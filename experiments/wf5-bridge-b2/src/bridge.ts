import { attemptKey, fingerprint, globalKey, id, policy, resource, stageKey, terminal, validateTask } from './model.ts';
import type { Authorization, Execution, Measurement, Stop, Task } from './model.ts';
import { matches, projectionReason } from './core.ts';
import type { Projection, SyntheticCore } from './core.ts';
import { StateChanged, StateFile } from './store.ts';
import type { WriteFault } from './store.ts';
import { IntakeDenied, instanceMatches, stopProofMatches } from './runtime.ts';
import type { Idempotency, Instance, LaunchFault, MockRuntimeAdapter, StopProof } from './runtime.ts';
import { eventUsable } from './events.ts';
import { jsonValue } from './interfaces.ts';
import type { EventSources, NativeEvent } from './events.ts';
import { verifyCheckpoint } from './checkpoint.ts';
import type { CheckpointReader, EngineeringCheckpoint, TrustedCandidate } from './checkpoint.ts';
import { dshDescriptor, effectiveDshExecutionEligibility } from './dsh/capabilities.ts';
import { requiresTransportProof } from './dsh/events.ts';
import type { DshRequestResponses } from './dsh/events.ts';
import type { DshCapabilityEvidence, DshCapabilitySources } from './dsh/capabilities.ts';

type Resolution = 'SUBMISSION_UNKNOWN'|'MATCHED'|'NOT_STARTED_CONFIRMED';
type Intent = { task: Task; fingerprint: string; execution: Execution; stop: Stop; resolution: Resolution;
  instance: Instance | null; stop_proof: StopProof | null; conflict: boolean; reconciled: boolean;
  replay_used: boolean; entry_path: 'START'|'RESUME'; sequence: number; terminals: Execution[]; issue_refs: string[] };
type Entry = { type: string; at: number; dispatch_id: string | null; detail?: unknown };
type Journal = { intents: Intent[]; entries: Entry[];
  events: { event: NativeEvent | null; disposition: string; source_ref: string | null; submission?: 1 | null }[]; recovery_count: number };
type Controls = { trustedCandidate: (dispatch: string) => TrustedCandidate | null;
  eventSources: Pick<EventSources,'reference'>; clock: () => number; authorization: (ref: string) => Authorization | undefined;
  admission: (t: Task, action: Authorization['actions'][number]) => boolean;
  resources: () => { quota: Measurement | null; cost: Measurement | null };
  revision: () => number;
  dshAuthority?: DshCapabilitySources;
  dshTransport?: DshRequestResponses;
  dshCapabilities?: (task: Task) => DshCapabilityEvidence | undefined;
  resolveIssue: (issue: string) => { project_id: string; logical_task_id: string } | null };
const pinnedControls = new WeakMap<Controls, Pick<Controls,'revision'|'eventSources'|'dshAuthority'|'dshTransport'>>();
type Result = { status: string; instance_id?: string };
type Fault = { journal?: WriteFault; launch?: LaunchFault; crash?: 'after-intent'|'after-submit' };

function bindingMatches(binding: NativeEvent['binding'], task: Task) {
  return !!binding && binding.project_id === task.project_id && binding.logical_task_id === task.logical_task_id
    && binding.stage === task.stage && binding.attempt === task.attempt
    && binding.ownership_version === task.owner_version && binding.dispatch_id === task.dispatch_id;
}

function unresolvedEvidence(s: Journal, row: Intent) {
  return s.events.some(x => x.event && x.source_ref && x.event.observation.source_ref === x.source_ref
    && bindingMatches(x.event.binding,row.task) && (x.disposition === 'PENDING_INSTANCE_ASSOCIATION'
      || (!row.instance && x.disposition === 'HISTORY_STALE'
        && (terminal(x.event.semantics) || x.event.identity_correlation === 'CONFLICT'))));
}

function currentTerminalEvidence(row: Intent) {
  return [...new Set([row.execution,...row.terminals].filter(terminal))];
}


export class Bridge {
  journal: StateFile<Journal>;
  core: SyntheticCore;
  runtime: MockRuntimeAdapter;
  controls: Controls;
  #authority: Pick<Controls,'revision'|'eventSources'|'dshAuthority'|'dshTransport'>;
  constructor(path: string, core: SyntheticCore, runtime: MockRuntimeAdapter, controls: Controls, create = false) {
    this.journal = new StateFile(path, create ? { intents: [], entries: [], events: [], recovery_count: 0 } : undefined);
    this.core = core;
    this.runtime = runtime;
    this.controls = controls;
    this.#authority = pinnedControls.get(controls) ?? Object.freeze({
      revision:controls.revision,eventSources:controls.eventSources,
      dshAuthority:controls.dshAuthority,dshTransport:controls.dshTransport,
    });
    pinnedControls.set(controls,this.#authority);
    if (!create) this.journal.update(s => {
      s.recovery_count++;
      s.entries.push(this.entry('JOURNAL_REOPEN', null, { dispatches: s.intents.map(x => x.task.dispatch_id) }));
    });
  }
  entry(type: string, dispatch_id: string | null, detail?: unknown, at?: number): Entry {
    return { type, at: at ?? this.controls.clock(), dispatch_id, detail };
  }
  deny(reason: string, t?: Task, boundary?: { phase: string; action: string }) {
    this.journal.update(s => {
      const dispatch = id(t?.dispatch_id) ? t.dispatch_id : null;
      s.entries.push(this.entry('BLOCKED',dispatch,reason));
      if (boundary) s.entries.push(this.entry('AUTHORIZATION_BOUNDARY',dispatch,{...boundary,reason}));
    });
    return { status: reason };
  }
  find(dispatch: string) { return this.journal.read().intents.find(x => x.task.dispatch_id === dispatch) ?? null; }
  quota(t: Task) {
    const scope = JSON.stringify([t.provider,t.node,t.workspace]);
    const r = this.controls.resources();
    return { quota: resource(r.quota, this.controls.clock(), scope, 'slots'),
      cost: resource(r.cost, this.controls.clock(), scope, 'mock-unit') };
  }
  guard(t: Task, p: Projection | null, action: Authorization['actions'][number]) {
    if (!validateTask(t)) return 'INVALID_TASK_CONTRACT';
    const mapping = this.controls.resolveIssue(t.issue_ref);
    if (mapping?.project_id !== t.project_id || mapping?.logical_task_id !== t.logical_task_id) return 'ISSUE_MAPPING';
    return projectionReason(t, p, this.core, action === 'RELEASE' || action === 'CANCEL')
      ?? policy(t, this.controls.authorization(t.authorization_ref), action, this.controls.clock(), this.controls.resources())
      ?? (this.controls.admission(t,action) === true ? null : 'ADMISSION_BLOCKED')
      ?? this.dshAdmission(t,action);
  }

  private dshAdmission(t: Task, action: Authorization['actions'][number]) {
    if (t.provider !== dshDescriptor.provider_id || !['START','RESUME','REPLAY'].includes(action)) return null;
    const now = this.controls.clock();
    const scope = JSON.stringify([t.provider,t.node,t.workspace]);
    const measured = this.controls.resources();
    const quota = resource(measured.quota,now,scope,'slots').value;
    const cost = resource(measured.cost,now,scope,'mock-unit').value;
    const resourcesReady = quota !== null && quota >= 1
      && cost !== null && (t.max_cost === null || cost <= t.max_cost);
    const evidence = this.controls.dshCapabilities?.(t);
    return evidence && evidence.sources === this.#authority.dshAuthority
      && effectiveDshExecutionEligibility(now,action === 'RESUME' ? 'resume' : 'start',
        evidence,resourcesReady) ? null : 'DSH_EXECUTION_INELIGIBLE';
  }

  conflict(t: Task, detail: string) {
    this.journal.update(s => {
      const row = s.intents.find(x => x.task.dispatch_id === t.dispatch_id)!;
      row.conflict = true;
      s.entries.push(this.entry('CONFLICT', t.dispatch_id, detail));
    });
    return this.deny(detail, t);
  }

  start(t: Task, p: Projection | null, fault: Fault = {}): Result {
    return this.admit(t, p, null, fault);
  }
  private admissionGuard(t: Task, p: Projection | null, path: Intent['entry_path'], phase: string) {
    const actions = path === 'RESUME' ? ['RESUME','CHECKPOINT','START'] as const : ['START'] as const;
    for (const action of actions) {
      let reason: string | null;
      try { reason = this.guard(t,p,action); }
      catch { reason = 'AUTHORIZATION_CONTEXT_UNAVAILABLE'; }
      if (reason) return this.deny(reason,t,{phase,action});
    }
    return null;
  }

  resume(t: Task, p: Projection | null, cp: EngineeringCheckpoint, reader: CheckpointReader): Result {
    const denied = this.admissionGuard(t,p,'RESUME','BEFORE_CHECKPOINT_READ');
    if (denied) return denied;
    const predecessor = this.core.current(globalKey(t))?.predecessor;
    const old = predecessor && this.find(predecessor.dispatch_id);
    if (!old || old.conflict || this.core.grantFor(old.task)?.state !== 'RELEASED') {
      return this.deny('CHECKPOINT_PREDECESSOR', t);
    }
    let trusted: TrustedCandidate | null;
    try { trusted = this.controls.trustedCandidate(t.dispatch_id); }
    catch { return this.deny('CHECKPOINT_TRUST_UNAVAILABLE',t); }
    const verified = verifyCheckpoint(cp,old.task,t,trusted,reader,this.controls.clock());
    this.journal.update(s => s.entries.push(this.entry('CHECKPOINT_VERIFICATION', t.dispatch_id, verified)));
    if (verified.status !== 'VERIFIED') return this.deny(verified.status, t);
    return this.admit(t,p,old.task.dispatch_id,{});
  }
  private admit(t: Task, p: Projection | null, checkpointSource: string | null, fault: Fault): Result {
    const entryPath = checkpointSource === null ? 'START' : 'RESUME';
    const denied = this.admissionGuard(t,p,entryPath,'BEFORE_INTENT');
    if (denied) return denied;
    const previous = this.find(t.dispatch_id);
    if (previous) {
      if (previous.fingerprint !== fingerprint(t)) {
        const originalGrant = this.core.current(globalKey(previous.task));
        if (matches(originalGrant,previous.task) && originalGrant!.state !== 'RELEASED') {
          return this.conflict(t, 'DISPATCH_BINDING_CONFLICT');
        }
        return this.deny('HISTORICAL_DISPATCH_BOUND', t);
      }
      if (previous.conflict) return this.deny('UNRESOLVED_CONFLICT', t);
      this.journal.update(s => {
        const row = s.intents.find(x => x.task.dispatch_id === t.dispatch_id)!;
        if (!row.issue_refs.includes(t.issue_ref)) row.issue_refs.push(t.issue_ref);
        s.entries.push(this.entry('DUPLICATE_DISPATCH', t.dispatch_id));
      });
      return { status: 'DUPLICATE', instance_id: previous.instance?.id };
    }
    const predecessor = this.core.current(globalKey(t))!.predecessor;
    if (predecessor?.started && predecessor.dispatch_id !== checkpointSource) return this.deny('CHECKPOINT_REQUIRED', t);
    const journal = this.journal.read();
    if (journal.intents.some(x => attemptKey(x.task) === attemptKey(t))) return this.deny('ATTEMPT_ALREADY_BOUND', t);
    if (journal.intents.some(x => x.conflict && globalKey(x.task) === globalKey(t)
        && x.task.owner_version === t.owner_version)) return this.deny('UNRESOLVED_CONFLICT', t);
    try {
      this.journal.update(s => {
        s.intents.push({ task: t, fingerprint: fingerprint(t), execution: 'UNKNOWN', stop: 'NOT_REQUESTED',
          resolution: 'SUBMISSION_UNKNOWN', instance: null, stop_proof: null, conflict: false, reconciled: false,
          replay_used: false, entry_path: entryPath, sequence: -1, terminals: [], issue_refs: [t.issue_ref] });
        s.entries.push(this.entry('INTENT_DURABLE', t.dispatch_id, { fingerprint: fingerprint(t) }));
      }, fault.journal);
    } catch {
      try { return this.deny('INTENT_DURABILITY_UNCONFIRMED', t); }
      catch { return { status: 'INTENT_DURABILITY_UNCONFIRMED' }; }
    }
    if (fault.crash === 'after-intent') process.exit(71);
    const rechecked = this.admissionGuard(t,p,entryPath,'BEFORE_RUNTIME_SUBMIT');
    if (rechecked) return rechecked;
    return this.submit(t,p,entryPath,'INITIAL',fault);
  }
  private submit(t: Task, p: Projection | null, path: Intent['entry_path'],
    mode: 'INITIAL'|'NEVER_STARTED'|'IDEMPOTENT', fault: Fault = {}, proof: Idempotency | null = null): Result {
    const replay = mode !== 'INITIAL';
    const phase = replay ? 'BEFORE_REPLAY_SUBMIT' : 'BEFORE_RUNTIME_SUBMIT';
    const guard = () => {
      for (const action of [...(replay ? ['REPLAY'] as const : []),
        ...(path === 'RESUME' ? ['RESUME','CHECKPOINT','START'] as const : ['START'] as const)]) {
        const reason = this.guard(t,p,action);
        if (reason) throw new IntakeDenied(reason);
      }
    };
    let instance: Instance | null;
    let authorityChecked = false;
    try {
      instance = this.runtime.start(t,mode,fault.launch,() => {
        const core = this.core.store.revision();
        const ledger = this.runtime.ledger.revision();
        const journal = this.journal.revision();
        const authority = this.#authority.revision();
        const revocations = this.#authority.dshAuthority?.revision();
        const authorityCurrent = () => authority === this.#authority.revision()
          && revocations === this.#authority.dshAuthority?.revision();
        guard();
        if (mode === 'IDEMPOTENT' && !this.runtime.verifyIdempotency(t,proof)) throw new IntakeDenied('REPLAY_EVIDENCE');
        const stable = () => core === this.core.store.revision() && ledger === this.runtime.ledger.revision();
        if (!stable() || !authorityCurrent() || journal !== this.journal.revision()) throw new IntakeDenied('INTAKE_STATE_CHANGED');
        const state = this.journal.read();
        const row = state.intents.find(item => item.task.dispatch_id === t.dispatch_id);
        if (!row || row.fingerprint !== fingerprint(t) || row.conflict || row.replay_used || row.instance
          || (mode === 'NEVER_STARTED' ? row.resolution !== 'NOT_STARTED_CONFIRMED' : row.resolution !== 'SUBMISSION_UNKNOWN')
          || unresolvedEvidence(state,row)) throw new IntakeDenied('INTENT_INTAKE_BLOCKED');
        let acceptedAuthority = authorityCurrent;
        if (replay) {
          this.journal.update(s => {
            const record = s.intents.find(x => x.task.dispatch_id === t.dispatch_id)!;
            record.replay_used = true;
            record.execution = 'UNKNOWN';
            record.resolution = 'SUBMISSION_UNKNOWN';
            record.reconciled = false;
            s.entries.push(this.entry('REPLAY_ALLOWED', t.dispatch_id, {
              basis: mode === 'NEVER_STARTED' ? 'NOT_STARTED_CONFIRMED' : proof!.evidence_ref,
              authorization: t.authorization_ref }));
          }, undefined, () => stable() && authorityCurrent());
          // The permit remains consumed if interruption occurs after its commit.
          const version = this.#authority.revision();
          const history = this.#authority.dshAuthority?.revision();
          guard();
          acceptedAuthority = () => version === this.#authority.revision()
            && history === this.#authority.dshAuthority?.revision();
        }
        authorityChecked = stable() && acceptedAuthority() && this.journal.revision() === journal + Number(replay);
        return authorityChecked;
      });
    } catch (error) {
      if (error instanceof IntakeDenied) return this.deny(error.code,t,{phase,action:replay ? 'REPLAY' : 'START'});
      if (error instanceof StateChanged) return this.deny('INTAKE_STATE_CHANGED',t);
      return this.deny('RUNTIME_RESULT_UNKNOWN', t);
    }
    if (!authorityChecked) return this.deny('RUNTIME_RESULT_UNKNOWN',t);
    if (fault.crash === 'after-submit') process.exit(72);
    if (!instance) return this.deny('RUNTIME_RESULT_UNKNOWN', t);
    try { this.recordMatch(t, instance, false); }
    catch { return { status: 'RUNTIME_RESULT_UNKNOWN' }; }
    return { status: this.find(t.dispatch_id)!.conflict ? 'RECONCILIATION_CONFLICT' : instance.execution, instance_id: instance.id };
  }

  private recordMatch(t: Task, instance: Instance, reconciled: boolean) {
    return this.journal.update(s => {
      const row = s.intents.find(x => x.task.dispatch_id === t.dispatch_id)!;
      if (!instanceMatches(instance,row.task)
          || (row.instance && (row.instance.id !== instance.id || row.instance.epoch !== instance.epoch))) {
        row.conflict = true;
        s.entries.push(this.entry('RUNTIME_MATCH_CONFLICT', t.dispatch_id, instance.id));
        return;
      }
      const associated = this.associatePending(s,row,instance);
      const terminals = currentTerminalEvidence(row);
      if (terminals.length > 1 || (terminal(instance.execution) && terminals.some(state => state !== instance.execution))) {
        row.conflict = true;
        s.entries.push(this.entry('RUNTIME_MATCH_CONFLICT', t.dispatch_id, instance.id));
        if (associated) {
          row.instance = instance;
          row.resolution = 'MATCHED';
          row.reconciled ||= reconciled;
        }
        this.recordTerminalConflict(s,row,instance,associated ? 'DEFERRED_ASSOCIATION' : 'RECONCILIATION');
        return;
      }
      row.instance = instance;
      row.resolution = 'MATCHED';
      row.reconciled ||= reconciled;
      if (!terminal(row.execution)) row.execution = instance.execution;
      if (terminal(instance.execution) && !row.terminals.includes(instance.execution)) row.terminals.push(instance.execution);
      s.entries.push(this.entry(reconciled ? 'RECONCILED_MATCH' : 'START_ACK', t.dispatch_id, instance.id));
    });
  }

  private associatePending(s: Journal, row: Intent, instance: Instance) {
    const current = this.core.current(globalKey(row.task));
    if (!matches(current,row.task) || current!.state === 'RELEASED') return false;
    let associated = false;
    for (const entry of s.events) {
      const event = entry.event;
      const pending = entry.disposition === 'PENDING_INSTANCE_ASSOCIATION';
      const historical = entry.disposition === 'HISTORY_STALE' && entry.source_ref !== null;
      if ((!pending && !historical) || !event || event.binding?.dispatch_id !== row.task.dispatch_id) continue;
      if (!eventUsable(event) || event.identity_correlation === 'UNKNOWN'
          || !entry.source_ref || entry.source_ref !== event.observation.source_ref
          || !bindingMatches(event.binding,row.task) || event.runtime_epoch !== instance.epoch
          || event.execution_instance_id !== instance.id
          || (event.identity_correlation !== 'CONFLICT' && !terminal(event.semantics))) {
        if (pending) entry.disposition = 'HISTORY_STALE';
        continue;
      }
      if (row.replay_used && (entry.submission == null || instance.submission == null)) {
        // Matching an ID and epoch alone leaves the submission provenance unresolved.
        if (pending || entry.submission === null) entry.disposition = 'PENDING_INSTANCE_ASSOCIATION';
        continue;
      }
      if ((entry.submission ?? 1) !== (instance.submission ?? 1)) {
        if (pending) entry.disposition = 'HISTORY_STALE';
        continue;
      }
      entry.disposition = 'ASSOCIATED_TERMINAL_EVIDENCE';
      if (event.identity_correlation === 'CONFLICT') {
        row.conflict = true;
        s.entries.push(this.entry('CONFLICT',row.task.dispatch_id,{reason:'TRUSTED_IDENTITY_CONFLICT',
          source_ref:entry.source_ref,event_id:event.native_event_id,evidence_refs:event.evidence_refs}));
      } else if (!row.terminals.includes(event.semantics)) row.terminals.push(event.semantics);
      associated = true;
    }
    return associated;
  }

  private recordTerminalConflict(s: Journal, row: Intent, instance: Instance, phase: string,
    incoming?: { event: NativeEvent; source_ref: string }) {
    row.conflict = true;
    const evidence = s.events.filter(entry => entry.event && entry.source_ref
      && !entry.disposition.startsWith('HISTORY_') && entry.disposition !== 'PENDING_INSTANCE_ASSOCIATION'
      && bindingMatches(entry.event.binding,row.task) && entry.event.runtime_epoch === instance.epoch
      && entry.event.execution_instance_id === instance.id && terminal(entry.event.semantics));
    if (incoming) evidence.push({ ...incoming, disposition: 'TERMINAL_OR_EVENT_CONFLICT' });
    s.entries.push(this.entry('TERMINAL_EVIDENCE_CONFLICT',row.task.dispatch_id,{
      phase, binding: row.fingerprint, instance_id: instance.id, runtime_epoch: instance.epoch,
      projected: row.execution, terminals: [...new Set([...currentTerminalEvidence(row),
        ...(incoming ? [incoming.event.semantics] : [])])], ledger: instance.execution,
      events: evidence.map(entry => ({ source_ref: entry.source_ref, id: entry.event!.native_event_id,
        execution: entry.event!.semantics, evidence_refs: entry.event!.evidence_refs })),
    }));
  }

  reconcile(dispatch: string, lookupUnavailable = false): Result {
    const row = this.find(dispatch);
    if (!row) return this.deny('INTENT_MISSING');
    const revision = this.runtime.ledger.revision();
    const result = this.runtime.reconcile(row.task, lookupUnavailable);
    if (revision !== this.runtime.ledger.revision()) return { status:'UNKNOWN' };
    if (result.kind === 'CONFLICT') return this.conflict(row.task,'RECONCILIATION_CONFLICT');
    if (result.kind === 'MATCHED') {
      this.recordMatch(row.task,result.instance,true);
      return { status: this.find(dispatch)!.conflict ? 'RECONCILIATION_CONFLICT' : 'MATCHED', instance_id: result.instance.id };
    }
    const latest = this.journal.read();
    const active = latest.intents.find(x => x.task.dispatch_id === dispatch)!;
    if (result.kind === 'NOT_STARTED_CONFIRMED') {
      if (active.instance) return this.conflict(row.task,'RECONCILIATION_CONFLICT');
      if (active.conflict || unresolvedEvidence(latest,active)) {
        this.journal.update(s => {
          const record = s.intents.find(x => x.task.dispatch_id === dispatch)!;
          record.execution = 'UNKNOWN';
          record.reconciled = false;
          record.resolution = 'SUBMISSION_UNKNOWN';
          s.entries.push(this.entry('RECONCILED_PENDING_EVIDENCE',dispatch,result.evidence_ref));
        });
        return { status:'PENDING_EVIDENCE_UNRESOLVED' };
      }
    }
    this.journal.update(s => {
      const current = s.intents.find(x => x.task.dispatch_id === dispatch)!;
      if (result.kind === 'NOT_STARTED_CONFIRMED') {
        current.resolution = result.kind;
        current.execution = 'NOT_STARTED';
        current.reconciled = true;
      }
      s.entries.push(this.entry('RECONCILED_' + result.kind, dispatch,
        result.kind === 'NOT_STARTED_CONFIRMED' ? result.evidence_ref : null));
    });
    return { status: result.kind };
  }

  replay(t: Task, p: Projection | null, proof: Idempotency | null, lookupUnavailable = false): Result {
    const denied = this.guard(t,p,'REPLAY');
    if (denied) return this.deny(denied,t,{phase:'BEFORE_REPLAY',action:'REPLAY'});
    const row = this.find(t.dispatch_id);
    if (!row || row.fingerprint !== fingerprint(t) || row.conflict || row.replay_used || row.instance) {
      return this.deny('REPLAY_BINDING_OR_STATE',t);
    }
    const entryPath = row.entry_path ?? 'RESUME';
    const eligible = this.admissionGuard(t,p,entryPath,'BEFORE_REPLAY');
    if (eligible) return eligible;
    const outcome = this.reconcile(t.dispatch_id,lookupUnavailable);
    const never = outcome.status === 'NOT_STARTED_CONFIRMED';
    const native = outcome.status === 'UNKNOWN' && this.runtime.verifyIdempotency(t,proof);
    if (!never && !native) return this.deny('REPLAY_EVIDENCE',t);
    const rechecked = this.guard(t,p,'REPLAY');
    if (rechecked) return this.deny(rechecked,t,{phase:'BEFORE_REPLAY_SUBMIT',action:'REPLAY'});
    const launchGuard = this.admissionGuard(t,p,entryPath,'BEFORE_REPLAY_SUBMIT');
    if (launchGuard) return launchGuard;
    return this.submit(t,p,entryPath,never ? 'NEVER_STARTED' : 'IDEMPOTENT',{},proof);
  }

  cancel(dispatch: string, p: Projection | null, accepted: boolean) {
    const row = this.find(dispatch);
    if (!row?.instance || !matches(this.core.current(globalKey(row.task)),row.task)
        || this.core.current(globalKey(row.task))?.state === 'RELEASED') return this.deny('CURRENT_INSTANCE_REQUIRED');
    const denied = this.guard(row.task,p,'CANCEL');
    if (denied) return this.deny(denied,row.task);
    const response = this.runtime.cancel(row.instance.id,accepted);
    this.journal.update(s => {
      s.intents.find(x => x.task.dispatch_id === dispatch)!.stop = 'CANCEL_REQUESTED';
      s.entries.push(this.entry('CANCEL_REQUESTED',dispatch,response));
    });
    return { status: response };
  }
  verify_stop(dispatch: string) {
    const row = this.find(dispatch);
    if (!row?.instance) return this.deny('BOUND_INSTANCE_REQUIRED');
    const revision = this.runtime.ledger.revision();
    const proof = this.runtime.verify_stop(row.instance.id);
    if (revision !== this.runtime.ledger.revision() || proof.epoch !== row.instance.epoch) { proof.status = 'STOP_UNKNOWN'; proof.evidence_ref = null; }
    this.journal.update(s => {
      const record = s.intents.find(x => x.task.dispatch_id === dispatch)!;
      record.stop = proof.status;
      record.stop_proof = proof;
      s.entries.push(this.entry('STOP_OBSERVED',dispatch,proof));
    });
    return { status: proof.status };
  }

  releaseEvidence(t: Task, p: Projection | null) {
    const journalRevision = this.journal.revision();
    const ledgerRevision = this.runtime.ledger.revision();
    const coreRevision = this.core.store.revision();
    const authorityRevision = this.#authority.revision();
    const currentRuntimeAndCore = () => ledgerRevision === this.runtime.ledger.revision()
      && coreRevision === this.core.store.revision() && authorityRevision === this.#authority.revision();
    const current = (revision: number) => revision === this.journal.revision() && currentRuntimeAndCore();
    const denied = this.guard(t,p,'RELEASE');
    const row = this.find(t.dispatch_id);
    if (denied || !row || row.fingerprint !== fingerprint(t) || !row.reconciled || row.conflict) {
      this.deny(denied ?? 'RELEASE_EVIDENCE_INCOMPLETE', t);
      return null;
    }
    const independent = this.runtime.reconcile(row.task);
    const not_started = row.resolution === 'NOT_STARTED_CONFIRMED';
    const instance = independent.kind === 'MATCHED' && row.instance && instanceMatches(independent.instance,row.task)
      && independent.instance.id === row.instance.id && independent.instance.epoch === row.instance.epoch
      ? independent.instance : null;
    const proof = instance ? this.runtime.verify_stop(instance.id) : null;
    if (!current(journalRevision)) return null;

    let fact: { execution: Execution; terminals: Execution[] } | null = null;
    try {
      this.journal.update(s => {
        const live = s.intents.find(intent => intent.task.dispatch_id === t.dispatch_id)!;
        if (instance) this.associatePending(s,live,instance);
        const terminals = currentTerminalEvidence(live);
        if (instance && (terminals.length > 1
            || (terminal(instance.execution) && terminals.some(state => state !== instance.execution)))) {
          this.recordTerminalConflict(s,live,instance,'RELEASE_EVIDENCE');
        }
        const matched = instance && terminal(live.execution) && live.execution === instance.execution
          && live.stop === 'STOP_CONFIRMED' && stopProofMatches(live.stop_proof,instance) && stopProofMatches(proof,instance);
        if (live.conflict || unresolvedEvidence(s,live)
            || (not_started ? independent.kind !== 'NOT_STARTED_CONFIRMED' : !matched)) {
          s.entries.push(this.entry('BLOCKED',t.dispatch_id,'RELEASE_EVIDENCE_INCOMPLETE'));
          return;
        }
        fact = { execution:live.execution, terminals };
        s.entries.push(this.entry('RELEASE_EVIDENCE_SUBMITTED',t.dispatch_id,
          { not_started, stop_ref:proof?.evidence_ref }));
      }, undefined, () => current(journalRevision));
    } catch (error) {
      if (error instanceof StateChanged) return null;
      throw error;
    }
    if (!fact || !current(journalRevision+1)) return null;
    return { task:row.task, reconciled:true, conflict:false, permissions_ok:true, not_started,
      instance_id:instance?.id ?? null, runtime_epoch:instance?.epoch ?? null, proof,
      ...(fact as { execution: Execution; terminals: Execution[] }),
      current:() => current(journalRevision+1),
      stillAuthorized:() => this.guard(t,p,'RELEASE') === null };
  }

  private sourceReference(source: object | null, event: NativeEvent, task: Task) {
    if (requiresTransportProof(event) && !this.#authority.dshTransport?.verifies(event)) return null;
    return this.#authority.eventSources.reference(source,event,task);
  }

  consume(event: NativeEvent, source: object | null = null): Result {
    let status = 'HISTORY_UNCORRELATED';
    let sourceRef: string | null = null;
    const before = this.find(event?.binding?.dispatch_id ?? '');
    const pendingIdentity = before && !before.instance && eventUsable(event)
      && event.identity_correlation === 'CONFLICT' && bindingMatches(event.binding,before.task)
      && this.sourceReference(source,event,before.task);
    const ledger = this.runtime.ledger.revision();
    const observed = pendingIdentity ? this.runtime.reconcile(before!.task) : null;
    const at = this.controls.clock();
    this.journal.update(s => {
      const row = s.intents.find(x => x.task.dispatch_id === event?.binding?.dispatch_id);
      const binding = event?.binding;
      const current = row && this.core.current(globalKey(row.task));
      if (eventUsable(event) && row && binding && matches(current,row.task)
          && current!.state !== 'RELEASED'
          && bindingMatches(binding,row.task)) {
        sourceRef = this.sourceReference(source,event,row.task);
        let instance = row.instance;
        if (sourceRef && !instance && observed?.kind === 'MATCHED' && ledger === this.runtime.ledger.revision()
            && instanceMatches(observed.instance,row.task)) instance = observed.instance;
        if (!sourceRef) {
          status = 'HISTORY_UNVERIFIED_SOURCE';
        } else if (!instance && (row.resolution === 'SUBMISSION_UNKNOWN' || row.resolution === 'NOT_STARTED_CONFIRMED')
            && (event.identity_correlation === 'CONFLICT' || terminal(event.semantics))) {
          status = 'PENDING_INSTANCE_ASSOCIATION';
          row.execution = 'UNKNOWN';
          row.resolution = 'SUBMISSION_UNKNOWN';
          row.reconciled = false;
        } else if (!instance || event.runtime_epoch !== instance.epoch || event.execution_instance_id !== instance.id) {
          status = 'HISTORY_STALE';
        } else if (event.identity_correlation === 'CONFLICT') {
          status = 'TRUSTED_IDENTITY_CONFLICT';
          row.conflict = true;
          s.entries.push(this.entry('CONFLICT',row.task.dispatch_id,{reason:status,source_ref:sourceRef,
            event_id:event.native_event_id,evidence_refs:event.evidence_refs},at));
        } else {
          const previous = s.events.find(x => !x.disposition.startsWith('HISTORY_') && x.source_ref === sourceRef
            && x.event?.binding?.dispatch_id === binding.dispatch_id && x.event.native_event_id === event.native_event_id
            && x.event.runtime_epoch === event.runtime_epoch && x.event.execution_instance_id === event.execution_instance_id);
          const identityFields = (e: NativeEvent) => [e.native_sequence,e.semantics,e.raw_status,e.session_id,
            e.message_id,e.turn_id,e.lineage,e.launch_observation,e.stop_observation];
          status = 'APPLIED';
          const contradictory = terminal(event.semantics) && row.terminals.some(x => x !== event.semantics);
          if (previous && JSON.stringify(identityFields(previous.event!)) === JSON.stringify(identityFields(event))) {
            status = 'DUPLICATE_EVENT';
          } else if (previous || contradictory) {
            status = 'TERMINAL_OR_EVENT_CONFLICT';
            row.conflict = true;
            s.entries.push(this.entry('CONFLICT', row.task.dispatch_id, status,at));
            if (contradictory && terminal(instance.execution) && instance.execution !== event.semantics) {
              this.recordTerminalConflict(s,row,instance,'EVENT',{ event, source_ref: sourceRef });
            }
          } else {
            if (terminal(event.semantics)) row.terminals.push(event.semantics);
            if (event.native_sequence! <= row.sequence || terminal(row.execution) || event.semantics === 'UNKNOWN') {
              status = 'IGNORED_ORDER_OR_REGRESSION';
            } else {
              row.execution = event.semantics;
              row.sequence = event.native_sequence!;
            }
          }
        }
      } else if (eventUsable(event)) {
        status = 'HISTORY_STALE';
        if (row?.instance && bindingMatches(event.binding,row.task)
            && this.core.grantFor(row.task)?.state === 'RELEASED'
            && event.execution_instance_id === row.instance.id && event.runtime_epoch === row.instance.epoch
            && (event.identity_correlation === 'CONFLICT'
              || (terminal(event.semantics) && currentTerminalEvidence(row).some(state => state !== event.semantics)))) {
          sourceRef = this.sourceReference(source,event,row.task);
          if (sourceRef) s.entries.push(this.entry('POST_RELEASE_CONTRADICTION',row.task.dispatch_id,
            { event_id:event.native_event_id, source_ref:sourceRef, evidence_refs:event.evidence_refs },at));
        }
      }
      const pending = status === 'PENDING_INSTANCE_ASSOCIATION';
      s.events.push({ event: jsonValue(event) ? event : null, disposition: status, source_ref: sourceRef,
        ...(pending ? { submission:row?.replay_used ? null : 1 as const } : {}) });
    });
    return { status };
  }

  observeCoreDecision(dispatch: string) {
    const row = this.find(dispatch);
    const grant = row && this.core.grantFor(row.task);
    if (!grant || grant.state !== 'RELEASED' || !grant.release_ref) return false;
    this.journal.update(s => {
      if (!s.entries.some(e => e.type === 'CORE_RELEASE_OBSERVED' && e.dispatch_id === dispatch)) {
        s.entries.push(this.entry('CORE_RELEASE_OBSERVED',dispatch,grant.release_ref));
      }
    });
    return true;
  }

  receipt(dispatch: string) {
    const row = this.find(dispatch);
    if (!row) return null;
    const t = row.task;
    const grant = this.core.grantFor(t);
    return { issue_refs: row.issue_refs, global_key: globalKey(t), stage_key: stageKey(t), attempt_key: attemptKey(t),
      dispatch_id: dispatch, input_sha: t.input_sha, candidate_commit_sha: t.candidate_commit_sha,
      authorization_ref: t.authorization_ref, acceptance_ref: t.acceptance_ref, ownership_version: t.owner_version,
      execution: row.execution, stop_observation: row.stop, ownership: grant?.state ?? null, core_release_ref: grant?.release_ref ?? null,
      conflict: row.conflict, resolution: row.resolution, instance_id: row.instance?.id ?? null,
      native_run_id: row.instance?.run_id ?? null, runtime_epoch: row.instance?.epoch ?? null,
      stop_evidence: row.stop_proof,
      evidence: this.journal.read().entries.filter(e => e.dispatch_id === dispatch) };
  }
  metrics() {
    const s = this.journal.read();
    return { ...this.runtime.metrics(), blocked_operation_count: s.entries.filter(e => e.type === 'BLOCKED').length,
      journal_recovery_count: s.recovery_count };
  }
}
