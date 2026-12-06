"""Core's single-host state interface and SQLite transaction implementation."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass
import json
from pathlib import Path
import sqlite3


TERMINAL = frozenset({"SUCCEEDED", "FAILED", "CANCELLED"})


class Denied(Exception):
    """The requested transition did not qualify."""


class StoreUnavailable(Exception):
    """No state confirmation could be obtained."""


class CommitUnknown(Exception):
    """The caller has no commit acknowledgement."""


@dataclass(frozen=True)
class Task:
    project_id: str
    logical_task_id: str


@dataclass(frozen=True)
class Intent:
    task: Task
    stage: str
    attempt: int
    issue: str
    node: str
    track: str
    owner: str
    dispatch_id: str
    input_ref: str
    request_fingerprint: str
    authorization_ref: str
    acceptance_ref: str
    pool: str

    def serialized(self):
        return json.dumps(asdict(self), sort_keys=True, separators=(",", ":"))


@dataclass(frozen=True)
class Grant:
    intent: Intent
    version: int
    runtime_epoch: str


@dataclass(frozen=True)
class Event:
    grant: Grant
    instance: str
    event_id: str
    sequence: int
    execution: str


@dataclass(frozen=True)
class Observation:
    outcome: str
    closed_and_drained: bool
    instance: str | None = None
    execution: str | None = None
    stop: str | None = None
    sender: str | None = None
    admission_id: str | None = None


SCHEMA = """
CREATE TABLE pool (name TEXT PRIMARY KEY, capacity INTEGER NOT NULL CHECK (capacity >= 0));
CREATE TABLE intent (
    dispatch_id TEXT PRIMARY KEY,
    project TEXT NOT NULL, task TEXT NOT NULL, version INTEGER NOT NULL,
    stage TEXT NOT NULL, attempt INTEGER NOT NULL CHECK (attempt > 0),
    content TEXT NOT NULL, runtime_epoch TEXT NOT NULL,
    pool TEXT NOT NULL REFERENCES pool (name),
    sender TEXT, admission_id TEXT, instance TEXT,
    execution TEXT NOT NULL DEFAULT 'NOT_STARTED',
    stop TEXT NOT NULL DEFAULT 'NOT_REQUESTED',
    resolution TEXT NOT NULL DEFAULT 'UNSUBMITTED',
    drained INTEGER NOT NULL DEFAULT 0, last_seq INTEGER NOT NULL DEFAULT 0,
    last_event_execution TEXT, blocked INTEGER NOT NULL DEFAULT 0,
    UNIQUE (project, task, version), UNIQUE (project, task, stage, attempt),
    CHECK ((sender IS NULL) = (admission_id IS NULL))
);
CREATE TABLE ownership (
    project TEXT NOT NULL, task TEXT NOT NULL, version INTEGER NOT NULL,
    dispatch_id TEXT UNIQUE NOT NULL REFERENCES intent(dispatch_id) DEFERRABLE INITIALLY DEFERRED,
    state TEXT NOT NULL CHECK (state IN ('HELD', 'RELEASE_PENDING', 'RELEASED')),
    PRIMARY KEY (project, task)
);
CREATE TABLE journal (
    sequence INTEGER PRIMARY KEY, dispatch_id TEXT NOT NULL,
    kind TEXT NOT NULL, detail TEXT NOT NULL, observed_at TEXT NOT NULL
);
CREATE TABLE event_receipt (
    dispatch_id TEXT NOT NULL, instance TEXT NOT NULL, event_id TEXT NOT NULL,
    sequence INTEGER NOT NULL, execution TEXT NOT NULL,
    PRIMARY KEY (dispatch_id, instance, event_id)
);
"""


class AtomicState:
    """An explicit state boundary. No runtime operations take place here."""

    def __init__(self, path, *, timeout=5):
        self.uri = Path(path).resolve().as_uri()
        self.timeout = timeout

    @classmethod
    def create(cls, path, capacities):
        store = cls(path)
        with store._transaction(write=True, create=True) as db:
            for statement in SCHEMA.strip().split(";"):
                if statement.strip():
                    db.execute(statement)
            db.executemany("INSERT INTO pool VALUES (?, ?)", capacities.items())
        return store

    @contextmanager
    def _transaction(self, *, write=False, create=False, fault=None):
        db = None
        try:
            mode = "rwc" if create else "rw"
            db = sqlite3.connect(f"{self.uri}?mode={mode}", uri=True,
                                 isolation_level=None, timeout=self.timeout)
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA synchronous=FULL")
            # Keep the default rollback journal. A separate reader can observe
            # the pre-commit snapshot while a writer holds a reserved lock.
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            yield db
            try:
                db.commit()
            except sqlite3.Error as error:
                raise CommitUnknown("SQLite did not confirm commit") from error
            if fault:
                fault("after_commit")
        except sqlite3.Error as error:
            raise StoreUnavailable(str(error)) from error
        finally:
            if db is not None:
                db.close()  # Rolls back any transaction still open.

    @staticmethod
    def _log(db, dispatch_id, kind, detail=""):
        return db.execute(
            "INSERT INTO journal (dispatch_id, kind, detail, observed_at) "
            "VALUES (?, ?, ?, strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))",
            (dispatch_id, kind, detail),
        ).lastrowid

    @staticmethod
    def _record(db, dispatch_id):
        return db.execute("SELECT * FROM intent WHERE dispatch_id=?", (dispatch_id,)).fetchone()

    @staticmethod
    def _owner(db, task):
        return db.execute("SELECT * FROM ownership WHERE project=? AND task=?",
                          (task.project_id, task.logical_task_id)).fetchone()

    @staticmethod
    def _matches(row, grant):
        return (row is not None and row["content"] == grant.intent.serialized()
                and row["version"] == grant.version and row["runtime_epoch"] == grant.runtime_epoch)

    def _current(self, db, grant, *, active_only=False):
        row = self._record(db, grant.intent.dispatch_id)
        owner = self._owner(db, grant.intent.task)
        if (not self._matches(row, grant) or owner is None
                or owner["dispatch_id"] != grant.intent.dispatch_id
                or owner["version"] != grant.version or owner["state"] == "RELEASED"
                or (active_only and owner["state"] != "HELD")):
            raise Denied("stale, missing or inactive grant")
        return row, owner

    def _claim(self, intent, expected_version, epoch, *, checkpoint_verified, fault=None):
        dispatch_id = intent.dispatch_id
        task = intent.task
        if not all(value for name, value in vars(intent).items() if name not in {"task", "attempt"}):
            raise Denied("incomplete intent binding")
        if not task.project_id or not task.logical_task_id or intent.attempt < 1:
            raise Denied("invalid task or attempt")
        with self._transaction(write=True, fault=fault) as db:
            recorded = self._record(db, dispatch_id)
            if recorded is None:
                return self._insert_claim(db, intent, expected_version, epoch,
                                          checkpoint_verified, fault)
            kind = self._classify_collision(db, recorded, intent, expected_version,
                                            epoch, checkpoint_verified)
            detail = json.dumps({"request": asdict(intent), "expected_version": expected_version,
                                 "runtime_epoch": epoch}, sort_keys=True)
            if kind in {"CLAIM_CONFLICT", "CROSS_TASK_CLAIM_CONFLICT"}:
                self._block(db, dispatch_id, kind, detail)
            else:
                self._log(db, dispatch_id, kind, detail)
        raise Denied("dispatch ID already exists; reconcile original claim")

    def _classify_collision(self, db, recorded, intent, expected_version, epoch, checkpoint_verified):
        # The globally reserved ID never changes binding, even after release.
        if recorded["content"] == intent.serialized():
            return "CLAIM_DUPLICATE"
        bound_task = Task(recorded["project"], recorded["task"])
        owner = self._owner(db, bound_task)
        if (owner is None or owner["dispatch_id"] != intent.dispatch_id
                or owner["version"] != recorded["version"] or owner["state"] == "RELEASED"):
            return "CLAIM_HISTORICAL_COLLISION"
        if recorded["runtime_epoch"] != epoch:
            return "CLAIM_STALE_COLLISION"
        if bound_task == intent.task:
            bound = json.loads(recorded["content"])
            scope = ("stage", "attempt", "authorization_ref", "owner", "node", "track")
            if (expected_version < recorded["version"] - 1
                    or any(bound[field] != getattr(intent, field) for field in scope)):
                return "CLAIM_STALE_COLLISION"
            # A future version is still a rejected CAS. The same authenticated
            # current attempt can nevertheless supply contradictory content.
            return "CLAIM_CONFLICT"
        try:
            self._require_claim_binding(db, intent, expected_version, checkpoint_verified)
        except Denied:
            return "CLAIM_STALE_COLLISION"
        return "CROSS_TASK_CLAIM_CONFLICT"

    def _require_claim_binding(self, db, intent, expected_version, checkpoint_verified):
        task = intent.task
        owner = self._owner(db, task)
        version = 0 if owner is None else owner["version"]
        if version != expected_version or (owner is not None and owner["state"] != "RELEASED"):
            raise Denied("stale version or occupied task")
        if owner is not None and self._record(db, owner["dispatch_id"])["instance"] is not None:
            if not checkpoint_verified:
                raise Denied("checkpoint evidence required for takeover")
        next_attempt, = db.execute(
            "SELECT coalesce(max(attempt), 0) + 1 FROM intent "
            "WHERE project=? AND task=? AND stage=?",
            (task.project_id, task.logical_task_id, intent.stage),
        ).fetchone()
        if intent.attempt != next_attempt:
            raise Denied("attempt is outside the stage sequence")
        pool = db.execute("SELECT capacity FROM pool WHERE name=?", (intent.pool,)).fetchone()
        if pool is None:
            raise Denied("unknown synthetic resource pool")
        # The other claimant has no Intent row because its ID was rejected.
        # Use its durable collision record while the original binding is blocked.
        collisions = db.execute(
            "SELECT journal.detail FROM journal "
            "JOIN intent ON intent.dispatch_id=journal.dispatch_id "
            "JOIN ownership ON ownership.dispatch_id=intent.dispatch_id "
            "WHERE journal.kind='CROSS_TASK_CLAIM_CONFLICT' AND intent.blocked=1 "
            "AND ownership.state IN ('HELD', 'RELEASE_PENDING')"
        )
        if any(json.loads(row["detail"])["request"]["task"] == asdict(task) for row in collisions):
            raise Denied("task has an unresolved cross-task Dispatch ID conflict")
        return pool["capacity"]

    def _insert_claim(self, db, intent, expected_version, epoch, checkpoint_verified, fault):
        task = intent.task
        dispatch_id = intent.dispatch_id
        capacity = self._require_claim_binding(db, intent, expected_version, checkpoint_verified)
        count, = db.execute(
            "SELECT count(*) FROM ownership JOIN intent USING (dispatch_id) "
            "WHERE ownership.state IN ('HELD', 'RELEASE_PENDING') AND intent.pool=?",
            (intent.pool,),
        ).fetchone()
        if count >= capacity:
            raise Denied("synthetic capacity unavailable")
        version = expected_version + 1
        db.execute(
            "INSERT INTO ownership VALUES (?, ?, ?, ?, 'HELD') "
            "ON CONFLICT (project, task) DO UPDATE SET "
            "version=excluded.version, dispatch_id=excluded.dispatch_id, state='HELD'",
            (task.project_id, task.logical_task_id, version, dispatch_id),
        )
        if fault:
            fault("after_ownership")
        db.execute(
            "INSERT INTO intent (dispatch_id, project, task, version, stage, attempt, "
            "content, runtime_epoch, pool) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (dispatch_id, task.project_id, task.logical_task_id, version, intent.stage,
             intent.attempt, intent.serialized(), epoch, intent.pool),
        )
        self._log(db, dispatch_id, "CLAIM_COMMITTED", f"version={version} pool={intent.pool}")
        return Grant(intent, version, epoch)

    def reconcile_claim(self, intent, expected_version, epoch):
        """Only an exact durable binding confirms the original transaction."""
        grant = Grant(intent, expected_version + 1, epoch)
        with self._transaction(write=True) as db:
            row = self._record(db, intent.dispatch_id)
            if row is None:
                self._log(db, intent.dispatch_id, "CLAIM_RECONCILED", "UNKNOWN")
                return "UNKNOWN", None
            if not self._matches(row, grant) or row["blocked"]:
                self._log(db, intent.dispatch_id, "CLAIM_RECONCILED", "CONFLICT")
                return "CONFLICT", None
            self._log(db, intent.dispatch_id, "CLAIM_RECONCILED", "COMMITTED")
            return "COMMITTED", grant

    def _consume(self, grant, sender, admission_id, *, fault=None):
        dispatch_id = grant.intent.dispatch_id
        with self._transaction(write=True, fault=fault) as db:
            self._current(db, grant, active_only=True)
            updated = db.execute(
                "UPDATE intent SET sender=?, admission_id=?, execution='UNKNOWN', "
                "resolution='UNKNOWN' WHERE dispatch_id=? AND sender IS NULL "
                "AND blocked=0 AND resolution='UNSUBMITTED'",
                (sender, admission_id, dispatch_id),
            )
            if updated.rowcount != 1:
                raise Denied("initial admission unavailable")
            self._log(db, dispatch_id, "ADMISSION_CONSUMED", f"{sender} {admission_id}")
            if fault:
                fault("after_consumption")

    def reconcile_admission(self, grant):
        """Read back consumption evidence without returning a send permit."""
        dispatch_id = grant.intent.dispatch_id
        with self._transaction(write=True) as db:
            row = self._record(db, dispatch_id)
            if row is not None and (not self._matches(row, grant) or row["blocked"]):
                result = "CONFLICT", None, None
            elif row is not None and row["sender"] is not None:
                result = "CONSUMED", row["sender"], row["admission_id"]
            else:
                result = "UNKNOWN", None, None
            self._log(db, dispatch_id, "ADMISSION_RECONCILED", result[0])
            return result

    def _require_current(self, grant):
        with self._transaction() as db:
            self._current(db, grant)

    def _require_send(self, grant, sender, admission_id):
        with self._transaction() as db:
            self._check_send(db, grant, sender, admission_id)

    @contextmanager
    def _fake_intake_guard(self, grant, sender, admission_id):
        # Serialize this local acceptance with SQLite conflict writers. The
        # guarded body changes only the fake's in-memory intake.
        with self._transaction(write=True) as db:
            self._check_send(db, grant, sender, admission_id)
            yield

    def _check_send(self, db, grant, sender, admission_id):
        row, _ = self._current(db, grant, active_only=True)
        if (row["sender"] != sender or row["admission_id"] != admission_id
                or row["blocked"] or row["resolution"] != "UNKNOWN"
                or row["instance"] is not None or row["drained"]):
            raise Denied("admission no longer eligible for send")

    def _block(self, db, dispatch_id, kind, detail=""):
        db.execute("UPDATE intent SET blocked=1 WHERE dispatch_id=?", (dispatch_id,))
        self._log(db, dispatch_id, kind, detail)

    def _observe(self, grant, observation):
        dispatch_id = grant.intent.dispatch_id
        with self._transaction(write=True) as db:
            row, _ = self._current(db, grant)
            evidence = self._log(db, dispatch_id, "EXTERNAL_" + observation.outcome,
                                 json.dumps(asdict(observation), sort_keys=True))
            if observation.outcome == "CONFLICT":
                self._block(db, dispatch_id, "RUNTIME_CONFLICT")
            elif observation.outcome == "NOT_STARTED_CONFIRMED":
                if row["instance"] is not None or not observation.closed_and_drained:
                    self._block(db, dispatch_id, "NOT_STARTED_CONFLICT")
                else:
                    db.execute("UPDATE intent SET execution='NOT_STARTED', "
                               "resolution='NOT_STARTED_CONFIRMED', drained=1 WHERE dispatch_id=?",
                               (dispatch_id,))
            elif observation.outcome == "MATCHED":
                self._record_run(db, row, observation, evidence)
            return not self._record(db, dispatch_id)["blocked"]

    @staticmethod
    def _run_binding(row, observation, instance):
        return (row["sender"] is not None and row["sender"] == observation.sender
                and row["admission_id"] == observation.admission_id
                and instance is not None and instance == observation.instance
                and observation.execution in TERMINAL | {"RUNNING"})

    def _run_observations(self, db, row, instance):
        # EXTERNAL_MATCHED is written only after validating the current grant.
        # The dispatch binding is immutable; exclude raw unmatched run records.
        for entry in db.execute(
            "SELECT sequence, detail FROM journal WHERE dispatch_id=? "
            "AND kind='EXTERNAL_MATCHED' ORDER BY sequence", (row["dispatch_id"],)
        ):
            obs = Observation(**json.loads(entry["detail"]))
            if self._run_binding(row, obs, instance):
                yield entry["sequence"], obs

    def _terminal_facts(self, db, row, instance):
        # Keep receipt provenance even when its event was too old to project.
        for event in db.execute(
            "SELECT event_id, sequence, execution FROM event_receipt "
            "WHERE dispatch_id=? AND instance=? ORDER BY sequence DESC, event_id",
            (row["dispatch_id"], instance),
        ):
            if event["execution"] in TERMINAL:
                yield {"source": "EVENT", **dict(event)}
        for seq, obs in self._run_observations(db, row, instance):
            if obs.execution in TERMINAL:
                yield {"source": "RUNTIME", "execution": obs.execution, "journal_sequence": seq}
        if row["execution"] in TERMINAL:
            yield {"source": "PROJECTION", "execution": row["execution"]}

    def _different_terminal(self, db, row, instance, fact):
        if fact["execution"] not in TERMINAL:
            return None
        return next((prior for prior in self._terminal_facts(db, row, instance)
                     if prior["execution"] != fact["execution"]), None)

    @staticmethod
    def _evidence_detail(row, instance, **facts):
        return json.dumps({
            "global_ownership_key": {"project_id": row["project"], "logical_task_id": row["task"]},
            "stage": row["stage"], "attempt": row["attempt"], "dispatch_id": row["dispatch_id"],
            "ownership_version": row["version"], "runtime_epoch": row["runtime_epoch"],
            "instance": instance, **facts,
        }, sort_keys=True)

    def _record_terminal_conflict(self, db, row, instance, earlier, incoming, *, phase):
        kind = ("CROSS_SOURCE_TERMINAL_CONFLICT" if "RUNTIME" in (earlier["source"], incoming["source"])
                else "RELEASE_TERMINAL_CONFLICT")
        self._block(db, row["dispatch_id"], kind, self._evidence_detail(
            row, instance, classification=kind, phase=phase, previous=earlier, incoming=incoming))

    def _record_run(self, db, row, observation, evidence):
        dispatch_id = row["dispatch_id"]
        instance = observation.instance
        if (not self._run_binding(row, observation, instance)
                or row["resolution"] == "NOT_STARTED_CONFIRMED"
                or row["instance"] not in (None, instance)):
            self._block(db, dispatch_id, "RUN_BINDING_CONFLICT", str(instance))
            return
        incoming = {"source": "RUNTIME", "execution": observation.execution,
                    "journal_sequence": evidence}
        prior = self._different_terminal(db, row, instance, incoming)
        if prior:
            self._record_terminal_conflict(db, row, instance, prior, incoming, phase="OBSERVE")
        if row["stop"] == "STOP_CONFIRMED" and row["drained"]:
            if observation.execution == "RUNNING":
                self._block(db, dispatch_id, "ACTIVE_AFTER_STOP_CONFLICT", self._evidence_detail(
                    row, instance, classification="ACTIVE_AFTER_STOP_CONFLICT",
                    previous_execution=row["execution"], previous_stop=row["stop"],
                    previous_drained=bool(row["drained"]), incoming=incoming))
                return
            if not self._complete_stop(observation):
                self._log(db, dispatch_id, "STOP_EVIDENCE_UNCERTAIN", self._evidence_detail(
                    row, instance, classification="INCOMPLETE_MATCHED_OBSERVATION",
                    previous_stop=row["stop"], previous_drained=bool(row["drained"]),
                    incoming=incoming, observed_stop=observation.stop,
                    observed_drained=observation.closed_and_drained))
                return
        execution = (row["execution"] if prior or row["execution"] in TERMINAL
                     else observation.execution)
        # Independent stop facts can be retained even on a contradictory terminal.
        stop = row["stop"]
        if stop != "STOP_CONFIRMED":
            stop = observation.stop or stop
        db.execute(
            "UPDATE intent SET instance=?, execution=?, stop=?, resolution='MATCHED', "
            "drained=max(drained, ?) WHERE dispatch_id=?",
            (instance, execution, stop, observation.closed_and_drained, dispatch_id),
        )

    @staticmethod
    def _complete_stop(obs):
        return obs.execution in TERMINAL and obs.stop == "STOP_CONFIRMED" and obs.closed_and_drained

    def _stop_history(self, db, row):
        """Read current bound proof applicability without overwriting earlier facts."""
        seen_stop = seen_drain = False
        uncertain = None
        for seq, obs in self._run_observations(db, row, row["instance"]):
            if seen_stop and seen_drain:
                if obs.execution == "RUNNING":
                    return seq, uncertain
                uncertain = None if self._complete_stop(obs) else seq
            seen_stop |= obs.stop == "STOP_CONFIRMED"
            seen_drain |= obs.closed_and_drained
        return None, uncertain

    def _mark_pending(self, grant):
        with self._transaction(write=True) as db:
            _, owner = self._current(db, grant)
            if owner["state"] == "HELD":
                db.execute("UPDATE ownership SET state='RELEASE_PENDING' WHERE dispatch_id=?",
                           (grant.intent.dispatch_id,))
                self._log(db, grant.intent.dispatch_id, "RELEASE_PENDING")

    def _release(self, grant, decision_ref, *, fault=None):
        dispatch_id = grant.intent.dispatch_id
        denied = None
        with self._transaction(write=True, fault=fault) as db:
            row, owner = self._current(db, grant)
            never_started = row["resolution"] == "NOT_STARTED_CONFIRMED" and row["instance"] is None
            stopped = (row["resolution"] == "MATCHED" and row["instance"] is not None
                       and row["execution"] in TERMINAL and row["stop"] == "STOP_CONFIRMED")
            if (not decision_ref or owner["state"] != "RELEASE_PENDING" or row["blocked"]
                    or not row["drained"] or not (never_started or stopped)):
                raise Denied("release lacks a Core decision or complete reconciled evidence")
            if stopped:
                denied = self._check_release_consistency(db, row)
            if denied is None:
                db.execute("UPDATE ownership SET state='RELEASED' WHERE dispatch_id=?", (dispatch_id,))
                self._log(db, dispatch_id, "RELEASED", decision_ref)
                if fault:
                    fault("after_release_write")
        # Raise only after SQL confirms any conflict and its evidence committed.
        if denied is not None:
            raise Denied(denied)

    def _check_release_consistency(self, db, row):
        instance = row["instance"]
        facts = list(self._terminal_facts(db, row, instance))
        first = facts[0]  # The stopped path guarantees a projected terminal.
        conflict = next((fact for fact in facts if fact["execution"] != first["execution"]), None)
        if conflict is not None:
            self._record_terminal_conflict(db, row, instance, first, conflict, phase="RELEASE")
            return "release found contradictory terminal evidence"
        active, uncertain = self._stop_history(db, row)
        if active is not None:
            self._block(db, row["dispatch_id"], "ACTIVE_AFTER_STOP_CONFLICT", self._evidence_detail(
                row, instance, classification="ACTIVE_AFTER_STOP_CONFLICT", phase="RELEASE",
                previous_execution=row["execution"], previous_stop=row["stop"],
                previous_drained=bool(row["drained"]), incoming={"source": "RUNTIME",
                "execution": "RUNNING", "journal_sequence": active}))
            return "release found credible current activity after stop"
        if uncertain is not None:
            self._log(db, row["dispatch_id"], "RELEASE_STOP_EVIDENCE_UNCERTAIN", self._evidence_detail(
                row, instance, classification="INCOMPLETE_MATCHED_OBSERVATION",
                journal_sequence=uncertain))
            return "release cannot confirm prior stop evidence still applies"
        return None

    def _event(self, event):
        dispatch_id = event.grant.intent.dispatch_id
        detail = json.dumps(asdict(event), sort_keys=True)
        with self._transaction(write=True) as db:
            try:
                row, _ = self._current(db, event.grant)
            except Denied:
                self._log(db, dispatch_id, "STALE_EVENT", detail)
                return "STALE"
            if row["instance"] is None or row["instance"] != event.instance:
                self._log(db, dispatch_id, "STALE_INSTANCE", detail)
                return "STALE"
            return self._record_event(db, event, row, detail)

    def _record_event(self, db, event, row, detail):
        dispatch_id = event.grant.intent.dispatch_id
        binding = (dispatch_id, event.instance, event.event_id)
        prior = db.execute("SELECT sequence, execution FROM event_receipt "
                           "WHERE dispatch_id=? AND instance=? AND event_id=?", binding).fetchone()
        body = (event.sequence, event.execution)
        if prior is not None and tuple(prior) == body:
            self._log(db, dispatch_id, "DUPLICATE_EVENT", detail)
            return "DUPLICATE"
        if prior is not None:
            self._block(db, dispatch_id, "EVENT_CONFLICT", detail)
            return "CONFLICT"
        db.execute("INSERT INTO event_receipt VALUES (?, ?, ?, ?, ?)", binding + body)
        incoming = {"source": "EVENT", "execution": event.execution,
                    "event_id": event.event_id, "sequence": event.sequence}
        prior_terminal = self._different_terminal(db, row, event.instance, incoming)
        if prior_terminal:
            if prior_terminal["source"] == "RUNTIME":
                self._record_terminal_conflict(db, row, event.instance, prior_terminal,
                                               incoming, phase="EVENT")
            else:
                evidence = json.loads(detail)
                evidence["previous_terminal"] = {
                    key: value for key, value in prior_terminal.items() if key != "source"}
                self._block(db, dispatch_id, "TERMINAL_EVENT_CONFLICT",
                            json.dumps(evidence, sort_keys=True))
            return "CONFLICT"
        if event.sequence == row["last_seq"] and event.execution != row["last_event_execution"]:
            self._block(db, dispatch_id, "EVENT_CONFLICT", detail)
            return "CONFLICT"
        if event.sequence <= row["last_seq"] or row["blocked"]:
            self._log(db, dispatch_id, "IGNORED_EVENT", detail)
            return "IGNORED"
        if row["execution"] in TERMINAL and event.execution != row["execution"]:
            self._log(db, dispatch_id, "TERMINAL_EVENT_IGNORED", detail)
            return "IGNORED"
        db.execute("UPDATE intent SET execution=?, last_seq=?, last_event_execution=? "
                   "WHERE dispatch_id=?",
                   (event.execution, event.sequence, event.execution, dispatch_id))
        self._log(db, dispatch_id, "EVENT_APPLIED", detail)
        return "APPLIED"

    def snapshot(self, task):
        with self._transaction() as db:
            owner = self._owner(db, task)
            if owner is None:
                return None
            return dict(owner), dict(self._record(db, owner["dispatch_id"]))

    def journal(self):
        with self._transaction() as db:
            return [dict(row) for row in db.execute("SELECT * FROM journal ORDER BY sequence")]
