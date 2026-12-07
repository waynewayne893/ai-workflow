# D06 · RUNTIME-INTAKE-DESIGN *(Workstream D)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 6.1 Preconditions for Runtime Evidence Entering Control Domain **[CANDIDATE DESIGN]**

No observation, response, or event from a Runtime/Adapter may influence control decisions until ALL four gates succeed in order:
1. **Domain-Pinned Source Authentication**: Issuer handle/credential MUST belong to the active `ControlDomainAnchor` (`INT-FIX02-F02`). Detached or newly instantiated Mock authorities are rejected.
2. **Structural & Schema Conformance**: Payloads conform to versioned envelope schema (`0.2.0-experimental.3` where applicable) with strict prohibition on promoting raw Runtime observations directly to `CONTROL_DECISION` (`WF5-INV-010`, `J06`).
3. **Symmetric Correlation Integrity**: Request/response pairing enforces symmetric identifier equality (`request.request_id === response.request_id` whenever either is defined, closing `INT-FIX02-F07b`) and binds to a single active session/transport channel (preventing 1-to-N request replay).
4. **Immutable Temporal Capture**: Original `observed_at` / `issued_at` timestamps are preserved verbatim through every journal and audit entry without silent `clock()` substitution (`INT-FIX02-F06`).

---

## 6.2 Canonical 8-Tuple Identity Binding & Generation Provenance **[CANDIDATE DESIGN]**

Every Runtime evidence record is evaluated against the canonical binding tuple:
`(global_ownership_key, stage_key, attempt, dispatch_id, ownership_version, runtime_epoch, submission_generation, execution_instance_id)`.

- **Cross-Generation Non-Equivalence Rule (`INT-FIX01-F01` / `R03-A/B/C`)**: Matching `dispatch_id`, `execution_instance_id`, or `runtime_epoch` alone does **NOT** prove that an event belongs to a newer or older submission generation.
- **Unanchored / Pending Evidence Rule (`INT-FIX02-F03`)**:
  - When `row.instance` is null (e.g., `drop-before-runtime`) OR independent `submission_generation` provenance is absent, ANY authentic `MATCHED` or `CONFLICT` event — including **terminal events (`SUCCEEDED`/`FAILED`/`CANCELLED`) AND non-terminal execution evidence (`RUNNING`)** — MUST enter **`PENDING_BINDING`** (`PENDING_INSTANCE_ASSOCIATION`).
  - `PENDING_BINDING` strictly blocks `NOT_STARTED_CONFIRMED` sealing, Release, unsafe Replay, and checkpointless successor launch.
- **Non-False-Blocking Rule**: Once independent provenance proves an event belongs to an older `attempt`, older `ownership_version`, older `runtime_epoch`, proven older `submission_generation` (treating `null`/`undefined` uniformly via `== null` for legacy records, closing `INT-FIX02-F07a`), or an unrelated task, it transitions to `HISTORICAL_NON_CURRENT` and MUST NOT block legitimate tasks.

---

## 6.3 Deterministic Handling of Late, Duplicate, Out-of-Order & Conflicting Evidence **[CANDIDATE DESIGN]**

| Evidence Class | Detection Condition | Mandatory Action | Release Impact |
| --- | --- | --- | --- |
| **Exact Duplicate** | Same `(dispatch_id, instance, event_id)` & identical payload | Append `DUPLICATE` audit; zero new side effects | Unchanged |
| **Conflicting Duplicate** | Same `(dispatch_id, instance, event_id)` & differing payload | Enter `PERSISTED_CONFLICT` (`EVENT_CONFLICT`) | **BLOCKED** |
| **Low-Seq / Out-of-Order Conflicting Terminal** | Current binding; distinct terminal state vs any retained terminal (Runtime or Event) | Precedes ordinary low-seq ignore (`F02-T01/02/06`); preserve original terminal + enter `PERSISTED_CONFLICT` | **BLOCKED** |
| **Normal Late `RUNNING` (Pre-Stop)** | Current binding already terminal & NOT yet `STOP_CONFIRMED`; lower sequence `RUNNING` | Retain in history (`IGNORED_EVENT`); do not regress terminal (`F02-T05`) | Unchanged |
| **Authoritative Active After Stop** | Authoritative Runtime observation `RUNNING` on current binding after `STOP_CONFIRMED` | Enter `PERSISTED_CONFLICT` (`ACTIVE_AFTER_STOP_CONFLICT`) | **BLOCKED** |
| **Authentic `RUNNING` While Unstarted** | `!row.instance` (`drop-before-runtime`), authentic `RUNNING` without proven old generation | Enter `PENDING_BINDING` (`INT-FIX02-F03`) | **Blocks `NOT_STARTED_CONFIRMED` & Release** |
| **Post-Release Contradiction** | Owner already committed `RELEASED` (`STOP_CONFIRMED` OR `NOT_STARTED_CONFIRMED`); authentic contradictory fact arrives | Append `POST_RELEASE_CONTRADICTION_AUDIT` (`INT-FIX02-F05`) with verified `source_ref` + exact `at` (`INT-FIX02-F06`); isolate successor | Does not silently revert `RELEASED`; escalates to `G0-004` policy |

---

## 6.4 Applicability Boundaries: `CANCEL_REQUESTED`, `STOP_CONFIRMED`, `STOP_UNKNOWN`

- **`CANCEL_REQUESTED`**: Records only that a cancellation request was transmitted/acknowledged. Proves zero cessation of work; **NEVER** satisfies Release or Takeover preconditions (`WF5-INV-007`, `B2-T06`).
- **`STOP_CONFIRMED`**: Applicable ONLY when bound to exact `(dispatch_id, execution_instance_id, runtime_epoch)` AND verified across **all 6 stop scopes**: (1) primary execution terminated, (2) child/sub-activities terminated, (3) background/detached jobs terminated, (4) remote writers/side-effect channels closed, (5) in-flight runtime intake queue drained (`drained=1`), and (6) intake fenced/closed against further acceptance of `dispatch_id` — with zero subsequent contradicting facts and zero `PENDING` admission barriers.
  - *Unreachable-Epoch Prior Proof (`F03-T01` vs `F03-T02`)*: A previously persisted complete 6-scope irreversible `STOP_CONFIRMED` proof MAY be re-evaluated only if no revocation, no contradiction, and no trust-assumption break occurred; an incomplete proof (e.g., child activity `STOP_UNKNOWN`) MUST remain `STOP_UNKNOWN` even if the old epoch becomes unreachable.
- **`STOP_UNKNOWN`**: Required whenever any of the 6 scopes is unverified, a query fails/times out, a child activity is unknown (`B2-T07`), or observation consistency is uncertain (`_stop_history` uncertainty). Retains active ownership (`HELD` / `RELEASE_PENDING`) and blocks Release/Takeover.

---

## 6.5 Mock Runtime vs Future Real Runtime Trust Isolation

- **Strict Isolation**: `FakeStarter` (Track A) and `MockRuntime` (Track B) are synthetic in-process test harnesses operating under single-isolate trust assumptions (`RV05`–`RV10`). Their in-memory registry handles, synchronous file renames, and local `BEGIN IMMEDIATE` locks **DO NOT** transfer trust to a Real Runtime.
- **Real Runtime Gate**: Real DSH Runtime (`B3`) remains **`BLOCKED`**. Any future Real Runtime integration requires separate authorization, independent network/process authentication, provider-verified fencing/idempotency proofs, and empirical testing of all 6 stop scopes under real process trees and network partitions. **Zero Real Runtime processes were started in this research round.**
