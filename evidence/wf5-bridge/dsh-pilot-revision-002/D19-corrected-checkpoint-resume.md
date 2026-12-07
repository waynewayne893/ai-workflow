# D19 — Corrected Checkpoint and Resume Candidate

- Task: WF5-BR-DSH-PILOT-REVISION-002
- Fix target: R09 P1 — checkpoint -> sessionId must not be the engineering recovery mapping.
- Basis: R01-R09 review; M02 session/resume facts; existing Bridge checkpoint candidate (cited by R09 at experiments/wf5-bridge-b2/src/checkpoint.ts#L34).

## 1. Four separated layers

| Layer | Nature | Content | Must not substitute |
|---|---|---|---|
| L1 Vendor Session Resume | Native DSH session/resume + agents.resume | Restores persisted session, repairs interrupted final turn, sends no new input; rejects subagent/missing/owned (M02) | WF5 engineering checkpoint; does not provide engineering artifacts or authorization evidence |
| L2 WF5 Engineering Checkpoint | Existing Bridge engineering capability (Mock already has candidate summary, independent registration, receiver verification) | Artifact manifest, summary, receiver verification, authorization binding; independent of session id | Not sessionId; not a native session snapshot |
| L3 Cross-Attempt Engineering Continuation | Engineering control layer | New attempt restores from L2 artifacts; receiver verification + new Core authorization required | Not session/resume; sessionId is auxiliary only |
| L4 Ownership / Authorization Transfer | Core authority | Claim/Release, ownership version, Single Active Owner, One Active Task per Runtime | No native event or session id can grant ownership |

## 2. Corrected candidate interface (text only; no new shared protocol fields)

```ts
interface EngineeringCheckpointView {
  checkpointId: string;
  dispatchId: string;
  attemptId: string;
  artifactManifestRef: string;       // existing Bridge engineering artifacts
  summaryRef: string;                // existing Bridge summary
  receiverVerificationRef: string;   // receiver's independent verification
  authorizationBindingRef: string;   // Core authorization binding
  producerInstanceId: string;        // external binding, not native
  ownershipVersion: number;          // provided by Core
}

interface ContinuationGrant {
  checkpointId: string;
  targetAttemptId: string;
  coreAuthorizationRef: string;      // must be newly granted by Core
  receiverVerificationRef: string;   // must be verified
}

interface EngineeringResumeResult {
  attemptId: string;
  status: "CONTINUED" | "REJECTED" | "BLOCKED" | "CONFLICT";
  nativeSessionIdHint?: string;      // auxiliary only; never authorization
  remainingUnknowns: string[];
}

interface CheckpointSurface {
  checkpoint(dispatchId: string): Promise<EngineeringCheckpointView>;
  resumeEngineering(grant: ContinuationGrant): Promise<EngineeringResumeResult>;
  nativeSessionResume?(sessionId: string): Promise<void>; // explicitly auxiliary
}
```

## 3. P1 correction points

- `checkpoint -> sessionId` is no longer a recovery mapping; `nativeSessionIdHint` is auxiliary only.
- Continuation requires both `receiverVerificationRef` and `coreAuthorizationRef`.
- If `sessionId` is later required as a formal interface field, it is a NEW REQUIREMENT; otherwise it stays in the Bridge-local auxiliary index.
- No Shared Contract or experimental.3 field is added or changed.
- No new module or package is created; this is an existing-Bridge interface description.

## 4. Denial, failure and recovery

| Condition | Behavior |
|---|---|
| No new Core grant | REJECTED |
| Receiver verification missing/failed | BLOCKED |
| Artifact/summary mismatch | BLOCKED |
| ownershipVersion / attempt conflict | CONFLICT; keep both sides |
| Native session missing | Do not auto-declare engineering continuation; decide from artifacts + authorization |
| Interrupted tool effect unknown | UNKNOWN; no automatic retry |
| Critical scope unknown | Retain ownership; do not release |

## 5. Mock verification

- Reuse existing Bridge checkpoint Mock and M03 materials.
- Do not create a new module.
- Do not start a real Runtime.
- No new tests are claimed as executed here.
