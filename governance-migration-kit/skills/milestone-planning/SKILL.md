---
name: milestone-planning
description: When planning or closing a milestone, define requirements, deliverables, verification and exact exit gates.
---

# milestone-planning


## Trigger
Creating/revising `implementation-plan.md` or requesting milestone completion.

## Procedure
1. Read goals, requirements, current state and known blockers.
2. Classify historical milestones separately from current/future controlled milestones.
3. For active milestone record Goal, related SC/REQ/NFR, In/Out Scope, Deliverables, Acceptance Criteria, Verification, Evidence and Exit Gate.
4. Plan verification commands appropriate to stack; do not make up tooling not present.
5. Explicitly mark long/expensive/production checks approval-gated.
6. Require independent reviewer where project workflow says so; self-review alone does not meet that gate.

## Output
Milestone plan with `PLANNED/IN_PROGRESS/BLOCKED/READY_FOR_ACCEPTANCE/COMPLETE`; unproven work must not be COMPLETE.
