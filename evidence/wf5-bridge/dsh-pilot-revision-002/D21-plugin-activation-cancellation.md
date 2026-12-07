# D21 — Plugin Activation and Cancellation Corrections

- Task: WF5-BR-DSH-PILOT-REVISION-002
- Fix targets: R09 P2-b (Profile activation/rollback) and P2-c (cancellation scope).
- Basis: R02/R05/R09; sdk-app README; Creator note; plugin-manager operations (as cited by R09).

## 1. Profile activation and rollback

| Profile / scenario | Activation semantics | Rollback semantics | Security boundary |
|---|---|---|---|
| Full SDK sdk | startup-only; hmr disabled; saved Profile change requires restart; package replacement requires restart | Package manager checks version/compatibility; some rejection paths restore manifest/lockfile and reinstall; download cache may remain | Saved configuration != actual activation; package rollback != Host side-effect recovery |
| HMR-capable profile | New bundles can hot-activate; package replacement still requires restart | Package/config rollback | Already executed code, external side effects and running processes are not guaranteed to be undone |
| Creator / Standard + plugin_manager | Same plugin_manager and permission checks; plugin registers services/tools/events in the Host process; Profile changes persist and affect shared sessions | Package-state rollback possible | No independent OS boundary; no portable "Session Plugin" security contract |
| sdk-minimal | No plugin manager; comparison candidate | Not applicable | Default full access cannot be used directly for restricted execution |

### Key corrections

- Full SDK sdk restart boundary must be explicit in acceptance: verify actual activation, not just "saved".
- Package rollback covers package/config state only; Host side effects (files, processes, external calls) require independent recovery and verification.
- Supply-chain integrity, pre-activation signature verification and complete external side-effect recovery remain unverified.

## 2. Cancellation and stop scope

| Entry | Cancellation capability | Scope | Stop proof |
|---|---|---|---|
| SDK stdio | No per-session cancel/close | Process-level close(); protocol shutdown is best-effort | Process exit; does not cover process tree/background/remote |
| ACP | Session cancellation exists (R02/R09 cites packages/acp/acp/src/index.ts#L367) | ACP entry; exact implementation not read in this round | Does not constitute SDK/WF5 six-scope stop proof |
| Internal Agent cancellation | Internal cancellation interface exists (R02) | Internal Agent; external reachability unverified | Does not constitute external stop proof |
| Process close | Platform termination flow | Runtime process | Single process exit; must prove single-task Runtime and downstream |
| Supervisor six scopes | External observation/control | instance, process_tree, background_jobs, child_agents, remote_runs, other_writers | Any UNKNOWN -> STOP_UNKNOWN; retain ownership |

### Key corrections

- The original D02/G4 cancellation conclusion is limited to SDK stdio.
- ACP having a cancellation interface does not mean SDK or WF5 has full stop proof.
- CANCEL_REQUESTED, Session idle, shutdown response and single-process exit must not be mapped directly to STOP_CONFIRMED.
- If cancel(dispatchId) depends on whole-process close, the Runtime must first be proven to carry only that task and its downstream.
