import { join } from 'node:path';
import { existsSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { INPUT_SHA, INTERFACE_VERSION, OPERATIONS } from '../src/capabilities.ts';
import { CandidateRegistry } from '../src/checkpoint.ts';
import { EventSources } from '../src/events.ts';
import { DshCapabilitySources } from '../src/dsh/capabilities.ts';
import { DshRequestResponses } from '../src/dsh/events.ts';
import { Bridge } from '../src/bridge.ts';
import { SyntheticCore } from '../src/core.ts';
import { MockRuntimeAdapter } from '../src/runtime.ts';
import { attemptKey, digest, fingerprint, globalKey } from '../src/model.ts';
import type { Authorization, Measurement, Task } from '../src/model.ts';
import type { NativeEvent } from '../src/events.ts';

export const task = (changes: Partial<Task> = {}): Task => ({
  project_id: 'synthetic-project', logical_task_id: 'task-one', stage: 'implement', attempt: 1,
  issue_ref: 'fixture/repo#101', node: 'node-one', owner_version: 1, dispatch_id: 'dispatch-1',
  input_sha: INPUT_SHA, candidate_commit_sha: null, authorization_ref: 'approval-1', acceptance_ref: 'criteria-1',
  workspace: 'mock-workspace', provider: 'mock-provider', entrance: 'adapter/start', payload: 'synthetic-payload',
  data_class: 'INTERNAL', transfer: false, role: 'worker', quota_required: false, max_cost: null, ...changes,
});
export const successor = (changes: Partial<Task> = {}) => task({ attempt: 2, node: 'node-two',
  dispatch_id: 'dispatch-2', owner_version: 2, authorization_ref: 'approval-2', ...changes });
export const stopped = { instance: 'STOPPED', process_tree: 'STOPPED', background_jobs: 'STOPPED',
  child_agents: 'STOPPED', remote_runs: 'STOPPED', other_writers: 'STOPPED' } as const;

export function setup(dir: string, create: boolean) {
  const core = new SyntheticCore(join(dir,'core.json'),create);
  let authorityRevision = 0;
  const bump = () => { authorityRevision++; };
  const proxies = new WeakMap<object,object>();
  const track = <T extends object>(data: T): T => {
    const existing = proxies.get(data);
    if (existing) return existing as T;
    const proxy = new Proxy(data, {
      get(target,key) {
        const value = Reflect.get(target,key);
        return value && typeof value === 'object' && [Object.prototype,Array.prototype].includes(Object.getPrototypeOf(value))
          ? track(value) : value;
      },
      set(target,key,value) { bump(); return Reflect.set(target,key,value); },
      deleteProperty(target,key) { bump(); return Reflect.deleteProperty(target,key); },
    });
    proxies.set(data,proxy);
    return proxy;
  };
  class AuthorityMap<T> extends Map<string,T> {
    set(key: string, value: T) {
      bump();
      return super.set(key,value && typeof value === 'object' ? track(value) : value);
    }
    delete(key: string) { bump(); return super.delete(key); }
    clear() { bump(); super.clear(); }
  }
  const time = track({ now: 100 });
  const clock = () => time.now;
  const runtime = new MockRuntimeAdapter(join(dir,'runtime.json'),clock,create);
  const admission = track({ allowed: true });
  const options = track({ quota: null as Measurement | null, cost: null as Measurement | null });
  const approvals = new AuthorityMap<Authorization>();
  const issues = new AuthorityMap<{project_id: string; logical_task_id: string}>();
  const candidates = new CandidateRegistry(join(dir,'trusted-candidates.json'),create);
  const eventSources = new EventSources();
  const source = eventSources.register({ kind:'SYNTHETIC',source_ref:'fixture:event-ingress',
    project_id:'synthetic-project',provider:'mock-provider',runtime_version:MockRuntimeAdapter.version });
  const capabilityPath = join(dir,'capability-revocations.json');
  const dshAuthority = new DshCapabilitySources(capabilityPath,create || !existsSync(capabilityPath));
  const dshTransport = new DshRequestResponses();
  const controls = track({ clock,revision:() => authorityRevision,eventSources,dshAuthority,dshTransport,trustedCandidate:(dispatch:string) => candidates.lookup(dispatch), admission: () => admission.allowed, authorization: (ref: string) => approvals.get(ref), resources: () => options,
    resolveIssue: (ref: string) => issues.get(ref) ?? null } as ConstructorParameters<typeof Bridge>[3]);
  const bridge = new Bridge(join(dir,'journal.json'),core,runtime,controls,create);
  const approve = (t: Task, overrides: Partial<Authorization> = {}) => {
    issues.set(t.issue_ref,{ project_id: t.project_id, logical_task_id: t.logical_task_id });
    approvals.set(t.authorization_ref,{ ref: t.authorization_ref, binding: fingerprint(t), source: 'HUMAN_FIXTURE',
      expires_at: 500, revoked: false, dependencies_ready: true, workspace_read: true, model_process: true,
      external_transfer: false, data_classes: ['INTERNAL'],
      actions: ['START','REPLAY','RELEASE','RESUME','CHECKPOINT','CANCEL'], ...overrides });
  };
  const projection = (t: Task) => {
    const grant = core.current(globalKey(t));
    return grant ? { grant, verified: true, conflict: false } : null;
  };
  const release = (t: Task) => {
    const released = core.decideRelease(() => bridge.releaseEvidence(t,projection(t)),runtime);
    if (released) bridge.observeCoreDecision(t.dispatch_id);
    return released;
  };
  const reopen = () => new Bridge(join(dir,'journal.json'),core,runtime,controls);
  const start = (t: Task) => bridge.start(t,projection(t));
  return { dir, core, runtime, bridge, candidates, source, dshAuthority, dshTransport, time, admission, options, issues, approvals, approve, projection, release, reopen, start };
}

export function fixture() { return setup(mkdtempSync(join(tmpdir(),'scenario-')),true); }

export const checkpoint = (before: Task, target: Task, bytes = Buffer.from('synthetic candidate patch')) =>
  ({ kind: 'ENGINEERING' as const, global_key: globalKey(before), source_attempt: attemptKey(before),
    source_dispatch: before.dispatch_id, input_sha: before.input_sha, candidate_digest: digest(bytes),
    candidate_commit_sha: before.candidate_commit_sha,
    candidate_patch_sha256: before.candidate_commit_sha === null ? digest(bytes) : null,
    authorization_ref: target.authorization_ref,
    artifact_ref: 'fixture:patch', recipient: target.node, workspace: target.workspace, access_scope: 'ENGINEERING_READ' as const,
    completed_steps: ['implementation'], test_evidence: ['fixture:test'], remaining_criteria: ['independent-review'] });

// Trusted controller publishes a fixed artifact independently of the transported checkpoint.
export function trustCandidate(x: ReturnType<typeof setup>, before: Task, target: Task,
  bytes = Buffer.from('synthetic candidate patch')) {
  const candidateDigest = digest(bytes);
  x.candidates.register({ global_key:globalKey(before),source_attempt:attemptKey(before),
    source_dispatch:before.dispatch_id,input_sha:before.input_sha,candidate_digest:candidateDigest,
    candidate_commit_sha:before.candidate_commit_sha,
    candidate_patch_sha256:before.candidate_commit_sha === null ? candidateDigest : null,
    artifact_ref:'fixture:patch',recipient:target.node,workspace:target.workspace,access_scope:'ENGINEERING_READ',
    authorization_ref:target.authorization_ref,target_dispatch:target.dispatch_id,trust_ref:'fixture:trusted-candidate' });
}

const metadata = { input_sha: INPUT_SHA, host_os: {name:'synthetic',version:null},
  runtime_version:MockRuntimeAdapter.version, observed_at:100 } as const;

export const nativeEvent = (t: Task, instance: string, overrides: Partial<NativeEvent> = {}): NativeEvent => ({
  ...metadata, interface_version: INTERFACE_VERSION,
  observation:{kind:'SYNTHETIC',source_ref:'fixture:event-ingress'},launch_observation:null,stop_observation:null,
  native_event_id: 'native-event-1', native_sequence: 1, runtime_epoch: 'epoch-1',
  execution_instance_id: instance, session_id: 'session-shared', message_id: 'message-1', turn_id: 'turn-1',
  lineage: [{ kind: 'parent_session',id: 'session-parent' }], raw_status: 'vendor-running',
  semantics: 'RUNNING', evidence_refs: ['fixture:event'], observed_at: 100, identity_correlation: 'MATCHED',
  binding: { project_id: t.project_id, logical_task_id: t.logical_task_id, stage: t.stage, attempt: t.attempt,
    ownership_version: t.owner_version, dispatch_id: t.dispatch_id }, ...overrides,
});

export const descriptor = () => ({ ...metadata, interface_version: INTERFACE_VERSION,
  provider_id: 'synthetic', adapter_id: 'mock-adapter', adapter_version: '0.2', environment: 'isolated',
  source_ref: 'test/fixtures.ts#descriptor', compatibility: 'internal experiment',
  operations: Object.fromEntries(OPERATIONS.map(op => [op, { native_support: 'NATIVE', bridge_support: 'CUSTOM',
    evidence: 'STATIC_VERIFIED', observed_availability: 'AVAILABLE', availability_ref: 'fixture:static-claim',
    admission_hint: 'ALLOWED', field_sources: ['synthetic'], source_ref: 'test/fixtures.ts#descriptor',
    limits: ['fixture only'] }])) });

export const idem = (t: Task) => ({ adapter_version: MockRuntimeAdapter.version, entrance: t.entrance, provider: t.provider,
  dispatch_id: t.dispatch_id, binding: fingerprint(t), valid_from: 90, valid_until: 110, verified: true,
  evidence_ref: 'fixture:idempotency-window' });
