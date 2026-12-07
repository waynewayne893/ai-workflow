import { StateFile } from './store.ts';
import { fingerprint, globalKey, terminal } from './model.ts';
import type { Execution, Task } from './model.ts';

const SCOPES = ['instance','process_tree','background_jobs','child_agents','remote_runs','other_writers'] as const;
type Scope = typeof SCOPES[number];
type ScopeState = 'ACTIVE' | 'STOPPED' | 'UNKNOWN';
export type Instance = { id: string; epoch: string; run_id: string; dispatch_id: string; key: string;
  binding: string; submission?: 1 | 2; execution: Execution; activity: Record<Scope, ScopeState> };
type Ledger = { requests: { dispatch: string; key: string; binding: string; replay: boolean }[];
  instances: Instance[]; pending: { dispatch: string; binding: string }[];
  sealed: { dispatch: string; binding: string }[]; idempotency: Idempotency[]; maxima: Record<string,number> };
export class IntakeDenied extends Error {
  code: string;
  constructor(code: string) { super(code); this.code = code; }
}
export type LaunchFault = 'response-lost' | 'in-flight' | 'drop-before-runtime';
export type StopProof = { status: 'STOP_CONFIRMED' | 'STOP_UNKNOWN'; instance_id: string;
  epoch: string | null; scopes: Partial<Record<Scope, ScopeState>>; observed_at: number; evidence_ref: string | null };
export function instanceMatches(instance: Instance, task: Task) {
  return instance.dispatch_id === task.dispatch_id && instance.key === globalKey(task)
    && instance.binding === fingerprint(task);
}

export function stopProofMatches(proof: StopProof | null, instance: Instance) {
  return !!proof && proof.instance_id === instance.id && proof.epoch === instance.epoch
    && proof.status === 'STOP_CONFIRMED' && !!proof.evidence_ref
    && SCOPES.every(scope => proof.scopes?.[scope] === 'STOPPED');
}

export type Idempotency = { adapter_version: string; entrance: string; provider: string; dispatch_id: string;
  binding: string; valid_from: number; valid_until: number; verified: boolean; evidence_ref: string };

export class MockRuntimeAdapter {
  ledger: StateFile<Ledger>;
  clock: () => number;
  static version = 'mock-runtime/0.2';
  constructor(path: string, clock: () => number, create = false) {
    this.ledger = new StateFile(path, create ? { requests: [], instances: [], pending: [],
      sealed: [], idempotency: [], maxima: {} } : undefined);
    this.clock = clock;
  }

  health() { return { availability: 'AVAILABLE', source: 'synthetic-ledger' }; }
  status(instanceId: string) { return this.ledger.read().instances.find(x => x.id === instanceId) ?? null; }
  checkpoint(instanceId: string) {
    const row = this.status(instanceId);
    return row ? { kind: 'RUNTIME', epoch: row.epoch, instance_id: row.id, portable: false } : null;
  }
  receipt(instanceId: string) { return this.status(instanceId); }

  start(t: Task, mode: 'INITIAL'|'NEVER_STARTED'|'IDEMPOTENT', fault?: LaunchFault,
    authorize?: () => boolean): Instance | null {
    const binding = fingerprint(t);
    const key = globalKey(t);
    let result: Instance | null = null;
    this.ledger.update(state => {
      state.requests.push({ dispatch: t.dispatch_id, key, binding, replay: mode !== 'INITIAL' });
      const existing = state.instances.find(x => x.dispatch_id === t.dispatch_id);
      const pending = state.pending.find(x => x.dispatch === t.dispatch_id);
      const sealed = state.sealed.find(x => x.dispatch === t.dispatch_id);
      if (existing) {
        if (mode === 'IDEMPOTENT' && existing.binding === binding) result = existing;
        return;
      }
      if (pending || (mode === 'NEVER_STARTED' ? sealed?.binding !== binding : !!sealed)) return;
      if (fault === 'drop-before-runtime') return;
      if (fault === 'in-flight') {
        state.pending.push({ dispatch: t.dispatch_id, binding });
        return;
      }
      const n = state.instances.length + 1;
      const activity = Object.fromEntries(SCOPES.map(k => [k, 'ACTIVE'])) as Instance['activity'];
      const instance: Instance = { id: 'instance-' + n, epoch: 'epoch-1', run_id: 'run-' + n,
        dispatch_id: t.dispatch_id, key, binding, submission: mode === 'INITIAL' ? 1 : 2, execution: 'RUNNING', activity };
      state.instances.push(instance);
      const active = state.instances.filter(x => x.key === key && SCOPES.some(s => x.activity[s] !== 'STOPPED')).length;
      state.maxima[key] = Math.max(state.maxima[key] ?? 0, active);
      result = instance;
    }, undefined, () => {
      if (!authorize) throw new IntakeDenied('INTENT_INTAKE_BLOCKED');
      return authorize();
    });
    return fault === 'response-lost' ? null : result;
  }

