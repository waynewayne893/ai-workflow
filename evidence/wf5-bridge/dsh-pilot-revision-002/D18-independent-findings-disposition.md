# D18 — Independent Findings Disposition

- Task: WF5-BR-DSH-PILOT-REVISION-002
- Original research: 682b4bfd860620f4deaa5beb98f5f04c263be8bf
- Independent review: 57a6283e04f41866b53e225db137569625c658f7
- Review verdict: REQUEST RESEARCH CHANGES (preserved; not closed by this revision)
- Findings source: evidence/wf5-bridge/dsh-pilot-review-001/R01-R09-independent-static-review.md (read)

| Finding | Original issue (R09) | Revision | Basis | Remaining uncertainty | Further verification |
|---|---|---|---|---|---|
| P1 | D06 used checkpoint -> sessionId as the recovery mapping and omitted Bridge engineering artifacts, summary, receiver verification and authorization binding; affects cross-attempt continuation and takeover | D19 rewrites: vendor session resume and WF5 engineering checkpoint are separated; checkpoint -> sessionId is auxiliary only; continuation requires verified artifacts + receiver verification + new Core grant; no new shared protocol field | R09 P1; experiments/wf5-bridge-b2/src/checkpoint.ts#L34 (cited by R09); M02 session/resume facts | Formal checkpoint fields and receiver-verification format not frozen; adding sessionId as an interface field is a NEW REQUIREMENT | Yes — Codex to compare with P1 and Bridge checkpoint implementation |
| P2-a | D01, D05, D06, D08 described B2, formal Schema validation and Adapter gaps from an earlier evidence view | D20 updates the evidence baseline: records AGY-003 Mock completions; preserves M03's historical "not formally validated" status while registering later validation; BSCEA converges to an existing-Bridge gap description | R03/R04; AGY-003 reconciliation; M03 original report | The 34 envelopes, 1 descriptor and 3 negative probes were not re-executed item-by-item here | Yes — Codex to verify AGY-003 artifacts |
| P2-b | D03 described hot activation without Profile conditions and omitted existing package-manager rollback | D21 adds an activation matrix: Full SDK sdk is startup-only; HMR profiles separate; saved configuration != actual activation; package-state rollback != Host side-effect recovery | R05; sdk-app HMR/README; plugin-manager/src/operations.ts#L289 (cited by R09) | Other profile HMR details, package rollback implementation and Host side-effect recovery not read item-by-item | Yes — Codex to verify R05 |
| P2-c | D02 and G4 cancellation conclusions were not limited to SDK stdio; ACP has session cancellation, but no entry alone proves full-scope stop | D21 adds a cancellation matrix: SDK stdio, ACP, Internal Agent cancellation, Process close, Supervisor six scopes; no single entry yields STOP_CONFIRMED | R02/R09; packages/acp/acp/src/index.ts#L367 (cited by R09) | Exact ACP / Internal Agent scope and stop evidence not read from fixed source in this round | Yes — Codex to verify R02/R09 |

## Disposition

- All four findings received textual revisions.
- None is marked closed.
- P1 has priority.
- Codex independent targeted re-review remains required.
- This revision does not approve engineering write, plugin activation, Runtime use, or any shared-contract change.
