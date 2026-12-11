## Codex governance, project agents and skills — ADD to existing AGENTS.md

Project original goals and accepted requirements override process suggestions by skills. The main thread is **Coordinator** and must follow `governance-migration-kit/COLLABORATION_POLICY.md` while the kit is present; after installing, retain that policy as `docs/codex-collaboration.md` or an equivalent project file and refer to its actual location. Do not replace existing AGENTS.md wholesale.

### Named agents (project scope)

- `governance_assessor`: baseline, original goal, current state, migration plan. Cannot review own work.
- `assessment_reviewer`: independent first gate; review only, no edits.
- `governance_migrator`: implement approved governance migration; no product changes.
- `evidence_verifier`: independent safe tests/evidence check.
- `migration_reviewer`: independent final governance gate; no edits.
- `governance_fixer`: only explicit reviewer findings; not reviewer.
- `milestone_reviewer`: after migration, checks single product milestone Exit Gate.

Spawn and WAIT between phases; never run writer and reviewer simultaneously on mutable project docs. If custom subagents unavailable, use separate Codex sessions. Subagents inherit the parent's permission policy; no role text can enforce a distinct sandbox.

### Skills

- Before scope changes: `.agents/skills/scope-guard/SKILL.md`.
- Brownfield requirements: `.agents/skills/requirements-reconstruction/SKILL.md`.
- Milestones: `.agents/skills/milestone-planning/SKILL.md`.
- Acceptance: `.agents/skills/acceptance-audit/SKILL.md`.
- Smoke: `.agents/skills/smoke-verification/SKILL.md`.
- Reviewer findings: `.agents/skills/reviewer-corrections/SKILL.md`.
- Agent improvement experiments only: `.agents/skills/harness-lessons/SKILL.md`.

Statuses cannot be guessed, and deterministic pre-commit never makes semantic completion decisions. Future milestone closes only on actual Exit Gate evidence and independent Codex reviewer PASS. Do not automatically launch Google Harness².


### Greenfield project-only roles and gates

- Before greenfield goal drafting: `.agents/skills/project-goal-discovery/SKILL.md`.

- `project_planner`: goal draft first; only after owner goal approval create requirements and milestones.
- `planning_reviewer`: independent review of goals, plan or initial baseline, each in a new Codex session/context.
- `project_bootstrapper`: initialize accepted governance matrix, skills, state without implementation.
- `milestone_executor`: implement current milestone only after approved baseline.
- `milestone_reviewer`: separate independent acceptance gate for each milestone.

New projects must follow `governance-migration-kit/GREENFIELD_WORKFLOW.md` until bootstrap has been accepted. **The human owner must explicitly approve goal and detailed plan** before product implementation. Never manufacture an approval document or infer owner approval from a Codex review PASS.
