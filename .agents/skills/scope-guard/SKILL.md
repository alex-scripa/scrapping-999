---
name: scope-guard
description: Before product code changes, check project goal, requirements, milestone scope and invariants.
---

# scope-guard


## Trigger
Before beginning a product change, a refactor proposal, or a new integration.

## Procedure
1. Read `PROJECT_GOALS.md`, `requirements.md`, the current milestone in `implementation-plan.md`, and `PROJECT_STATE.md`.
2. Identify exact `SC-*`, `REQ-*`, `NFR-*` and milestone that authorize the proposed edit.
3. Compare proposed diff with milestone In Scope/Out of Scope and recorded invariants.
4. Flag unsourced features and potential scope drift; if required intent is unclear, record `OPEN` and seek explicit owner decision.
5. Do not rewrite requirements to justify implementation already in progress.

## Output
`Decision: IN_SCOPE / NEEDS_DECISION / OUT_OF_SCOPE` with IDs, sources, file scope, restrictions.
