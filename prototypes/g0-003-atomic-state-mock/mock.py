"""Core coordination with an in-process fake execution boundary."""

from contextlib import AbstractContextManager, nullcontext
from dataclasses import dataclass
from threading import Lock
from typing import Protocol
from uuid import uuid4

from atomic_state import CommitUnknown, Denied, Event, Grant, Observation, StoreUnavailable, TERMINAL


class StartUnknown(Exception):
    """A fake request may have reached the execution boundary."""


@dataclass(frozen=True)
class Checks:
    authorization_ref: str
    authorized: bool = True
    dependencies_ready: bool = True
    data_eligible: bool = True
    checkpoint_verified: bool = False

    def require(self, intent):
        if not (self.authorized and self.dependencies_ready and self.data_eligible
                and self.authorization_ref == intent.authorization_ref):
            raise Denied("synthetic authorization, dependency or data gate failed")


@dataclass(frozen=True, eq=False)
class Sender:
    identity: str
    node: str
    instance: str


@dataclass(frozen=True, eq=False)
class _Permit:
    grant: Grant
    sender: Sender
    admission_id: str


@dataclass(frozen=True)
class _Request:
    grant: Grant
    sender: Sender
    admission_id: str


@dataclass
class _Run:
    request: _Request
    instance: str
    execution: str = "RUNNING"
    parent_stopped: bool = False
    children_stopped: bool = False
    cancel_requested: bool = False


class Starter(Protocol):
    """Execution boundary consumed by Core. The package supplies only a fake."""

    epoch: str

    def require_sender(self, grant: Grant, sender: Sender) -> None: ...
    def submit(self, grant: Grant, sender: Sender, admission_id: str, *,
               intake_guard: AbstractContextManager[None]) -> Observation: ...
    def observe(self, grant: Grant) -> Observation: ...
    def fence(self, grant: Grant) -> None: ...
    def cancel(self, grant: Grant) -> None: ...


