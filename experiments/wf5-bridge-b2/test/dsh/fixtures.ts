import { readFileSync } from 'node:fs';
import { INPUT_SHA, INTERFACE_VERSION } from '../../src/capabilities.ts';
import { convertDshObservation } from '../../src/dsh/events.ts';
import type { EventContext } from '../../src/dsh/events.ts';
import { validateFixture } from '../../src/interfaces.ts';
import type { Task } from '../../src/model.ts';
import { task } from '../fixtures.ts';
import inputs from './inputs.json' with { type: 'json' };

const evidence = new URL('../../../../evidence/wf5-bridge/b2-001/', import.meta.url);
const M02 = 'm02-001/D05-synthetic-envelope-examples.json';
const M03 = [
  'm03-001/D02-normal-lifecycle-fixtures.json',
  'm03-001/D03-launch-reconciliation-fixtures.json',
  'm03-001/D04-stop-downstream-fixtures.json',
  'm03-001/D05-event-identity-recovery-fixtures.json',
];
const parse = (path: string): unknown => JSON.parse(readFileSync(new URL(path, evidence), 'utf8'));
const readList = <T>(path: string): T[] => {
  const list = parse(path);
  if (!Array.isArray(list)) throw new Error('INVALID_RESEARCH_FIXTURE_LIST');
  return list as T[];
};

type OriginalFixture = {
  fixture_id: string;
  host_os: EventContext['host_os'];
  runtime_version: string;
  native_inputs: { operation: string; payload: unknown }[];
  observations: { kind: string; source: string; fact: string; evidence_ref: string; observed_at: number }[];
  unknowns: { field: string; reason: string }[];
  formal_assertion_refs: string[];
};
type OriginalExample = {
  example: string;
  SYNTHETIC: true;
  native: { method: string; params?: unknown; result?: unknown } | null;
  bridge_context: Record<string, unknown>;
  unknown: string[];
};

export function context(sourceRef: string, observedAt: number, evidenceRefs: string[],
  runtimeVersion = '0.2.2-rc.5'): EventContext {
  return {
    interface_version: INTERFACE_VERSION,
    input_sha: INPUT_SHA,
    host_os: { name: 'synthetic', version: null },
    runtime_version: runtimeVersion,
    observed_at: observedAt,
    observation: { kind: 'SYNTHETIC', source_ref: sourceRef },
    evidence_refs: evidenceRefs,
  };
}

export function binding(t: Task, instanceId: string, eventId: string, sequence: number | null,
  options: { expectedSession?: string; conflict?: boolean; epoch?: string } = {}): NonNullable<EventContext['association']> {
  return {
    binding: { project_id: t.project_id, logical_task_id: t.logical_task_id, stage: t.stage,
      attempt: t.attempt, ownership_version: t.owner_version, dispatch_id: t.dispatch_id },
    execution_instance_id: instanceId, runtime_epoch: options.epoch ?? 'epoch-1', native_event_id: eventId, sequence,
    expected_session_id: options.expectedSession ?? null,
    correlation: options.conflict ? 'CONFLICT' : 'MATCHED',
  };
}

export function m02Examples() {
  const originals = readList<OriginalExample>(M02);
  if (originals.length !== inputs.m02.length) throw new Error('M02_TRACE_MISMATCH');
  return originals.map((original, index) => {
    const row = inputs.m02[index];
    if (!original.SYNTHETIC || original.example !== row.id) throw new Error('M02_TRACE_MISMATCH');
    const source = M02 + '#/' + index;
    const raw = original.native
      ? { kind: 'SDK', phase: row.phase, method: original.native.method, payload: original.native.params ?? original.native.result }
      : { kind: row.kind };
    const control = context('fixture:m02', row.at, [source]);
    if (row.dispatch_ref) control.dispatch_ref = row.dispatch_ref;
    return { id: row.id, source, unknowns: original.unknown, original_context: original.bridge_context,
      tests: row.tests, raw, control, ...convertDshObservation(raw, control),
      additional: row.additional ? [convertDshObservation(row.additional, { ...control,
        evidence_refs: [source + '/deterministic/process_exit'] })] : [] };
  });
}

function m03Context(fixture: OriginalFixture, index: number): EventContext {
  const observation = fixture.observations[index];
  const control = context('fixture:m03:' + observation.source, observation.observed_at, [observation.evidence_ref],
    fixture.runtime_version);
  const id = fixture.fixture_id;
  if (id === 'fx02-ack-lost-known-instance') control.dispatch_ref = 'dispatch-fx02-01';
  if (id === 'fx02-ack-lost-unknown-execution') control.dispatch_ref = 'dispatch-fx02-02';
  if (id === 'fx03-conflicting-terminal') {
    control.association = binding(task(), 'instance-1', 'fixture:terminal:' + index, index === 0 ? 10 : 7);
  }
  if (id === 'fx04-trusted-binding-conflict') {
    control.association = binding(task(), 'instance-1', 'fixture:binding-conflict', null,
      { expectedSession: 'synthetic-shared-session', conflict: true });
  }
  return control;
}

export function m03Fixtures() {
  const rows = M03.flatMap(file => readList<OriginalFixture>(file).map((original, index) => {
    if (!validateFixture(original)) throw new Error('INVALID_M03_ARCHIVE_FIXTURE:' + original.fixture_id);
    const fixtureId = original.fixture_id;
    if (!Object.hasOwn(inputs.m03, fixtureId)) throw new Error('M03_TRACE_MISMATCH:' + fixtureId);
    const plan = inputs.m03[fixtureId as keyof typeof inputs.m03];
    if (original.observations.length !== plan.observations.length) throw new Error('M03_TRACE_MISMATCH:' + fixtureId);
    return { fixture_id: fixtureId, source: file + '#/' + index, unknowns: original.unknowns,
      original_native_inputs: original.native_inputs, original_assertion_refs: original.formal_assertion_refs,
      tests: plan.tests, observations: original.observations.map((observation, i) => {
        if (observation.kind !== 'SYNTHETIC') throw new Error('M03_TRACE_MISMATCH:' + fixtureId);
        const raw = plan.observations[i];
        const control = m03Context(original, i);
        return { source: file + '#/' + index + '/observations/' + i, original: observation, raw, control,
          ...convertDshObservation(raw, control) };
      }) };
  }));
  if (new Set(rows.map(row => row.fixture_id)).size !== Object.keys(inputs.m03).length
      || rows.length !== Object.keys(inputs.m03).length) throw new Error('M03_TRACE_MISMATCH');
  return rows;
}
