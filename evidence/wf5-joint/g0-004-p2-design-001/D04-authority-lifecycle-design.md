# D04 · AUTHORITY-LIFECYCLE-DESIGN *(Workstream B)*

- **Task ID**: `WF5-G0-004-P2-DESIGN-001` | **Reference**: `WF5-JOINT-G0-027`

---

## 4.1 Core Global Authority Invariant **[CANDIDATE DESIGN]**

- **Core retains sole global Claim and Release authority** (`WF5-INV-001`, `WF5-INV-009`, `WF5-INV-016`).
- Bridge may validate, project, reconcile, and mint domain-sealed *evidence witnesses*, but Bridge **NEVER** mutates global ownership state or exercises Standalone Authority. **Standalone Authority is explicitly rejected in this design.**

---

## 4.2 Authority Binding Candidate Model **[CANDIDATE DESIGN]**

Every control domain is anchored to an immutable **Control Domain Identity** rather than transient in-memory objects (`WeakMap<Controls>` or relative paths):

```text
ControlDomainAnchor (persisted alongside authoritative store):
  domain_id            : immutable UUID / canonical identifier bound to store creation
  canonical_store_id   : realpath / storage-backend immutable identity (blocks symlink aliasing)
  authority_generation : monotonic uint64 (incremented on every trust-root or revocation-store change)
  trust_root_binding   : pinned issuer/authority descriptor (Mock: registry seal; Prod: keyset/SPIFFE ID)
  revocation_store_ref : mandatory bound revocation ledger identity + revocation_revision
```

1. **Establishment**: When a Control Domain is initialized, its `ControlDomainAnchor` binds the canonical store identity, pinned authorities (`eventSources`, `dshAuthority`, `dshTransport` / `Starter` trust binding), and mandatory revocation ledger.
2. **Retention Across Reopen/Restart (`INT-FIX02-F02` Closure)**: Reopening the same canonical store (`realpathSync` or storage UUID) MUST attach to the existing `ControlDomainAnchor` and persisted `revocation_store_ref`. Constructing a new/cloned `Controls` object with different or detached authority handles MUST fail closed (`AUTHORITY_BINDING_MISMATCH`) instead of silently adopting caller-created registries or ignoring persisted revocations.
3. **Witness Issuance Authority (`INT-FIX02-F01` Closure)**:
   - A **`SealedReleaseWitness`** is an **immutable, deep-frozen, opaque attestation** bound to `(domain_id, global_ownership_key, dispatch_id, ownership_version, runtime_epoch, evidence_set_revision, revocation_revision, authority_generation, issued_at, witness_nonce)`.
   - **Prohibition on Caller Callbacks**: `ReleaseWitness` MUST carry **zero** caller-executable validation callbacks (`current()`, `stillAuthorized()`).
   - **Verification at Core**: Core verifies (a) witness authenticity via Core-registered issuer authority (Mock: module-private `WeakMap` seal bound to registered `Bridge` domain; Production: cryptographic signature/MAC), (b) `domain_id` and `ownership_version` match Core's active grant, and (c) `evidence_set_revision`, `revocation_revision`, and `authority_generation` are still current at Core's Commit Linearization Point (`T_decide`). Plain objects, shallow/deep clones, mutated witnesses, stale-revision witnesses, and cross-Bridge witnesses are deterministically rejected.

---

## 4.3 Revocation Lifecycle & Old-Authorization Non-Resurrection (`RV07` / `INT-FIX02-F04`) **[CANDIDATE DESIGN]**

Raw 4D capability state (`support`, `evidence`, `availability`, `admission`) remains strictly independent from **`EffectiveExecutionEligibility`**.

- **Lifecycle States of an Authorization Grant**: `ISSUED_PENDING_EFFECTIVE` → `ACTIVE_ELIGIBLE` → `{EXPIRED | REVOKED_STICKY}` → *(only via independent new grant)* `SUPERSEDED_BY_NEW_GRANT`.
- **Anti-Resurrection Rule (`WF5-INV-012`)**: Once an authentic revocation covers scope `S = (adapter, environment, operation, runtime_scope, authorization_version)` for window `[t_eff, t_until]`, any prior `ALLOWED` grant `G_old` with `G_old.issued_at <= t_until` (or whose authority sequence precedes the revocation) enters **`REVOKED_STICKY`** permanently. Passage of time past `t_until` NEVER restores `G_old`.
- **Unobserved Window & Post-Hoc Historical Revocation (`RV07`)**:
  - **Persistence at Ingestion of Authentic Revocation**: An authentic revocation MUST be persisted to the monotonic revocation ledger upon observation/ingestion if it was valid for any window overlapping or preceding an active grant — even if zero eligibility checks occurred during `[t_eff, t_until]` (an unobserved revocation window is NOT "no revocation happened").
  - **Post-Hoc Historical Authenticity Gate**: Late-arriving historical revocation records MUST pass strict issuer authenticity verification (`EL-INV-1`) before being accorded historical authority; unauthenticated post-hoc records are rejected (`REJECTED_UNTRUSTED`).
  - **Legal Scoped Recovery**: Restoring eligibility requires a **new, independent, scope-matched, role-matched, version-matched** grant `G_new` issued strictly after the revocation boundary.
  - **[OPEN RESEARCH QUESTION — `rv07c` Active-Window Supersession]**: Two candidate sub-policies exist when `G_new` is issued while `now < rev.valid_until`:
    - *Sub-policy R1 (Strict Window Lock — Safer Default)*: `G_new` cannot become effective until `now >= rev.valid_until` unless accompanied by a higher-rank explicit revocation-lift record referencing `revocation_id`.
    - *Sub-policy R2 (Explicit Override Re-Grant)*: `G_new` may override an active revocation during `[t_eff, t_until]` ONLY if it carries an explicit `supersedes_revocation_id` signed by equal-or-higher authority; ordinary timestamp-newer `G_new` without explicit override is rejected. *(Requires G0-004 ruling before freezing `J05`.)*

---

## 4.4 Mock Authority Registration vs Production Trust Root Boundary

| Dimension | Mock Trust Registration (`G0-003-A` / `B2`) | Production Trust Root (`G2`–`G4` / Real Runtime) |
| --- | --- | --- |
| **Issuer Identity** | Module-private `WeakMap`/Symbol brand pinned to canonical `ControlDomainAnchor` | Cryptographic workload identity (mTLS / SPIFFE / signed JWS) verified via KMS/HSM root |
| **Witness Integrity** | `Object.freeze` + Core-registered private handle lookup + canonical store revision check | Detached cryptographic signature over canonical witness payload + monotonic fencing token |
| **Revocation Persistence** | Local canonicalized `realpath` append/versioned revocation store with `authority_generation` | Replicated tamper-evident revocation log + synchronized trusted clock / monotonic epoch service |
| **Trust Ceiling** | Single-host/single-process honest runtime (cannot defend against in-process debugger/memory patching) | Cross-host adversarial network defense with hardware/OS process isolation |
