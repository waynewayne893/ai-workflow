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

type Scope = Pick<Observation, 'operation' | 'adapter_id' | 'adapter_version' | 'environment'>
  & { runtime_version: string };
type Timed<T> = T & Scope & { observed_at: number; valid_from: number; valid_until: number };
type Records = { observation: Timed<Observation>; decision: Timed<Decision> };
type Role = keyof Records;
type Source = { role: Role; scope: Scope; ref: string };

const time = (value: number) => Number.isSafeInteger(value) && value >= 0;
const scopeFields = ['operation','adapter_id','adapter_version','environment','runtime_version'] as const;
const sameScope = (a: Scope, b: Scope) => scopeFields.every(key => a[key] === b[key]);
const recordRef = (role: Role, row: Records[Role]) => role === 'observation'
  ? ('evidence_ref' in row && !('decision_ref' in row) ? row.evidence_ref : null)
  : ('decision_ref' in row && !('evidence_ref' in row) ? row.decision_ref : null);
const staticReference = (ref: string) => ref === dshDescriptor.source_ref
  || ref.startsWith(dshDescriptor.source_ref + '#');

// Created by the independent Mock controller. Source principals and issued
// records are opaque process-local objects, not evidence of network identity.
export class DshCapabilitySources {
  private roles = new WeakMap<object,Role>();
  private handles = new WeakMap<object,Source>();
  private issued = new WeakMap<object,Source>();

  register(principal: object, role: Role, scope: Scope, ref: string) {
    if (principal === dshDescriptor || (this.roles.has(principal) && this.roles.get(principal) !== role)
        || (role !== 'observation' && role !== 'decision') || typeof ref !== 'string'
        || !/\S/u.test(ref) || staticReference(ref)) throw new TypeError('INVALID_DSH_CAPABILITY_SOURCE');
    this.roles.set(principal,role);
    const handle = Object.freeze({});
    this.handles.set(handle,{ role, scope:{...scope}, ref });
    return handle;
  }

  issue<R extends Role>(handle: object, role: R, row: Records[R]): Records[R] {
    const source = this.handles.get(handle);
    if (!source || source.role !== role || !sameScope(source.scope,row)
        || source.ref !== recordRef(role,row)) {
      throw new TypeError('INVALID_DSH_CAPABILITY_ATTESTATION');
    }
    const issued = Object.freeze({...row}) as Records[R];
    this.issued.set(issued,source);
    return issued;
  }

  verifies<R extends Role>(role: R, row: Records[R]) {
    const source = this.issued.get(row);
    return source?.role === role && sameScope(source.scope,row) && source.ref === recordRef(role,row);
  }
}

export type DshCapabilityEvidence = {
  sources: DshCapabilitySources;
  observations: readonly Records['observation'][];
  decisions: readonly Records['decision'][];
};

// The current clock, issue time, and effective interval are checked separately.
export function normalizeDshCapabilities(
  now: number,
  observations: readonly Records['observation'][] = [],
  decisions: readonly Records['decision'][] = [],
  sources?: DshCapabilitySources,
) {
  if (!validateDescriptor(dshDescriptor)) throw new Error('INVALID_DSH_DESCRIPTOR');
  const current = (row: Records[Role]) => row != null
    && row.runtime_version === dshDescriptor.runtime_version
    && [now, row.observed_at, row.valid_from, row.valid_until].every(time)
    && row.observed_at <= now && row.valid_from <= now && now < row.valid_until;
  return normalize(dshDescriptor,
    observations.filter(row => current(row) && sources?.verifies('observation',row)),
    decisions.filter(row => current(row) && sources?.verifies('decision',row)));
}

export function effectiveDshExecutionEligibility(
  now: number,
  operation: 'start' | 'resume',
  evidence: DshCapabilityEvidence | undefined,
  resourcesReady: boolean,
): boolean {
  if (!evidence || !resourcesReady || !(evidence.sources instanceof DshCapabilitySources)
      || !Array.isArray(evidence.observations) || !Array.isArray(evidence.decisions)) return false;
  const row = normalizeDshCapabilities(now,evidence.observations,evidence.decisions,evidence.sources)
    .find(capability => capability.operation === operation);
  return row?.support === 'NATIVE' && row.evidence !== 'UNVERIFIED'
    && row.availability === 'AVAILABLE' && row.admission === 'ALLOWED';
}
