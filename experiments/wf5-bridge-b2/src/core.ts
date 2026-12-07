import { globalKey, stageKey, positive, terminal } from './model.ts';
import type { Execution, Identity, Task } from './model.ts';
import { instanceMatches, stopProofMatches } from './runtime.ts';
import type { MockRuntimeAdapter, StopProof } from './runtime.ts';
import { StateChanged, StateFile } from './store.ts';

export type Grant = Identity & { version: number; state: 'HELD'|'RELEASE_PENDING'|'RELEASED';
  predecessor: { dispatch_id: string; started: boolean } | null; release_ref: string | null };
type ReleaseConflict = { key: string; version: number; dispatch_id: string; instance_id: string;
  runtime_epoch: string; projected: Execution; terminals: Execution[]; independent: Execution };
type CoreState = { grants: Grant[]; history: Grant[]; stage_attempts: Record<string,number>;
  release_conflicts?: ReleaseConflict[] };
type ReleaseEvidence = { task: Task; reconciled: boolean; conflict: boolean; permissions_ok: boolean;
  not_started: boolean; instance_id: string | null; runtime_epoch: string | null; proof: StopProof | null;
  execution: Execution; terminals: Execution[]; current: () => boolean; stillAuthorized: () => boolean };

export class SyntheticCore {
  store: StateFile<CoreState>;
  constructor(path: string, create = false) {
    this.store = new StateFile(path, create ? { grants: [], history: [], stage_attempts: {} } : undefined);
  }
  current(key: string) { return this.store.read().grants.find(x => globalKey(x) === key) ?? null; }

  grantFor(t: Task) {
    const s = this.store.read();
    return [...s.grants,...s.history].find(g => matches(g,t)) ?? null;
  }

  claim(t: Identity): Grant | null {
    let result: Grant | null = null;
    this.store.update(s => {
      const index = s.grants.findIndex(x => globalKey(x) === globalKey(t));
      const current = s.grants[index];
      if (current && (current.state !== 'RELEASED' || !current.predecessor)) return;
      // Successor lineage is carried by Core's release record, never caller-supplied.
      if (!positive(t.attempt) || t.attempt !== (s.stage_attempts[stageKey(t)] ?? 0) + 1) return;
      const grant: Grant = { project_id: t.project_id, logical_task_id: t.logical_task_id, stage: t.stage,
        attempt: t.attempt, node: t.node, version: (current?.version ?? 0) + 1, state: 'HELD',
        predecessor: current?.predecessor ?? null, release_ref: null };
      if (current) {
        s.history.push(current);
        s.grants[index] = grant;
      }
      else s.grants.push(grant);
      s.stage_attempts[stageKey(t)] = t.attempt;
      result = grant;
    });
    return result;
  }

  markReleasePending(t: Task) {
    this.store.update(s => {
      const grant = s.grants.find(x => globalKey(x) === globalKey(t));
      if (matches(grant, t) && grant!.state === 'HELD') grant!.state = 'RELEASE_PENDING';
    });
  }

  // Explicit fixture action. The Bridge supplies evidence and has no method that commits release.
  decideRelease(collectCurrentEvidence: () => ReleaseEvidence | null, runtime: MockRuntimeAdapter) {
    const e = collectCurrentEvidence();
    if (!e || !e.reconciled || e.conflict || !e.permissions_ok || !e.current()) return false;
    const runtimeVersion = runtime.ledger.revision();
    const current = () => e.current() && runtime.ledger.revision() === runtimeVersion;
    const { task: t } = e;
    const independent = runtime.reconcile(t);
    const instance = independent.kind === 'MATCHED' && instanceMatches(independent.instance,t)
      && independent.instance.id === e.instance_id && independent.instance.epoch === e.runtime_epoch
      ? independent.instance : null;
    const conflict = instance && terminal(instance.execution)
      && [e.execution,...e.terminals].some(state => terminal(state) && state !== instance.execution);
    const notStarted = e.not_started && independent.kind === 'NOT_STARTED_CONFIRMED'
      && e.execution === 'NOT_STARTED' && e.instance_id === null && e.runtime_epoch === null
      && e.terminals.length === 0;
    const started = !e.not_started && instance && terminal(instance.execution)
      && e.execution === instance.execution && e.terminals.every(state => state === instance.execution)
      && stopProofMatches(e.proof,instance) && stopProofMatches(runtime.verify_stop(instance.id),instance);
    if (!conflict && !notStarted && !started) return false;
    if (!current()) return false;
    let released = false;
    try { this.store.update(s => {
      const key = globalKey(t);
      const grant = s.grants.find(x => globalKey(x) === key);
      if (!matches(grant, t) || grant!.state === 'RELEASED'
          || s.release_conflicts?.some(x => x.key === key && x.version === t.owner_version)) return;
      if (conflict && instance) {
        (s.release_conflicts ??= []).push({ key, version: t.owner_version, dispatch_id: t.dispatch_id,
          instance_id: instance.id, runtime_epoch: instance.epoch, projected: e.execution,
          terminals: e.terminals, independent: instance.execution });
        return;
      }
      grant!.state = 'RELEASED';
      grant!.predecessor = { dispatch_id: t.dispatch_id, started: Boolean(started) };
      grant!.release_ref = 'core:release:' + t.dispatch_id + ':' + grant!.version;
      released = true;
    }, undefined, () => current() && e.stillAuthorized() && current()); }
    catch (error) {
      if (error instanceof StateChanged) return false;
      throw error;
    }
    return released;
  }
}

export function matches(g: Grant | undefined | null, t: Task) {
  return !!g && globalKey(g) === globalKey(t) && stageKey(g) === stageKey(t)
    && g.attempt === t.attempt && g.node === t.node && g.version === t.owner_version;
}

export type Projection = { grant: Grant; verified: boolean; conflict: boolean };
export function projectionReason(t: Task, p: Projection | null, core: SyntheticCore, release = false) {
  if (!p) return 'PROJECTION_MISSING';
  if (p.conflict) return 'PROJECTION_CONFLICT';
  if (!p.verified) return 'PROJECTION_UNVERIFIED';
  if (!matches(p.grant, t)) return 'PROJECTION_BINDING';
  const current = core.current(globalKey(t));
  if (!matches(current, t) || current!.state !== p.grant.state
      || current!.predecessor?.dispatch_id !== p.grant.predecessor?.dispatch_id
      || current!.predecessor?.started !== p.grant.predecessor?.started) return 'PROJECTION_STALE';
  return current!.state === 'HELD' || (release && current!.state === 'RELEASE_PENDING') ? null : 'OWNERSHIP_NOT_HELD';
}
