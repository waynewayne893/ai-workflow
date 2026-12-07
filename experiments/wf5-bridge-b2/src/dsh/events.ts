import { INPUT_SHA, INTERFACE_VERSION } from '../capabilities.ts';
import type { NativeEvent } from '../events.ts';
import { jsonValue, validateEnvelope } from '../interfaces.ts';

export const REQUESTS = [
  'initialize', 'session/prompt', 'session/query', 'session/resume', 'session/wait',
  'session/working-directory/get', 'session/working-directory/set', 'shutdown',
] as const;
export const NOTIFICATIONS = [
  'session.event', 'session.status', 'session.query.completed', 'subagent.started',
  'subagent.finished', 'user-question.cancelled',
] as const;
export const HOST_REQUESTS = ['user-question/ask', 'approval/request'] as const;
export const STOP_SCOPES = [
  'instance', 'process_tree', 'background_jobs', 'child_agents', 'remote_runs', 'other_writers',
] as const;
export const SHUTDOWN_STEPS = [
  'PROTOCOL_SHUTDOWN', 'STDIN_EOF', 'PLATFORM_TERMINATION', 'PROCESS_EXIT_OBSERVED', 'DOWNSTREAM_STOP_OBSERVATION',
] as const;

type Lifecycle = 'RUNTIME_READY' | 'INPUT_ENQUEUED' | 'EXECUTION_OBSERVED' | 'EXECUTION_OUTCOME';
type Correlation = Exclude<NativeEvent['identity_correlation'], 'UNKNOWN'>;
type StopObservation = NonNullable<NativeEvent['stop_observation']>;
type StopFact = StopObservation['scopes'][typeof STOP_SCOPES[number]];
type BindingContext = {
  binding: NonNullable<NativeEvent['binding']>;
  runtime_epoch: string;
  execution_instance_id: string;
  native_event_id: string;
  sequence: number | null;
  expected_session_id: string | null;
  correlation: Correlation;
};
export type EventContext = Pick<NativeEvent, 'interface_version' | 'input_sha' | 'host_os' | 'runtime_version'
  | 'observed_at' | 'observation' | 'evidence_refs'> & {
  association?: BindingContext;
  // A Dispatch journal may anchor an unresolved launch without knowing an instance.
  dispatch_ref?: string;
};
type Facts = {
  category: string;
  lifecycle?: Lifecycle;
  scope?: 'RUNTIME' | 'SESSION' | 'COMMAND' | 'DISPATCH';
  session?: string;
  message?: string;
  sequence?: number;
  lineage?: NativeEvent['lineage'];
  launch?: NativeEvent['launch_observation'];
  stop?: StopObservation;
  semantics?: NativeEvent['semantics'];
};

const record = (v: unknown): v is Record<string, unknown> => v !== null && typeof v === 'object' && !Array.isArray(v);
const text = (v: unknown): v is string => typeof v === 'string' && /\S/u.test(v);
const integer = (v: unknown): v is number => typeof v === 'number' && Number.isSafeInteger(v) && v >= 0;
const has = (values: readonly string[], v: unknown) => values.some(value => value === v);
const requireFact: (valid: unknown) => asserts valid = valid => {
  if (!valid) throw new TypeError('INVALID_DSH_OBSERVATION');
};

// Stable raw object order keeps equivalent JSON retransmissions equivalent for FIX01.
function canonical(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(canonical);
  if (!record(value)) return value;
  return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
}

function requestFacts(method: string, payload: Record<string, unknown>): Facts {
  if (method === 'initialize') {
    requireFact(text(payload.cwd) && text(payload.provider) && text(payload.model));
  } else if (method === 'shutdown') {
    requireFact(Object.keys(payload).length === 0);
  } else {
    requireFact(text(payload.sessionId));
    if (method === 'session/prompt' || method === 'session/query') requireFact(Array.isArray(payload.contentBlocks));
    if (method === 'session/working-directory/set') requireFact(typeof payload.path === 'string');
    return { category: 'SDK_REQUEST', session: payload.sessionId };
  }
  return method === 'shutdown' ? { category: 'PROTOCOL_SHUTDOWN_REQUESTED', scope: 'RUNTIME' }
    : { category: 'SDK_REQUEST', scope: 'RUNTIME' };
}

