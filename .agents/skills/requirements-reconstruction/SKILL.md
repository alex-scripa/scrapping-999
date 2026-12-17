---
name: requirements-reconstruction
description: When migrating existing projects, reconstruct traceable original and derived requirements without inventing scope.
---

# requirements-reconstruction


## Trigger
During brownfield assessment and migration when existing specs are incomplete.

## Procedure
1. Identify original user requests, older requirements, plans, ADR, readmes, git issues/PRs.
2. Treat code/config/tests as **evidence of implementation**, not original project intent.
3. Preserve existing IDs; propose new IDs only for traceable individual requirements.
4. Tag each `ORIGINAL`, `DERIVED`, or `OPEN` with exact source and acceptance conditions.
5. Record contradictions separately; do not fold incompatible requirements together.
6. Cross-check success criteria and ensure traceable reference in milestone plan.

## Output
Requirements inventory plus gaps and owner decisions; do not claim historical PASS.
