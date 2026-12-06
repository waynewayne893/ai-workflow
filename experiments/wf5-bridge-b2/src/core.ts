import { globalKey, stageKey, positive, terminal } from './model.ts';
import type { Identity, Task } from './model.ts';
import type { MockRuntimeAdapter, StopProof } from './runtime.ts';
import { StateFile } from './store.ts';

export type Grant = Identity & { version: number; state: 'HELD'|'RELEASE_PENDING'|'RELEASED';
  predecessor: { dispatch_id: string; started: boolean } | null; release_ref: string | null };
type CoreState = { grants: Grant[]; history: Grant[]; stage_attempts: Record<string,number> };
type ReleaseEvidence = { task: Task; reconciled: boolean; conflict: boolean; permissions_ok: boolean;
  not_started: boolean; instance_id: string | null; proof: StopProof | null };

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
    if (!e || !e.reconciled || e.conflict || !e.permissions_ok) return false;
    const { task: t } = e;
    const independent = runtime.reconcile(t);
    const notStarted = e.not_started && independent.kind === 'NOT_STARTED_CONFIRMED';
    const started = !e.not_started && independent.kind === 'MATCHED' && terminal(independent.instance.execution)
      && independent.instance.id === e.instance_id && independent.instance.epoch === e.proof?.epoch
      && e.proof.status === 'STOP_CONFIRMED' && !!e.proof.evidence_ref
      && runtime.verify_stop(independent.instance.id).status === 'STOP_CONFIRMED';
    if (!notStarted && !started) return false;
    let released = false;
    this.store.update(s => {
      const grant = s.grants.find(x => globalKey(x) === globalKey(t));
      if (!matches(grant, t) || grant!.state === 'RELEASED') return;
      grant!.state = 'RELEASED';
      grant!.predecessor = { dispatch_id: t.dispatch_id, started };
      grant!.release_ref = 'core:release:' + t.dispatch_id + ':' + grant!.version;
      released = true;
    });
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
