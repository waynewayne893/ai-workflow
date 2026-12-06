export const INTERFACE_VERSION = '0.2.0-experimental.2';
export const INPUT_SHA = 'ed637c00109c206803b13dba512c190bf22c820f';
export const OPERATIONS = ['capabilities', 'health', 'quota', 'start', 'status', 'cancel',
  'checkpoint', 'resume', 'receipt', 'reconcile', 'verify_stop'] as const;
export const SUPPORT = ['NATIVE', 'CONFIG', 'PLUGIN', 'CUSTOM', 'UNSUPPORTED', 'UNKNOWN'] as const;
export const EVIDENCE = ['DOCUMENTED', 'STATIC_VERIFIED', 'RUNTIME_VERIFIED', 'UNVERIFIED'] as const;
export const AVAILABILITY = ['AVAILABLE', 'UNAVAILABLE', 'UNKNOWN'] as const;
export const ADMISSION = ['ALLOWED', 'RESTRICTED', 'BLOCKED', 'PENDING'] as const;

type Operation = typeof OPERATIONS[number];
type Support = typeof SUPPORT[number];
type Evidence = typeof EVIDENCE[number];
type Availability = typeof AVAILABILITY[number];
type Admission = typeof ADMISSION[number];
export type Observation = { operation: Operation; adapter_id: string; adapter_version: string;
  environment: string; availability: Availability; evidence_ref: string };
export type Decision = { operation: Operation; adapter_id: string; adapter_version: string;
  environment: string; admission: Admission; decision_ref: string };
const nonempty = (value: unknown): value is string => typeof value === 'string' && value.length > 0;
const strings = (value: unknown): value is string[] => Array.isArray(value) && value.every(nonempty);
const record = (value: unknown): value is Record<string, unknown> =>
  !!value && typeof value === 'object' && !Array.isArray(value);
const within = <T extends string>(values: readonly T[], value: unknown): value is T =>
  values.some(item => item === value);
const own = (value: object, fields: string[]) =>
  Object.keys(value).length === fields.length && fields.every(field => Object.hasOwn(value, field));

export function normalize(descriptor: unknown, observations: readonly Observation[] = [],
  decisions: readonly Decision[] = []) {
  const d = record(descriptor) ? descriptor : {};
  const metadata = ['provider_id', 'adapter_id', 'adapter_version', 'environment', 'source_ref', 'compatibility'];
  const topValid = own(d, [...metadata, 'interface_version', 'input_sha', 'operations'])
    && d.interface_version === INTERFACE_VERSION && d.input_sha === INPUT_SHA
    && metadata.every(field => nonempty(d[field])) && record(d.operations)
    && own(d.operations, [...OPERATIONS]);
  const belongs = (row: Observation | Decision, operation: Operation) => !!row
    && row.operation === operation && row.adapter_id === d.adapter_id
    && row.adapter_version === d.adapter_version && row.environment === d.environment;
  return OPERATIONS.map(operation => {
    const operations = record(d.operations) ? d.operations : {};
    const row = operations[operation];
    const valid = topValid && record(row)
      && own(row, ['native_support', 'bridge_support', 'evidence', 'observed_availability',
        'availability_ref', 'admission_hint', 'field_sources', 'source_ref', 'limits'])
      && within(SUPPORT, row.native_support) && within(SUPPORT, row.bridge_support)
      && within(EVIDENCE, row.evidence) && within(AVAILABILITY, row.observed_availability)
      && (row.availability_ref === null || nonempty(row.availability_ref))
      && within(ADMISSION, row.admission_hint)
      && strings(row.field_sources) && row.field_sources.length > 0 && nonempty(row.source_ref)
      && strings(row.limits);
    if (!valid) return { operation, support: 'UNKNOWN' as Support, bridge_support: 'UNKNOWN' as Support,
      evidence: 'UNVERIFIED' as Evidence, availability: 'UNKNOWN' as Availability,
      admission: 'BLOCKED' as Admission, source_ref: null, availability_ref: null, decision_ref: null,
      limits: ['INVALID_DESCRIPTOR'] };
    const observed = Array.isArray(observations) ? observations.filter(x => belongs(x, operation)) : [];
    const decided = Array.isArray(decisions) ? decisions.filter(x => belongs(x, operation)) : [];
    const observation = observed.length === 1 && within(AVAILABILITY, observed[0].availability)
      && nonempty(observed[0].evidence_ref) ? observed[0] : null;
    const decision = decided.length === 1 && within(ADMISSION, decided[0].admission)
      && nonempty(decided[0].decision_ref) ? decided[0] : null;
    return { operation, support: row.native_support as Support, bridge_support: row.bridge_support as Support,
      evidence: row.evidence as Evidence, availability: observation?.availability ?? 'UNKNOWN',
      admission: decision?.admission ?? (decided.length ? 'BLOCKED' : 'PENDING'),
      source_ref: row.source_ref, availability_ref: observation?.evidence_ref ?? null,
      decision_ref: decision?.decision_ref ?? null, limits: row.limits };
  });
}
