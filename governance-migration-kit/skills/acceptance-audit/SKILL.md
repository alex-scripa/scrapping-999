---
name: acceptance-audit
description: Before changing docs/acceptance.md, audit each requirement status against independent test and implementation evidence.
---

# acceptance-audit


## Trigger
Updating requirements statuses, finalizing a milestone, or evaluating migration baseline.

## Procedure
1. Read requirements, milestones and current acceptance. Resolve canonical path `docs/acceptance.md` else root `acceptance.md`.
2. Verify every REQ/NFR appears exactly once and all IDs are stable.
3. Locate precise evidence for any `Выполнено`: implementation files, tests and observed result/CI report, revision; source-file presence alone is insufficient for behavioural claims.
4. `Частично`: proven completed part + concrete missing work. `Не выполнено`: known not met. `Неприменимо`: reason. `Неподтверждено`: insufficient evidence.
5. Never treat assertions in acceptance or PROJECT_STATE as evidence on their own; use independent sources.
6. Recalculate with `python scripts/update_progress_artifacts.py --write-summary` and verify `--check` if installed.
7. Do not change product code or core goals during audit.

## Output
Updated matrix plus `ID/status/evidence/remaining`, summary and blockers. Never fabricate tests, counts or run IDs.
