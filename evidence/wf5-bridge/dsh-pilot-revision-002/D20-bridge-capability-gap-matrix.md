# D20 — Updated Bridge Capability and Gap Matrix

- Task: WF5-BR-DSH-PILOT-REVISION-002
- Fix target: R09 P2-a — evidence baseline and BSCEA convergence.
- Basis: R03/R04; AGY-003; M02; M03.

## 1. Historical validation reconciliation

| Item | Status | Note |
|---|---|---|
| 3 Schemas | Mock completed | Draft 2020-12; includes negative probes |
| 16 M03 fixtures | Mock completed | M03 original delivery |
| 34 Envelopes | Mock completed | 25 M03 + 8 M02 examples + 1 process-exit observation |
| 1 Capability Descriptor | Mock completed | AGY-003 |
| 3 negative probes | Mock completed | Wrong fixture version, extra Envelope field, Descriptor missing verify_stop; all rejected |
| M03 D05/D08 | Historical status preserved | "Not formally validated" was true at original delivery; later AGY-003 Mock completion is registered in this revision; history is not rewritten |
| FIX02 | Two rounds, 115/115 each | AGY-003 overall remains REQUEST CHANGES |
| INT-FIX02-F01-F03 | BLOCKED (blocking findings preserved) | Not closed; original descriptions not restated here |
| F04-F07 | Original IDs and decisions preserved | No reclassification |
| INT-R04 full type check | UNVERIFIED | Preserved |
| M01-D03, WF5-JOINT-G0-018 | PARTIAL | Preserved |
| M03-F06 historical usage | UNKNOWN | Preserved |

## 2. BSCEA capability classification (adopts R04)

| Capability | Classification | Revision note |
|---|---|---|
| Dispatch / Instance binding | EXISTING PARTIAL IMPLEMENTATION | FIX02 already has task fingerprint, instance, Epoch, commit generation; real Supervisor authoritative binding still lacks evidence |
| Logical Task Key / Attempt Key | ALREADY IMPLEMENTED IN MOCK | Reuses Global Ownership, Stage, Attempt, independent Dispatch keys |
| Launch reconciliation | EXISTING PARTIAL IMPLEMENTATION | Persistent Intent, lost response, original Dispatch reconciliation and controlled redelivery implemented; trusted RUNNING vs not-started conflict blocked by INT-FIX02-F03 |
| Approval boundary | BLOCKED BY RUNTIME AUTHORIZATION | Mock has admission/eligibility checks; real enforcement, approval source and revocation belong to P1/E05-D |
| Event normalization | ALREADY IMPLEMENTED IN MOCK | Normalizer/Envelope/request-response correlation exist; real source proof and post-reopen authoritative binding still missing |
| Checkpoint / Resume | ALREADY IMPLEMENTED IN MOCK | Engineering checkpoint has candidate summary, independent registration, receiver verification; checkpoint -> sessionId is auxiliary; new interface field = NEW REQUIREMENT |
| Cancellation / stop proof | EXISTING RESEARCH GAP | Mock separates cancel request from six-scope stop; real Supervisor evidence pending; if cancel(dispatchId) relies on whole-process close, the Runtime must first be proven to carry only that task and its downstream |
| Evidence lifecycle | BLOCKED BY JOINT PROTOCOL | Pending association, history retention and conditional commit exist; real trust domain, pending evidence and release witness remain P2 candidates |
| Core Claim / Release | ALREADY IMPLEMENTED IN MOCK | SyntheticCore demonstrates the authority boundary; INT-FIX02-F01 blocks engineering conclusions about accepting release witnesses; global Claim/Release remains Core |

## 3. BSCEA convergence

- BSCEA is retained as an existing-Bridge gap description and interface draft.
- There is no basis for an independent module.
- No new package or directory is created in this revision.
- A future independent module would require separate project authorization.
