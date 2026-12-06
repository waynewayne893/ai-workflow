# D10 — Resource, Scope & Governance Compliance (`WF5-BR-B2-INTEGRATION-AGY-002`)

- **Authorization ID**: `WF5-BR-B2-INTEGRATION-AGY-HAR-002`
- **Risk Level**: `R2 — Limited Independent Static and Mock Verification`
- **DB-02 Receipt**: [`D10-db02-review-receipt.json`](D10-db02-review-receipt.json)
- **Manifest**: [`D11-SHA256SUMS`](D11-SHA256SUMS)

## Compliance Attestation

1. **Compute & Subscription Scope**: Executed solely within existing Antigravity / Google AI Pro environment. Zero extra cost, zero external paid APIs, and zero child subagents spawned.
2. **Zero Package / Dependency Installs**: Ran preinstalled Node `v22.23.5`, Python `3.12.16`, `/opt/pipx/venvs/check-jsonschema/bin/python` (`jsonschema 4.26.0`), and `git 2.56.1`. Because `tsc` is absent in the base environment, `tsc` was NOT installed and **`INT-R04` remains `UNVERIFIED`**.
3. **Read-Only Candidate Preservation**: FIX01 candidate commit `e9bd2a408e50850526bd40f9fda924367ecb44b4` (`fix/wf5-bridge-b2-integration-fix01`), parent `9d0535e02da38b436109c93222adc375872ecf20`, historical M01/M02/M03/Integration/AGY-001 evidence, formal `main` (`ed637c00109c206803b13dba512c190bf22c820f`), `docs/v5/shared-contract.md`, and `0.2.0-experimental.3` schemas remain strictly unmodified (`candidate_files_unchanged: true`, `protected_files_touched: []`).
4. **Isolation & No Production Side Effects**: All tests ran against temporary archive checkouts with temporary filesystem state directories; no real DSH runtime or production environment was invoked.
5. **Delivery Scope & Secret Hygiene**: All new files reside exclusively under `evidence/wf5-bridge/b2-001/integration-agy-002/` on `review/wf5-bridge-b2-integration-agy-002` (`HEAD^ == e9bd2a408e50850526bd40f9fda924367ecb44b4`), with UTF-8 encoding (zero BOM), full SHA-256 manifest verification, zero leaked credentials/tokens, and a single delivery receipt comment on Issue `#5`.
