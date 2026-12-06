import { attemptKey, digest, globalKey, hexDigest, id, sha } from './model.ts';
import type { Task } from './model.ts';
import { StateFile } from './store.ts';

type CandidateBinding = {
  global_key: string; source_attempt: string; source_dispatch: string; input_sha: string;
  candidate_commit_sha: string | null; candidate_patch_sha256: string | null;
  candidate_digest: string; artifact_ref: string; recipient: string;
  workspace: string; access_scope: 'ENGINEERING_READ'; authorization_ref: string;
};
export type TrustedCandidate = CandidateBinding & { target_dispatch: string; trust_ref: string };
export type EngineeringCheckpoint = CandidateBinding & { kind: 'ENGINEERING'; completed_steps: string[];
  test_evidence: string[]; remaining_criteria: string[] };
export type CheckpointReader = (reference: string, recipient: string, workspace: string) => Buffer | null;

// Owned by the trusted synthetic control fixture, outside Journal and checkpoint transport.
// First registration is immutable and recovery can reopen the same independent records.
export class CandidateRegistry {
  private store: StateFile<TrustedCandidate[]>;
  constructor(path: string, create: boolean) {
    this.store = new StateFile(path,create ? [] : undefined);
  }
  lookup(dispatch: string) {
    return this.store.read().find(record => record.target_dispatch === dispatch) ?? null;
  }
  register(record: TrustedCandidate) {
    this.store.update(rows => {
      if (rows.some(row => row.target_dispatch === record.target_dispatch)) throw new Error('CANDIDATE_ALREADY_REGISTERED');
      rows.push(record);
    });
  }
}

export function verifyCheckpoint(cp: EngineeringCheckpoint, old: Task, target: Task, trusted: TrustedCandidate | null,
  reader: CheckpointReader, now: number) {
  const result = { observed_at: now, artifact_ref: cp?.artifact_ref ?? null, recipient: target.node,
    workspace: target.workspace, scope: cp?.access_scope ?? null, actual_digest: null as string | null,
    trust_ref: trusted?.trust_ref ?? null };
  if (!trusted) return { ...result, status: 'CHECKPOINT_TRUST_MISSING' };
  if (!id(trusted.trust_ref) || trusted.target_dispatch !== target.dispatch_id
      || trusted.global_key !== globalKey(target) || trusted.global_key !== globalKey(old)
      || trusted.source_attempt !== attemptKey(old) || trusted.source_dispatch !== old.dispatch_id
      || trusted.input_sha !== old.input_sha || trusted.input_sha !== target.input_sha
      || trusted.recipient !== target.node || trusted.workspace !== target.workspace
      || trusted.access_scope !== 'ENGINEERING_READ' || trusted.authorization_ref !== target.authorization_ref
      || !hexDigest(trusted.candidate_digest) || !id(trusted.artifact_ref)
      || trusted.candidate_commit_sha !== old.candidate_commit_sha
      || (trusted.candidate_commit_sha === null
        ? trusted.candidate_patch_sha256 !== trusted.candidate_digest
        : !sha(trusted.candidate_commit_sha) || trusted.candidate_patch_sha256 !== null)) {
    return { ...result, status: 'CHECKPOINT_TRUST_BINDING' };
  }
  const fields: (keyof CandidateBinding)[] = ['global_key','source_attempt','source_dispatch','input_sha',
    'candidate_commit_sha','candidate_patch_sha256','candidate_digest','artifact_ref','recipient','workspace',
    'access_scope','authorization_ref'];
  if (!cp || cp.kind !== 'ENGINEERING' || fields.some(key => cp[key] !== trusted[key])
      || ![cp.completed_steps,cp.test_evidence,cp.remaining_criteria].every(x => Array.isArray(x) && x.every(id))
      || cp.completed_steps.length === 0 || cp.test_evidence.length === 0) {
    return { ...result, status: 'CHECKPOINT_BINDING' };
  }
  let bytes: Buffer | null;
  try { bytes = reader(trusted.artifact_ref,target.node,target.workspace); }
  catch { bytes = null; }
  if (!Buffer.isBuffer(bytes)) return { ...result, status: 'CHECKPOINT_ACCESS' };
  result.actual_digest = digest(bytes);
  return { ...result, status: result.actual_digest === trusted.candidate_digest ? 'VERIFIED' : 'CHECKPOINT_HASH' };
}
