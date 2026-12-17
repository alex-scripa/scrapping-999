# Codex-only separation of duties

The **main Codex thread is Coordinator**. Its job is to control phases and store reviewer outputs. Use project-scoped roles from `.codex/agents/*.toml`; do not treat a `SKILL.md` as a reviewer agent.

## Agent responsibilities

| Role | Owns | Forbidden |
|---|---|---|
| governance_assessor | `docs/brownfield-assessment.md`, `docs/brownfield-migration-plan.md` | migration, review, product code |
| assessment_reviewer | independent assessment verdict (returned to coordinator) | editing assessment, approving from assessor claims alone |
| governance_migrator | migration-controlled governance artifacts | product changes, self-approval |
| evidence_verifier | independent checks of test/evidence claims | altering evidence / acceptance |
| migration_reviewer | migration verdict (returned to coordinator) | changing implementation/requirements |
| governance_fixer | corrections for specific review IDs | scope expansion, self-approval |
| milestone_reviewer | future milestone exit gate | product development or self-review |

## Brownfield Codex gates

1. Spawn `governance_assessor` and WAIT. Only assessment/plan may change.
2. Spawn FRESH `assessment_reviewer`; do not tell it the assessor's conclusions, only paths and original task. It should read original sources first. WAIT. Coordinator writes returned review *verbatim* to `docs/governance-reviews/assessment-review.md`.
3. If APPROVE, run `governance_migrator`. On other verdicts, use `governance_fixer` then a fresh reviewer; missing original intent requires the owner to decide, not another agent guessing.
4. After migration, spawn `evidence_verifier` to independently check key evidence. WAIT. Then spawn FRESH `migration_reviewer`, passing only file paths to independently reconstruct facts, and path to verifier evidence. WAIT. Coordinator records verdict verbatim in `docs/governance-reviews/migration-review.md`.
5. FAIL/INSUFFICIENT_EVIDENCE stops promotion. Fix findings via `governance_fixer` and re-review with a NEW instance, not the agent that authored the patch.
6. PASS permits a governance baseline, but never authorizes push/merge, production deployments or destructive work. Next product milestone must separately pass `milestone_reviewer`.

## Required verdicts

Assessment: `APPROVE | APPROVE_WITH_CORRECTIONS | REJECT | INSUFFICIENT_EVIDENCE`.
Migration/milestone: `PASS | PASS_WITH_FINDINGS | FAIL | INSUFFICIENT_EVIDENCE`.

Default gate policy is conservative: only `APPROVE` or `PASS` advances. `PASS_WITH_FINDINGS` requires recorded acceptance of nonblocking findings by the coordinator and their concrete follow-up, not silent dismissal.

## IMPORTANT security boundary

Codex subagents **share the parent session's sandbox/approvals and workspace**. A reviewer instruction saying 'do not edit' is a PROCESS rule, not a read-only filesystem guarantee. For stronger independent review, start a **fresh Codex session** with read-only sandbox from the parent/CLI setting, review the exact commit/working tree snapshot, and keep review docs in a separate branch/worktree or have coordinator record the verdict. Do not enable unrestricted execution or disable the sandbox to make reviews work.

## Capability-based fallback — IMPORTANT

If the session's real `spawn_agent` tool has **no custom-agent selector** (`agent_type`, or an equivalent verified selector), STOP **only automatic subagent orchestration**, not the project migration.

This is a tool/runtime limitation, not an OWNER DECISION and not an assessment finding. Do not invent `agent_type`, use `task_name` as a role substitute, or claim a custom `.codex/agents/*.toml` profile was loaded. Do not retry restarting indefinitely.

Immediately offer and follow `prompts/MANUAL_CODEX_SESSIONS.md`: each writer/reviewer is a **new, independent Codex chat** where reviewer reads the corresponding role TOML text and real repository sources. Prefer starting the reviewer with read-only permission mode. Reviewer does not edit docs; the writer records its verdict verbatim. Separate chats do not technically enforce roles, but they give genuine separate contexts and remove the unavailable named-agent dependency.

If the user already authorized Codex-only migration, the current chat may act as **Session A / Assessor** and produce only the two assessment documents under `prompts/01_ASSESS.md`. Then STOP and request the user to open a fresh Codex reviewer chat. Do not silently continue to migration.

An OWNER DECISION is required only for unresolved product intent, destructive/expensive work, conflicting requirements, or unauthorized scope changes. Tool-selectability alone is not an owner decision.

## Isolation of scope

Review is conducted against repo evidence, not the author's handoff. Distinguish what was truly checked from what is assumed. Avoid parallel edits to shared `.md` files. Do not adopt any Harness² experiment outputs as requirement status evidence unless product verification independently supports them.


## Greenfield Codex gates (new projects)

- `project_planner` drafts Goal/SC/MVP/Out-of-Scope and a **high-level roadmap only**. Independent `planning_reviewer` checks it in a new context; the **project owner must explicitly approve the goal** before any requirements/specification planning.
- After goal approval, `project_planner` creates traceable REQ/NFR, target specification and M0..Mn with mandatory Exit Gates. A NEW `planning_reviewer` checks it; the **project owner must explicitly approve the plan** before any product code.
- `project_bootstrapper` creates evidence-based initial acceptance/status, merges AGENTS/skills without overwrite, validates deterministic progress counters; NEW independent `planning_reviewer` accepts governance baseline.
- Only then `milestone_executor` may implement M0. NEW `milestone_reviewer` checks acceptance and test/smoke evidence; no self-approval.
- If runtime cannot select named custom agents, use independent Codex sessions from `prompts/GREENFIELD/`; this is not an owner decision. Never pretend generic spawned agent uses a custom role.
- Agent reviewers check correctness; **only the human project owner controls product goals, scope and acceptance of tradeoffs**. Agent cannot forge `docs/approvals/*.md`.