function responseFacts(method: string, payload: Record<string, unknown>): Facts {
  switch (method) {
    case 'initialize':
      requireFact(record(payload.serverInfo) && payload.serverInfo.name === 'deepseek-harness-sdk-runtime'
        && text(payload.serverInfo.version));
      return { category: 'HANDSHAKE', lifecycle: 'RUNTIME_READY', scope: 'RUNTIME' };
    case 'session/query':
      if (payload.kind === 'command') {
        requireFact(record(payload.execution));
        return { category: 'COMMAND_RESPONSE', lifecycle: 'EXECUTION_OUTCOME', scope: 'COMMAND' };
      }
      requireFact(payload.kind === 'prompt');
      // Query's prompt branch uses the same native enqueue receipt as prompt.
    case 'session/prompt':
      requireFact(text(payload.messageId));
      return { category: 'ENQUEUE_RECEIPT', lifecycle: 'INPUT_ENQUEUED', scope: 'SESSION', message: payload.messageId };
    case 'session/resume':
    case 'session/wait':
    case 'shutdown':
      requireFact(Object.keys(payload).length === 0);
      return method === 'shutdown' ? { category: 'PROTOCOL_SHUTDOWN_ACKNOWLEDGED', scope: 'RUNTIME' }
        : { category: method === 'session/resume' ? 'SESSION_RESTORED' : 'SESSION_WAIT_SETTLED' };
    case 'session/working-directory/get':
    case 'session/working-directory/set':
      requireFact(text(payload.cwd));
      return { category: method.endsWith('/get') ? 'WORKING_DIRECTORY_READ' : 'WORKING_DIRECTORY_CHANGED' };
    default:
      throw new TypeError('INVALID_DSH_OBSERVATION');
  }
}

function notificationFacts(method: string, payload: Record<string, unknown>): Facts {
  if (method === 'subagent.started' || method === 'subagent.finished') {
    requireFact(text(payload.parentSessionId) && text(payload.childSessionId));
    if (method === 'subagent.finished') {
      requireFact(text(payload.provider) && text(payload.agentId) && has(['ok', 'error'], payload.status)
        && Object.hasOwn(payload, 'stopReason')
        && (payload.lastAssistantMessage === undefined || Array.isArray(payload.lastAssistantMessage)));
    }
    return { category: method === 'subagent.started' ? 'CHILD_SESSION_CREATED' : 'LOCAL_CHILD_RUN_FINISHED',
      session: payload.childSessionId, lineage: [
        { kind: 'parent_session', id: payload.parentSessionId }, { kind: 'child_session', id: payload.childSessionId },
      ] };
  }
  requireFact(text(payload.sessionId));
  const session = payload.sessionId;
  switch (method) {
    case 'session.event': {
      requireFact(record(payload.event) && text(payload.event.type) && integer(payload.event.seq));
      // The M02 archive contains partial type/seq extracts. Scope step evidence
      // only when the fixed SessionEvent's time and step data are present.
      const event = payload.event;
      if (event.type === 'step/start' && integer(event.time) && record(event.data)
          && integer(event.data.turn) && integer(event.data.step)) {
        return { category: 'SESSION_STEP_STARTED', session, sequence: event.seq as number,
          lifecycle: 'EXECUTION_OBSERVED', scope: 'SESSION' };
      }
      return { category: 'SESSION_LOG_EVENT', session, sequence: event.seq as number };
    }
    case 'session.status':
      requireFact(has(['idle', 'running'], payload.status));
      return payload.status === 'running'
        ? { category: 'WHOLE_AGENT_STATUS', session, lifecycle: 'EXECUTION_OBSERVED', scope: 'SESSION' }
        : { category: 'WHOLE_AGENT_STATUS', session };
    case 'session.query.completed':
      requireFact(text(payload.commandId) && typeof payload.finalResponse === 'string'
        && typeof payload.finishReason === 'string');
      return { category: 'COMMAND_COMPLETED', session, lifecycle: 'EXECUTION_OUTCOME', scope: 'COMMAND' };
    case 'user-question.cancelled':
      requireFact(text(payload.requestId));
      return { category: 'HOST_QUESTION_CANCELLED', session };
    default:
      throw new TypeError('INVALID_DSH_OBSERVATION');
  }
}

