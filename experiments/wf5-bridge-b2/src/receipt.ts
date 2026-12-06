export type DB02 = { execution: 'not_started'|'queued'|'running'|'succeeded'|'failed'|'cancelled'|'blocked';
  review: 'pending'|'passed'|'failed'|'blocked'; acceptance: 'pending'|'accepted'|'rejected' };
export function legacyReceipt<T extends { status: DB02 }>(old: T) {
  return { ...structuredClone(old), runtime_facts: { execution: null, stop_observation: null,
    ownership: null, evidence: 'ABSENT' } };
}
