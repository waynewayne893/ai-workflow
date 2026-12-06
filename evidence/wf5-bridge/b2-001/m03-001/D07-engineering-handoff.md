# D07 — Engineering Handoff

- Task: WF5-BR-B2-M03-001
- Deliverables: 16 synthetic fixtures across FX01–FX08, grouped in D02–D05.
- All observations are `SYNTHETIC`; no `CONTROL_DECISION`; no real Runtime evidence.
- Research status: PARTIAL. Formal schema validation and Envelope conversion remain for Codex.

## Codex tasks (not implemented here)

1. Validate every fixture object against the provided `0.2.0-experimental.3` schema using a real JSON Schema validator.
2. Convert selected fixtures to the formal Native Event Envelope excerpt semantics (interface version, identity correlation, launch/stop observation, binding).
3. Implement/verify the candidate B2 assertions referenced by the fixtures; do not treat references as existing passing tests.
4. Confirm `launch_observation` and `stop_observation` handling: no native observation directly grants `STOP_CONFIRMED`; any unknown scope keeps `STOP_UNKNOWN`.
5. Add formal negative tests for identity conflicts, conflicting terminals, late/duplicate events, launch response loss, and downstream stop unknowns.
6. Review `unknowns` and keep explicit UNKNOWN/PARTIAL states; do not synthesize missing identity.
7. Keep formal DB-02 execution enum normalization in Codex; D10 is a raw receipt only.

## Fixture usage contract

- `native_inputs` are synthetic scenario labels/parameters; they do not represent a complete method list.
- `observations` are synthetic facts; `source` labels distinguish Supervisor/Bridge/Core/transport roles only within the synthetic scenario.
- `unknowns` must remain visible in any downstream Envelope; do not silently drop or fill.
- `formal_assertion_refs` are traceability labels (B2-Txx), not evidence that assertions exist or pass.
- `fixture_id` is stable within the archive; do not reuse for a different scenario.
- `observed_at` is a synthetic integer clock, not wall-clock time.

## Handoff boundaries

- No Native Adapter implementation, no standalone authority, no shared-contract modification, no B3 runtime.
- No claim of experimental.3 compatibility or Human acceptance.
- D08 is reconstructed from the session report; not byte-identical to an unretrieved historical file.

## Suggested next authorization

- Codex independent schema validation + formal assertion implementation.
- M03 independent acceptance review.
- B3 real-runtime planning only after separate Human authorization.
