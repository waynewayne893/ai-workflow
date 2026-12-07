# D03 · EVIDENCE-LIFECYCLE-DESIGN *(Workstream A)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 3.1 Storage-Agnostic Evidence Lifecycle State Machine **[CANDIDATE DESIGN]**

This protocol does **not** assume SQLite, local JSON files, or any single storage engine is the only valid substrate. Any durable substrate providing atomic conditional persistence (WAL, append-only log, relational DB, or versioned KV/CAS store) can implement these states and transitions.

```text
                       ┌──────────────────┐
                       │    UNACQUIRED    │
                       └────────┬─────────┘
          [pre-acq failure]     │ external observe / envelope receive
          ┌─────────────────────┤
          ▼                     ▼
┌───────────────────┐  ┌─────────────────────┐   [Authenticity FAIL]   ┌────────────────────┐
│ ABORTED_NO_FACT   │  │ ACQUIRED_UNVALIDATED├────────────────────────►│ REJECTED_UNTRUSTED │
│ (safe to release) │  └────────┬────────────┘                         │ (sec audit; no DoS)│
└───────────────────┘           │ [Authenticity PASS]                  └────────────────────┘
                                ▼
                    ┌───────────────────────┐   [Provably old attempt / epoch /
                    │  ADMITTED_PRE_PERSIST │    proven old generation / other task]
                    │  (UN-ROLLBACK-ABLE    ├─────────────────────────────────────┐
                    │   ADMISSION BARRIER)  │                                     ▼
                    └─────┬──────────┬──────┘                        ┌─────────────────────────┐
                          │          │                               │ HISTORICAL_NON_CURRENT  │
  [ANY persistence fail / │          │ [Durable commit PASS]         │ (history only; no block)│
   ordinary exc / TX      │          │                               └─────────────────────────┘
   rollback before commit]│          ├──────────────────────┬───────────────────────┐
                          ▼          ▼                      ▼                       ▼
   ┌─────────────────────────────────┐  ┌────────────────────────┐  ┌─────────────────────────┐
   │ ADMITTED_UNCONFIRMED_QUARANTINE │  │    PENDING_BINDING     │  │    PERSISTED_ACTIVE     │
   │ (BLOCKS Claim/Release until     │  │ (missing instance OR   │  │ (current binding,       │
   │  reconciled / adjudicated!)     │  │  unproven generation;  │  │  consistent fact)       │
   └──────────────┬──────────────────┘  │  INCL. trusted RUNNING)│  └───────────┬─────────────┘
                  │                     └───────┬────────┬───────┘              │
                  │                             │        │                      │ [Contradicts prior
                  │ [Reconciled commit]         │        │ [Instance/gen bound] │  terminal / stop /
                  │                             │        └──────────►───────────┤  binding]
                  │                             │ [Proven older gen]            ▼
                  │                             └──► HISTORICAL     ┌─────────────────────────┐
                  │                                                 │   PERSISTED_CONFLICT    │
                  │                                                 │ (BLOCKS Release/Takeover│
                  │                                                 │  until Adjudication)    │
                  ▼                                                 └───────────┬─────────────┘
   ┌────────────────────────────────────────────────────────────────────────────┴─────────────┐
   │                             ADJUDICATED_RESOLVED                                         │
   │  (Authorized decision recorded immutably; prior evidence bytes NEVER overwritten)        │
   └──────────────────────────────────────────────────────────────────────────────────────────┘

   *Post-Release Branch (from ADMITTED_PRE_PERSIST when committed owner state == RELEASED):*
     Authentic fact contradicting EITHER (MATCHED + STOP_CONFIRMED) OR (NOT_STARTED_CONFIRMED)
     ──► POST_RELEASE_CONTRADICTION_AUDIT (verified source_ref + exact observed_at; successor isolated)
```

---

## 3.2 Mandatory Lifecycle Rules & Candidate Safety Invariants **[CANDIDATE DESIGN]**