function sdkFacts(input: Record<string, unknown>): Facts {
  const { method, phase } = input;
  requireFact(text(method) && record(input.payload));
  const payload = input.payload;
  if (has(REQUESTS, method)) {
    if (phase === 'REQUEST') return requestFacts(method, payload);
    if (phase === 'RESPONSE') return responseFacts(method, payload);
  }
  if (phase === 'NOTIFICATION' && has(NOTIFICATIONS, method)) return notificationFacts(method, payload);
  if (phase === 'HOST_RESPONSE' && has(HOST_REQUESTS, method)) {
    if (method === 'approval/request') requireFact(has(['allowed-once', 'rejected', 'cancelled'], payload.outcome));
    // User answer's imported schema is kept opaque. It has no WF5 authority.
    return { category: 'HOST_INTERACTION_RESPONSE' };
  }
  if (phase === 'HOST_REQUEST' && has(HOST_REQUESTS, method)) {
    requireFact(text(payload.sessionId));
    if (method === 'user-question/ask') requireFact(text(payload.requestId) && Array.isArray(payload.questions));
    else requireFact(text(payload.toolName)
      && (payload.callId === undefined || text(payload.callId))
      && (payload.reason === undefined || typeof payload.reason === 'string'));
    return { category: 'HOST_INTERACTION', session: payload.sessionId };
  }
  throw new TypeError('INVALID_DSH_OBSERVATION');
}

function scopeFacts(scopes: unknown, refs: string[]): StopObservation {
  requireFact(record(scopes) && Object.keys(scopes).length === STOP_SCOPES.length
    && STOP_SCOPES.every(key => Object.hasOwn(scopes, key) && has(['ACTIVE', 'STOPPED', 'UNKNOWN'], scopes[key])));
  return { scopes: Object.fromEntries(STOP_SCOPES.map(key => [key, scopes[key]])) as
    Record<typeof STOP_SCOPES[number], StopFact>, evidence_refs: refs };
}

function otherFacts(input: Record<string, unknown>, context: EventContext): Facts {
  switch (input.kind) {
    case 'LAUNCH_RESPONSE_LOST':
      return { category: 'LAUNCH_RESPONSE_LOST', launch: 'ACK_LOST' };
    case 'PLATFORM_TERMINATION':
      requireFact((input.platform === 'POSIX' && has(['SIGTERM', 'SIGKILL'], input.mechanism))
        || (input.platform === 'WINDOWS' && input.mechanism === 'TERMINATE_PROCESS'));
      return { category: input.kind };
    case 'STDIN_EOF':
    case 'CANCEL_UNSUPPORTED':
    case 'RESOURCE_UNKNOWN':
    case 'REQUEST_TIMEOUT':
      return { category: input.kind };
    case 'PROCESS_EXIT_OBSERVED':
      return { category: input.kind, stop: scopeFacts({
        instance: 'STOPPED', process_tree: 'UNKNOWN', background_jobs: 'UNKNOWN',
        child_agents: 'UNKNOWN', remote_runs: 'UNKNOWN', other_writers: 'UNKNOWN',
      }, context.evidence_refs) };
    case 'STOP_SCOPE_OBSERVATION':
      return { category: input.kind, stop: scopeFacts(input.scopes, context.evidence_refs) };
    case 'MOCK_EXECUTION':
      requireFact(context.observation.kind === 'SYNTHETIC' && context.association
        && has(['RUNNING', 'SUCCEEDED', 'FAILED', 'CANCELLED'], input.state));
      return { category: input.kind, semantics: input.state as NativeEvent['semantics'], scope: 'DISPATCH',
        lifecycle: input.state === 'RUNNING' ? 'EXECUTION_OBSERVED' : 'EXECUTION_OUTCOME' };
    case 'MOCK_CONTEXT_FACT':
      requireFact(context.observation.kind === 'SYNTHETIC'
        && has(['INSTANCE_RECORDED', 'INTENT_PERSISTED', 'HISTORY_RECORDED'], input.fact));
      return { category: String(input.fact) };
    default:
      throw new TypeError('INVALID_DSH_OBSERVATION');
  }
}

// Owned by the independent Mock transport. A self-reported request ID, a
// copied response, or a modified response cannot stand in for a paired frame.
export class DshRequestResponses {
  #responses = new WeakMap<object,{ wire: string; binding: string; session: string; request: object }>();
  #requests = new WeakSet<object>();
  #requestIds = new Set<string>();
  #issued = new WeakMap<object,string>();

