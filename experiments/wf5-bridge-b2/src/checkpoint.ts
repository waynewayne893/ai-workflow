import { attemptKey, digest, globalKey, hexDigest, id } from './model.ts';
import type { Task } from './model.ts';

export type EngineeringCheckpoint = { kind: 'ENGINEERING'; global_key: string; source_attempt: string;
  source_dispatch: string; input_sha: string; candidate_digest: string; artifact_ref: string;
  recipient: string; workspace: string; access_scope: 'ENGINEERING_READ'; completed_steps: string[];
  test_evidence: string[]; remaining_criteria: string[] };
export type CheckpointReader = (reference: string, recipient: string, workspace: string) => Buffer | null;

export function verifyCheckpoint(cp: EngineeringCheckpoint, old: Task, target: Task, reader: CheckpointReader,
  now: number) {
  const result = { observed_at: now, artifact_ref: cp?.artifact_ref ?? null, recipient: target.node,
    workspace: target.workspace, scope: cp?.access_scope ?? null, actual_digest: null as string | null };
  if (!cp || cp.kind !== 'ENGINEERING' || cp.global_key !== globalKey(target)
      || cp.global_key !== globalKey(old) || cp.source_attempt !== attemptKey(old)
      || cp.source_dispatch !== old.dispatch_id || cp.input_sha !== old.input_sha || cp.input_sha !== target.input_sha
      || cp.recipient !== target.node || cp.workspace !== target.workspace || cp.access_scope !== 'ENGINEERING_READ'
      || !hexDigest(cp.candidate_digest) || !id(cp.artifact_ref)
      || ![cp.completed_steps, cp.test_evidence, cp.remaining_criteria].every(x => Array.isArray(x) && x.every(id))
      || cp.completed_steps.length === 0 || cp.test_evidence.length === 0) {
    return { ...result, status: 'CHECKPOINT_BINDING' };
  }
  let bytes: Buffer | null;
  try { bytes = reader(cp.artifact_ref, target.node, target.workspace); }
  catch { bytes = null; }
  if (!Buffer.isBuffer(bytes)) return { ...result, status: 'CHECKPOINT_ACCESS' };
  result.actual_digest = digest(bytes);
  return { ...result, status: result.actual_digest === cp.candidate_digest ? 'VERIFIED' : 'CHECKPOINT_HASH' };
}