| ID | Candidate Invariant / Rule | Target Problem Closed |
| --- | --- | --- |
| **EL-INV-1** | **Authenticity Before Admission**: Evidence Authenticity (pinned issuer identity, integrity, non-replayable provenance) MUST be verified *before* entering `ADMITTED_PRE_PERSIST`. Untrusted inputs (`REJECTED_UNTRUSTED`) MUST NOT taint or DoS-block active ownership (`F01-T04`, `WF5-INV-011`). | Prevents spoofed-DoS while preserving authentic blocking |
| **EL-INV-2** | **Consistency Independent of Authenticity**: Passing Authenticity never implies Consistency. Every admitted fact MUST be checked against (a) current binding 8-tuple, (b) all previously retained terminal facts (regardless of sequence order, `F02-T01/02/06`), (c) prior `STOP_CONFIRMED` / `NOT_STARTED_CONFIRMED` proofs, and (d) same-`event_id` payload equality. | `WF5-INV-015`, `F02`, `M02-F03` |
| **EL-INV-3** | **Un-Rollback-able Post-Admission Constraint**: Once an authentic current-or-pending fact enters `ADMITTED_PRE_PERSIST`, **NO ordinary exception, local DB rollback, or temporary object cleanup may return the ownership slot to a releasable state**. Any failure before confirmed persistence MUST transition the barrier to `ADMITTED_UNCONFIRMED_QUARANTINE`, blocking Claim/Release until explicit reconciled persistence or authorized adjudication. | **`REVIEW004-F01`** (all 3 entries) |
| **EL-INV-4** | **Pre-Acquisition vs Post-Admission Separation**: Failures occurring strictly *before* external observation/evidence enters `ACQUIRED_UNVALIDATED` (e.g., local pre-call `ValueError` as in `C04-before-acquisition-control`) transition to `ABORTED_NO_FACT` and release only the ephemeral observation token without falsely locking legitimate Release. | Preserves liveness (`C04-before-acquisition-control`) |
| **EL-INV-5** | **Non-Terminal Trusted Execution Retention**: Authentic `RUNNING` (or active child/subtask) facts arriving while `execution_instance_id == null` (e.g., `drop-before-runtime`) MUST enter `PENDING_BINDING` (NOT `HISTORICAL_NON_CURRENT`), blocking `NOT_STARTED_CONFIRMED` release, unsafe replay, and checkpointless successor launch until independent generation provenance resolves them. | **`INT-FIX02-F03`** |
| **EL-INV-6** | **Symmetric Post-Release Contradiction Audit**: Authentic evidence contradicting a previously committed `RELEASED` grant MUST emit an immutable `POST_RELEASE_CONTRADICTION_AUDIT` entry (with verified `source_ref` and preserved `observed_at`) for **BOTH** `MATCHED+STOP_CONFIRMED` releases **AND** `NOT_STARTED_CONFIRMED` (`instance === null`) releases, without silently mutating successor ownership. | **`INT-FIX02-F05`**, **`INT-FIX02-F06`**, `AGY2-P05` |
| **EL-INV-7** | **Complete & Current Evidence-Set Verification**: Release decisions MUST validate a monotonic `evidence_set_revision` (or digest) spanning the entire applicable evidence set for `(global_ownership_key, dispatch_id, ownership_version, runtime_epoch)`, proving: `pending_binding_count == 0`, `conflict_count == 0`, `quarantine_barrier_count == 0`, and complete stop/unstarted applicability at commit time. | `F03`, `RV05`, `RV06` |

---

## 3.3 Epistemic Boundary (Workstream A)

- **[DESIGN ASSUMPTION]**: An external observation or authenticated event can be atomically classified into "pre-acquisition" vs "acquired/admitted" at the local adapter return boundary.
- **[UNVERIFIED PROPERTY]**: Crash survival *between* external RPC response receipt in RAM and durable write of the `ADMITTED_PRE_PERSIST` barrier (`AGY2-P04` residual gap) is not guaranteed by local storage alone.
- **[OPEN RESEARCH QUESTION]**: What exact human/policy workflow authorizes transition from `PERSISTED_CONFLICT` or `ADMITTED_UNCONFIRMED_QUARANTINE` into `ADJUDICATED_RESOLVED`, and what incident action follows `POST_RELEASE_CONTRADICTION_AUDIT` (`AGY2-P05`)?