  pair(request: unknown, response: unknown, association: BindingContext) {
    requireFact(jsonValue(request) && record(request) && request.kind === 'SDK' && request.phase === 'REQUEST'
      && jsonValue(response) && record(response) && response.kind === 'SDK' && response.phase === 'RESPONSE'
      && request.method === response.method);
    const requestSession = sdkFacts(request).session;
    const result = sdkFacts(response);
    requireFact(requestSession && result.scope !== 'RUNTIME' && requestSession === association.expected_session_id
      && jsonValue(association));
    const snapshot = { session:requestSession, wire:JSON.stringify(canonical(response)),
      binding:JSON.stringify(canonical(association)), request };
    const prior = this.#responses.get(response);
    if (prior && prior.request === request && prior.wire === snapshot.wire && prior.binding === snapshot.binding) return;
    const requestId = request.request_id;
    requireFact(!prior && !this.#requests.has(request) && (requestId === undefined
      || (text(requestId) && requestId === response.request_id && !this.#requestIds.has(requestId))));
    this.#requests.add(request);
    if (typeof requestId === 'string') this.#requestIds.add(requestId);
    this.#responses.set(response,snapshot);
  }

  sessionFor(response: object, association: BindingContext) {
    const record = this.#responses.get(response);
    return record && record.wire === JSON.stringify(canonical(response))
      && record.binding === JSON.stringify(canonical(association)) ? record.session : undefined;
  }

  convert(input: unknown, context: EventContext) {
    const result = convert(input,context,this);
    if (requiresTransportProof(result.envelope)) {
      this.#issued.set(result.envelope,JSON.stringify(canonical(result.envelope)));
    }
    return result;
  }

  verifies(event: NativeEvent) {
    return this.#issued.get(event) === JSON.stringify(canonical(event));
  }
}

export function requiresTransportProof(event: NativeEvent) {
  return record(event.raw_status) && event.raw_status.kind === 'SDK'
    && event.raw_status.phase === 'RESPONSE' && event.identity_correlation !== 'UNKNOWN';
}

// Untrusted conversion preserves Session-less observations without granting
// association. Controlled conversion belongs to a pinned transport instance.
export function convertDshObservation(input: unknown, context: EventContext) {
  return convert(input,context);
}

function convert(input: unknown, context: EventContext, responses?: DshRequestResponses) {
  requireFact(jsonValue(input) && record(input) && jsonValue(context)
    && record(context) && record(context.observation));
  const facts = input.kind === 'SDK' ? sdkFacts(input) : otherFacts(input, context);
  const { association, dispatch_ref: dispatchRef, ...metadata } = context;
  if (association !== undefined) {
    requireFact(record(association) && record(association.binding)
      && text(association.execution_instance_id) && text(association.runtime_epoch)
      && text(association.native_event_id) && (association.sequence === null || integer(association.sequence))
      && (association.expected_session_id === null || text(association.expected_session_id))
      && has(['MATCHED', 'CONFLICT'], association.correlation));
  }
  if (dispatchRef !== undefined) requireFact(text(dispatchRef)
    && (!association || association.binding.dispatch_id === dispatchRef));
  // FIX01 still authenticates the ingress and checks the current control bind.
  // SDK messages must name their Session on the wire or carry confirmed pairing.
  const pairedSession = input.kind === 'SDK' && input.phase === 'RESPONSE'
    && facts.scope !== 'RUNTIME' && association && responses instanceof DshRequestResponses
    ? responses.sessionFor(input,association) : undefined;
  const session = facts.session ?? pairedSession;
  const matchingScope = session ? association?.expected_session_id === session : input.kind !== 'SDK';
  const matched = association && matchingScope ? association : undefined;
  const envelope: NativeEvent = {
    ...metadata,
    interface_version: context.interface_version,
    input_sha: context.input_sha,
    native_event_id: matched?.native_event_id ?? null,
    native_sequence: matched?.sequence ?? facts.sequence ?? null,
    runtime_epoch: matched?.runtime_epoch ?? null,
    execution_instance_id: matched?.execution_instance_id ?? null,
    session_id: session ?? null,
    message_id: facts.message ?? null,
    turn_id: null,
    lineage: facts.lineage ?? [],
    raw_status: canonical(input),
    semantics: facts.semantics ?? 'UNKNOWN',
    identity_correlation: matched?.correlation ?? 'UNKNOWN',
    launch_observation: facts.launch ?? null,
    stop_observation: facts.stop ?? null,
    binding: matched?.binding ?? null,
  };
  requireFact(envelope.interface_version === INTERFACE_VERSION && envelope.input_sha === INPUT_SHA
    && validateEnvelope(envelope));
  return {
    category: facts.category,
    lifecycle: facts.lifecycle ?? null,
    scope: facts.scope ?? null,
    dispatch_ref: matched?.binding.dispatch_id ?? (!association && input.kind !== 'SDK' ? dispatchRef ?? null : null),
    envelope,
  };
}
