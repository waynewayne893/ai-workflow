import { createHash } from 'node:crypto';
import { INPUT_SHA } from './capabilities.ts';

export type Identity = { project_id: string; logical_task_id: string; stage: string; attempt: number; node: string };
export type Task = Identity & {
  issue_ref: string; dispatch_id: string; owner_version: number; input_sha: string; candidate_commit_sha: string | null;
  authorization_ref: string; acceptance_ref: string; workspace: string; provider: string; entrance: string;
  payload: string; data_class: 'PUBLIC' | 'INTERNAL' | 'RESTRICTED'; transfer: boolean;
  role: string; quota_required: boolean; max_cost: number | null;
};
export type Execution = 'NOT_STARTED' | 'RUNNING' | 'SUCCEEDED' | 'FAILED' | 'CANCELLED' | 'UNKNOWN';
export type Stop = 'NOT_REQUESTED' | 'CANCEL_REQUESTED' | 'STOP_CONFIRMED' | 'STOP_UNKNOWN';
export const terminal = (state: Execution) => ['SUCCEEDED', 'FAILED', 'CANCELLED'].includes(state);
export const globalKey = (x: Identity) => JSON.stringify([x.project_id, x.logical_task_id]);
export const stageKey = (x: Identity) => JSON.stringify([x.project_id, x.logical_task_id, x.stage]);
export const attemptKey = (x: Identity) => JSON.stringify([x.project_id, x.logical_task_id, x.stage, x.attempt]);
export const digest = (value: string | Buffer) => createHash('sha256').update(value).digest('hex');
export const id = (x: unknown): x is string => typeof x === 'string' && /^[A-Za-z0-9_./:+-]{1,128}(?![\s\S])/.test(x);
export const positive = (x: unknown): x is number => Number.isSafeInteger(x) && Number(x) > 0;
export const sha = (x: unknown): x is string => typeof x === 'string' && /^[a-f0-9]{40}$/.test(x);
export const hexDigest = (x: unknown): x is string => typeof x === 'string' && /^[a-f0-9]{64}$/.test(x);

const taskFields = ['project_id','logical_task_id','stage','attempt','node','issue_ref','dispatch_id',
  'owner_version','input_sha','candidate_commit_sha','authorization_ref','acceptance_ref','workspace','provider','entrance',
  'payload','data_class','transfer','role','quota_required','max_cost'] as const;
export function validateTask(t: Task): boolean {
  return !!t && Object.keys(t).length === taskFields.length && taskFields.every(k => Object.hasOwn(t, k))
    && [t.project_id, t.logical_task_id, t.stage, t.node, t.dispatch_id, t.authorization_ref,
      t.acceptance_ref, t.workspace, t.provider, t.entrance, t.payload, t.role].every(id)
    && typeof t.issue_ref === 'string' && /^[\w.-]+\/[\w.-]+#[1-9]\d*$/.test(t.issue_ref)
    && positive(t.attempt) && positive(t.owner_version) && t.input_sha === INPUT_SHA
    && (t.candidate_commit_sha === null || sha(t.candidate_commit_sha))
    && ['PUBLIC','INTERNAL','RESTRICTED'].includes(t.data_class)
    && typeof t.transfer === 'boolean' && typeof t.quota_required === 'boolean'
    && (t.max_cost === null || (Number.isFinite(t.max_cost) && t.max_cost >= 0));
}
// An Issue is an alias. Changing it cannot mint a new launch binding.
export const fingerprint = (t: Task) => digest(JSON.stringify(taskFields
  .filter(k => k !== 'issue_ref').map(k => t[k])));

export type Authorization = {
  ref: string; source: 'HUMAN_FIXTURE'; binding: string; expires_at: number; revoked: boolean;
  dependencies_ready: boolean; workspace_read: boolean; model_process: boolean; external_transfer: boolean;
  data_classes: Task['data_class'][]; actions: ('START'|'REPLAY'|'RELEASE'|'RESUME'|'CHECKPOINT'|'CANCEL')[];
};
export type Measurement = { value: number; scope: string; unit: string; source: string; observed_at: number;
  expires_at: number; reliable: boolean };
export function resource(x: Measurement | null, now: number, scope: string, unit: string) {
  const valid = !!x && x.reliable === true && x.scope === scope && x.unit === unit && id(x.source)
    && Number.isSafeInteger(x.observed_at) && Number.isSafeInteger(x.expires_at)
    && x.observed_at <= now && now < x.expires_at && Number.isFinite(x.value) && x.value >= 0;
  return { status: valid ? 'KNOWN' : 'UNKNOWN', value: valid ? x!.value : null, scope, unit,
    source: valid ? x!.source : null, observed_at: valid ? x!.observed_at : null };
}
export function policy(t: Task, a: Authorization | undefined, action: Authorization['actions'][number],
  now: number, measurement: { quota: Measurement | null; cost: Measurement | null }) {
  if (!a || a.ref !== t.authorization_ref || a.source !== 'HUMAN_FIXTURE' || a.binding !== fingerprint(t)
      || a.revoked !== false || !Number.isSafeInteger(a.expires_at) || a.expires_at <= now
      || !a.actions.includes(action) || a.dependencies_ready !== true) return 'AUTHORIZATION_OR_DEPENDENCY';
  if (a.workspace_read !== true || a.model_process !== true || !a.data_classes.includes(t.data_class)
      || (t.transfer && a.external_transfer !== true)) return 'DATA_POLICY';
  if (action === 'START' || action === 'REPLAY' || action === 'RESUME') {
    const scope = JSON.stringify([t.provider,t.node,t.workspace]);
    const quota = resource(measurement.quota, now, scope, 'slots');
    const cost = resource(measurement.cost, now, scope, 'mock-unit');
    if ((t.quota_required && quota.value === null) || (t.max_cost !== null && cost.value === null)) {
      return 'RESOURCE_UNKNOWN';
    }
    if ((t.quota_required && quota.value! < 1) || (t.max_cost !== null && cost.value! > t.max_cost)) {
      return 'RESOURCE_LIMIT';
    }
  }
  return null;
}
