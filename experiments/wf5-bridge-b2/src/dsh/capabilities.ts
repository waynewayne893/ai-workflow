import { INPUT_SHA, INTERFACE_VERSION, OPERATIONS, normalize } from '../capabilities.ts';
import type { Decision, Observation } from '../capabilities.ts';
import { validateDescriptor } from '../interfaces.ts';
import mapping from './capability-mapping.json' with { type: 'json' };

export const dshDescriptor = {
  interface_version: INTERFACE_VERSION,
  input_sha: INPUT_SHA,
  host_os: { name: 'offline-static-review', version: null },
  runtime_version: mapping.upstream.version,
  observed_at: 0, // Static descriptor clock sentinel. This is not an observation.
  provider_id: 'deepseek-harness',
  adapter_id: 'dsh-static-mapping',
  adapter_version: INTERFACE_VERSION,
  environment: 'offline-static-review',
  source_ref: 'src/dsh/capability-mapping.json',
  compatibility: 'Fixed DSH SDK surface only. Shared Contract 0.3.0-draft.',
  operations: Object.fromEntries(OPERATIONS.map(operation => {
    const row = mapping.operations[operation];
    return [operation, {
      native_support: row.native_support,
      bridge_support: row.bridge_support,
      evidence: row.evidence,
      observed_availability: row.availability,
      availability_ref: null,
      admission_hint: row.admission,
      field_sources: row.sources,
      source_ref: 'src/dsh/capability-mapping.json#/operations/' + operation,
      limits: row.limits,
    }];
  })),
};

type Timed<T> = T & { runtime_version: string; observed_at: number; valid_from: number; valid_until: number };

const time = (value: number) => Number.isSafeInteger(value) && value >= 0;

// J05 candidate: callers supply the local clock and independent validity windows.
// Presence of a matching observation is separate from a matching decision.
export function normalizeDshCapabilities(
  now: number,
  observations: readonly Timed<Observation>[] = [],
  decisions: readonly Timed<Decision>[] = [],
) {
  if (!validateDescriptor(dshDescriptor)) throw new Error('INVALID_DSH_DESCRIPTOR');
  const current = (row: Timed<Observation | Decision>) => row != null
    && row.runtime_version === dshDescriptor.runtime_version
    && [now, row.observed_at, row.valid_from, row.valid_until].every(time)
    && row.valid_from <= row.observed_at && row.observed_at <= now && now < row.valid_until;
  return normalize(dshDescriptor, observations.filter(current), decisions.filter(current));
}