  // A fixture operator supplies affirmative ingress closure. An empty lookup alone never calls this.
  sealUnstarted(t: Task, isolatedSenderClosed: boolean) {
    const binding = fingerprint(t);
    if (!isolatedSenderClosed) return false;
    let sealed = false;
    this.ledger.update(state => {
      if (state.pending.some(x => x.dispatch === t.dispatch_id)
          || state.instances.some(x => x.dispatch_id === t.dispatch_id)) return;
      const existing = state.sealed.find(x => x.dispatch === t.dispatch_id);
      if (existing && existing.binding !== binding) return;
      if (!existing) state.sealed.push({ dispatch: t.dispatch_id, binding });
      sealed = true;
    });
    return sealed;
  }

  reconcile(t: Task, lookupUnavailable = false) {
    if (lookupUnavailable) return { kind: 'UNKNOWN' as const };
    const s = this.ledger.read();
    const binding = fingerprint(t);
    const instance = s.instances.find(x => x.dispatch_id === t.dispatch_id);
    if (instance) return instance.binding === binding ? { kind: 'MATCHED' as const, instance }
      : { kind: 'CONFLICT' as const };
    if (s.pending.some(x => x.dispatch === t.dispatch_id)) return { kind: 'UNKNOWN' as const };
    const sealed = s.sealed.find(x => x.dispatch === t.dispatch_id);
    if (sealed) return sealed.binding === binding ? { kind: 'NOT_STARTED_CONFIRMED' as const,
      evidence_ref: 'ledger:sealed:' + t.dispatch_id } : { kind: 'CONFLICT' as const };
    return { kind: 'UNKNOWN' as const };
  }

  registerIdempotency(proof: Idempotency) {
    this.ledger.update(s => s.idempotency.push(proof));
  }

  verifyIdempotency(t: Task, proof: Idempotency | null) {
    const now = this.clock();
    return !!proof?.verified && proof.adapter_version === MockRuntimeAdapter.version
      && proof.entrance === t.entrance && proof.provider === t.provider && proof.dispatch_id === t.dispatch_id
      && proof.binding === fingerprint(t) && Number.isSafeInteger(proof.valid_from)
      && Number.isSafeInteger(proof.valid_until) && proof.valid_from <= now && now < proof.valid_until
      && !!proof.evidence_ref && this.ledger.read().idempotency.some(known =>
        known.evidence_ref === proof.evidence_ref && known.verified === proof.verified
        && known.adapter_version === proof.adapter_version && known.entrance === proof.entrance
        && known.provider === proof.provider && known.dispatch_id === proof.dispatch_id
        && known.binding === proof.binding && known.valid_from === proof.valid_from && known.valid_until === proof.valid_until);
  }

  cancel(instanceId: string, accept: boolean) {
    return this.status(instanceId) && accept ? 'ACCEPTED' : 'REJECTED';
  }

  // Only tests call this to update the independent observation source.
  observe(instanceId: string, execution: Execution, activity: Partial<Record<Scope,ScopeState>>) {
    this.ledger.update(s => {
      const x = s.instances.find(row => row.id === instanceId);
      if (!x) throw new Error('UNKNOWN_INSTANCE');
      if (terminal(x.execution) && x.execution !== execution) throw new Error('FIXTURE_TERMINAL_CONFLICT');
      x.execution = execution;
      Object.assign(x.activity, activity);
    });
  }

  verify_stop(instanceId: string): StopProof {
    const x = this.status(instanceId);
    const complete = !!x && SCOPES.every(scope => x.activity[scope] === 'STOPPED');
    return { status: complete ? 'STOP_CONFIRMED' : 'STOP_UNKNOWN', instance_id: instanceId,
      epoch: x?.epoch ?? null, scopes: x?.activity ?? {}, observed_at: this.clock(),
      evidence_ref: complete ? 'ledger:stopped:' + instanceId : null };
  }

  metrics() {
    const s = this.ledger.read();
    return { start_request_count: s.requests.length, created_instance_count: s.instances.length,
      active_instance_count: s.instances.filter(x => SCOPES.some(k => x.activity[k] !== 'STOPPED')).length,
      max_concurrent_instances: Math.max(0, ...Object.values(s.maxima)), max_by_key: s.maxima,
      side_effect_count: s.instances.length,
      dispatch_instances: s.instances.map(x => x.dispatch_id) };
  }
}