class FakeStarter:
    """In-memory fake. Accepted requests have deliberately no provider deduplication."""

    def __init__(self):
        self.epoch = uuid4().hex
        self._lock = Lock()
        self._senders = set()
        self._closed = set()
        self._pending = {}
        self._hidden = set()
        self._runs = []
        self._calls = []
        self._modes = {}

    def new_sender(self, identity, node):
        sender = Sender(identity, node, uuid4().hex)
        with self._lock:
            self._senders.add(sender)
        return sender

    def _require_epoch(self, grant):
        if grant.runtime_epoch != self.epoch:
            raise Denied("different fake runtime generation")

    def _require_sender(self, grant, sender):
        self._require_epoch(grant)
        if (sender not in self._senders or sender.identity != grant.intent.owner
                or sender.node != grant.intent.node):
            raise Denied("sender lacks the projected Core binding")
        if grant.intent.dispatch_id in self._closed:
            raise Denied("fake execution boundary is fenced for this dispatch")

    def require_sender(self, grant, sender):
        with self._lock:
            self._require_sender(grant, sender)

    def configure(self, dispatch_id, *, mode="normal", hidden=False):
        """Fault controls for tests. Hidden lookup never supplies absence proof."""
        if mode not in {"normal", "lost_response", "in_flight"}:
            raise ValueError(mode)
        with self._lock:
            self._modes[dispatch_id] = mode
            if hidden:
                self._hidden.add(dispatch_id)
            else:
                self._hidden.discard(dispatch_id)

    def submit(self, grant, sender, admission_id, *, intake_guard=None):
        request = _Request(grant, sender, admission_id)
        dispatch_id = grant.intent.dispatch_id
        with self._lock:
            self._calls.append(request)
            self._require_sender(grant, sender)
            mode = self._modes.get(dispatch_id, "normal")
            # Raw submission remains available to the existing negative control.
            try:
                with intake_guard if intake_guard is not None else nullcontext():
                    if mode == "in_flight":
                        self._pending.setdefault(dispatch_id, []).append(request)
                    else:
                        run = self._start(request)
            except CommitUnknown as error:
                raise StartUnknown("fake intake outcome needs reconciliation") from error
            if mode == "in_flight":
                raise StartUnknown("fake request is still in flight")
            if mode == "lost_response":
                raise StartUnknown("fake start completed but its response was lost")
            return self._matched(run, False)

    def _start(self, request):
        run = _Run(request, f"run-{len(self._runs) + 1}")
        self._runs.append(run)
        return run

    def drain(self, dispatch_id, *, delivers):
        """Finish pre-fence requests. Fencing cannot recall traffic already accepted."""
        with self._lock:
            for request in self._pending.pop(dispatch_id, ()):
                if delivers:
                    self._start(request)

    def fence(self, grant):
        """Close the only fake intake for the whole dispatch, including its old sender."""
        self._require_epoch(grant)
        with self._lock:
            self._closed.add(grant.intent.dispatch_id)

    def _for_dispatch(self, dispatch_id):
        return [run for run in self._runs if run.request.grant.intent.dispatch_id == dispatch_id]

    @staticmethod
    def _matched(run, closed_and_drained):
        stop = None
        if run.parent_stopped and run.children_stopped:
            stop = "STOP_CONFIRMED"
        elif run.parent_stopped:
            stop = "STOP_UNKNOWN"
        elif run.cancel_requested:
            stop = "CANCEL_REQUESTED"
        request = run.request
        return Observation("MATCHED", closed_and_drained, run.instance,
                           run.execution, stop, request.sender.instance, request.admission_id)

    def observe(self, grant):
        self._require_epoch(grant)
        dispatch_id = grant.intent.dispatch_id
        with self._lock:
            closed_and_drained = dispatch_id in self._closed and dispatch_id not in self._pending
            if dispatch_id in self._hidden:
                return Observation("UNKNOWN", False)
            runs = self._for_dispatch(dispatch_id)
            if len(runs) > 1 or (runs and runs[0].request.grant != grant):
                return Observation("CONFLICT", False)
            if runs:
                return self._matched(runs[0], closed_and_drained)
            if closed_and_drained:
                return Observation("NOT_STARTED_CONFIRMED", True)
            return Observation("UNKNOWN", False)

    def cancel(self, grant):
        self._require_epoch(grant)
        with self._lock:
            runs = self._for_dispatch(grant.intent.dispatch_id)
            if len(runs) != 1 or runs[0].request.grant != grant:
                raise Denied("no unique fake instance for cancellation")
            runs[0].cancel_requested = True

    def finish(self, dispatch_id, *, execution, children_stopped):
        """Test evidence for a terminated parent and separately observed descendants."""
        if execution not in TERMINAL:
            raise ValueError(execution)
        with self._lock:
            run, = self._for_dispatch(dispatch_id)
            if run.parent_stopped and run.execution != execution:
                raise ValueError("fake terminal result cannot change")
            run.execution = execution
            run.parent_stopped = True
            run.children_stopped |= children_stopped

    def counts(self):
        with self._lock:
            return len(self._calls), len(self._runs)


