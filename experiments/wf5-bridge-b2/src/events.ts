import { INTERFACE_VERSION, INPUT_SHA } from './capabilities.ts';
import { validateEnvelope } from './interfaces.ts';
import type { Execution, Task } from './model.ts';

type ObservationKind = 'NATIVE'|'SYNTHETIC';
type Observation = { kind: ObservationKind; source_ref: string };
type ScopeFact = 'ACTIVE'|'STOPPED'|'UNKNOWN'|null;
export type NativeEvent = { interface_version: typeof INTERFACE_VERSION; input_sha: typeof INPUT_SHA;
  host_os: { name: string; version: string | null }; runtime_version: string | null;
  native_event_id: string | null; native_sequence: number | null; runtime_epoch: string | null;
  execution_instance_id: string | null; session_id: string | null; message_id: string | null; turn_id: string | null;
  lineage: { kind: string; id: string }[]; raw_status: unknown; semantics: Exclude<Execution,'NOT_STARTED'>;
  evidence_refs: string[]; observed_at: number; identity_correlation: 'MATCHED'|'UNKNOWN'|'CONFLICT';
  observation: Observation; launch_observation: 'ACKNOWLEDGED'|'ACK_LOST'|'IN_FLIGHT'|'UNKNOWN'|null;
  stop_observation: { scopes: Record<'instance'|'process_tree'|'background_jobs'|'child_agents'|'remote_runs'
    |'other_writers',ScopeFact>; evidence_refs: string[] } | null;
  binding: { project_id: string; logical_task_id: string; stage: string; attempt: number;
    ownership_version: number; dispatch_id: string } | null };

type Source = Observation & { project_id: string; provider: string; runtime_version: string };
// In-process Mock capability. Only the trusted adapter fixture receives a registered handle.
export class EventSources {
  private handles = new WeakMap<object,Source>();
  register(source: Source): object {
    const handle = Object.freeze({});
    this.handles.set(handle,{...source});
    return handle;
  }
  reference(handle: object | null, event: NativeEvent, task: Task): string | null {
    const source = handle && this.handles.get(handle);
    return source && source.project_id === task.project_id && source.provider === task.provider
      && source.runtime_version === event.runtime_version && source.kind === event.observation.kind
      && source.source_ref === event.observation.source_ref ? source.source_ref : null;
  }
}

export function eventUsable(event: NativeEvent) {
  return validateEnvelope(event) && event.identity_correlation !== 'UNKNOWN'
    && event.native_event_id !== null && event.runtime_epoch !== null && event.execution_instance_id !== null
    && (event.identity_correlation === 'CONFLICT' || event.native_sequence !== null) && event.binding !== null;
}
