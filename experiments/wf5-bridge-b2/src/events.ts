import { INTERFACE_VERSION } from './capabilities.ts';
import { id } from './model.ts';
import type { Execution } from './model.ts';

export type NativeEvent = { interface_version: typeof INTERFACE_VERSION; native_event_id: string | null;
  native_sequence: number | null; runtime_epoch: string | null; execution_instance_id: string | null;
  session_id: string | null; message_id: string | null; turn_id: string | null;
  lineage: { kind: string; id: string }[]; raw_status: unknown; semantics: Exclude<Execution,'NOT_STARTED'>;
  evidence_refs: string[]; observed_at: number; identity_correlation: 'MATCHED'|'UNKNOWN'|'CONFLICT';
  binding: { project_id: string; logical_task_id: string; stage: string; attempt: number;
    ownership_version: number; dispatch_id: string } | null };

export function eventUsable(e: NativeEvent) {
  return !!e && e.interface_version === INTERFACE_VERSION && e.identity_correlation === 'MATCHED'
    && id(e.native_event_id) && id(e.runtime_epoch) && id(e.execution_instance_id)
    && Number.isSafeInteger(e.native_sequence) && e.native_sequence! >= 0 && id(e.binding?.dispatch_id)
    && Number.isSafeInteger(e.observed_at) && e.observed_at >= 0
    && ['RUNNING','SUCCEEDED','FAILED','CANCELLED','UNKNOWN'].includes(e.semantics)
    && Array.isArray(e.evidence_refs) && e.evidence_refs.length > 0 && e.evidence_refs.every(id);
}