class Core:
    """Sole ownership authority and holder of acknowledged process-local permits."""

    def __init__(self, state, starter: Starter):
        self.state = state
        self._starter = starter
        self._permit_lock = Lock()
        self._permits = set()
        self._evidence_lock = Lock()
        self._unconfirmed_evidence = set()
        self._active_evidence = {}

    def _begin_evidence(self, grant, *, require_current=True):
        token = object()
        with self._evidence_lock:
            if require_current:
                self.state._require_current(grant)
            self._active_evidence[token] = grant
        return token

    def _end_evidence(self, token, *, unresolved=None):
        with self._evidence_lock:
            if unresolved is not None:
                self._unconfirmed_evidence.add(unresolved)
            if token is not None:
                self._active_evidence.pop(token, None)

    def _acquire_observation(self, grant):
        if grant.runtime_epoch == self._starter.epoch:
            return self._starter.observe(grant)
        return Observation("UNKNOWN", False)

    def _observe_and_persist(self, grant, *, token=None):
        acquired = None
        disposed = False
        try:
            observation = self._acquire_observation(grant)
            acquired = (grant, observation)
            persisted = self._persist_evidence(
                grant, observation, lambda: self.state._observe(grant, observation)
            )
            disposed = True
        finally:
            self._end_evidence(token, unresolved=None if disposed else acquired)
        if not persisted:
            return Observation("CONFLICT", False)
        return observation

    def claim(self, intent, expected_version, checks, *, fault=None):
        checks.require(intent)
        return self.state._claim(intent, expected_version, self._starter.epoch,
                                 checkpoint_verified=checks.checkpoint_verified, fault=fault)

    def reconcile_claim(self, intent, expected_version):
        return self.state.reconcile_claim(intent, expected_version, self._starter.epoch)

    def consume(self, grant, sender, checks, *, fault=None):
        checks.require(grant.intent)
        self._starter.require_sender(grant, sender)
        admission_id = uuid4().hex
        self.state._consume(grant, sender.instance, admission_id, fault=fault)
        # Created only after the live caller receives the successful commit return.
        permit = _Permit(grant, sender, admission_id)
        with self._permit_lock:
            self._permits.add(permit)
        return permit

    def start(self, permit, checks, *, before_submit=None):
        with self._permit_lock:
            if permit not in self._permits:
                raise Denied("no live acknowledged permit")
            self._permits.remove(permit)
        grant, sender, admission_id = permit.grant, permit.sender, permit.admission_id
        checks.require(grant.intent)
        self.state._require_send(grant, sender.instance, admission_id)
        if before_submit:
            before_submit()
        token = self._begin_evidence(grant, require_current=False)
        acquired = None
        disposed = False
        try:
            guard = self.state._fake_intake_guard(grant, sender.instance, admission_id)
            observation = self._starter.submit(grant, sender, admission_id, intake_guard=guard)
            acquired = (grant, observation)
            persisted = self._persist_evidence(
                grant, observation, lambda: self.state._observe(grant, observation)
            )
            disposed = True
            if not persisted:
                raise StartUnknown("fake response conflicts with the persisted binding")
            return observation.instance
        finally:
            self._end_evidence(token, unresolved=None if disposed else acquired)

    def reconcile_external(self, grant):
        token = self._begin_evidence(grant, require_current=True)
        return self._observe_and_persist(grant, token=token)

    def _persist_evidence(self, grant, evidence, write):
        # A live caller that saw evidence whose persistence failed, raised, or stayed
        # unconfirmed cannot release against an older snapshot. Retry exact evidence.
        key = (grant, evidence)
        with self._evidence_lock:
            try:
                result = write()
            except BaseException:
                self._unconfirmed_evidence.add(key)
                raise
            self._unconfirmed_evidence.discard(key)
            return result

    def cancel(self, grant):
        token = self._begin_evidence(grant, require_current=True)
        try:
            self._starter.cancel(grant)
        except BaseException:
            self._end_evidence(token)
            raise
        return self._observe_and_persist(grant, token=token)

    def record_event(self, event: Event):
        if (event.sequence <= 0 or not event.event_id or not event.instance
                or event.execution not in TERMINAL | {"RUNNING"}):
            raise ValueError("invalid fake event")
        token = self._begin_evidence(event.grant, require_current=False)
        disposed = False
        try:
            result = self._persist_evidence(event.grant, event, lambda: self.state._event(event))
            disposed = True
            return result
        finally:
            self._end_evidence(token, unresolved=None if disposed else (event.grant, event))

    def request_release(self, grant):
        self.state._mark_pending(grant)

    def fence(self, grant):
        self.state._require_current(grant)
        self._starter.fence(grant)

    def release(self, grant, decision_ref, *, fault=None):
        with self._evidence_lock:
            if any(pending_grant == grant for pending_grant, _ in self._unconfirmed_evidence):
                raise Denied("an evidence write needs reconciliation before release")
            if any(active_grant == grant for active_grant in self._active_evidence.values()):
                raise Denied("an evidence operation is in progress before release")
            self.state._release(grant, decision_ref, fault=fault)
