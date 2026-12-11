# Governance project kit v3 — Greenfield + Brownfield (Codex only)

**Choose mode before starting.** For a NEW project, do **not** run brownfield assessment. Start with `START_HERE_RU.md` → `GREENFIELD_WORKFLOW.md` → `prompts/GREENFIELD/01_GOALS_WRITER.md` after providing a user-authored `docs/idea-brief.md`. There are two hard approvals before production code: goals/roadmap and requirements/milestone plan. For EXISTING projects, use the brownfield instructions below. The kit's templates are not product facts.

**Agent modes:** Custom `.codex/agents/*.toml` where selectable; otherwise separate Codex sessions from the included prompts. No ChatGPT reviewer. Reviewers do not share the writer's context. Agent reviewer PASS does not replace owner's approval of project goals or scope.

---

## Existing project (Brownfield) — fully Codex-based multi-agent edition

This is a **standalone template**, not official Harness². It supports a half-built/brownfield Git project without writing fictional requirements or test results. Main Codex thread coordinates; independent specialized Codex agents review. **ChatGPT is not involved.**

## Start: existing project

1. Make a backup/check `git status --short`, `git rev-parse HEAD`. Preserve uncommitted work and existing docs/hooks/agents.
2. Unzip this kit to a **subfolder** `governance-migration-kit/` inside the project. Do not copy `templates/` over product docs.
3. In project root preview Codex roles:
   `python governance-migration-kit/scripts/install_agents.py --repo .`
4. Resolve conflicts, then opt in:
   `python governance-migration-kit/scripts/install_agents.py --repo . --apply`
5. Prefer named agents only when the REAL runtime tool schema supports explicitly selecting installed role names. Otherwise do not block the project: run `prompts/MANUAL_CODEX_SESSIONS.md` and use `prompts/SESSIONS/01_ASSESSOR.md` immediately. A restart might help but is not a prerequisite for manual mode. When named roles work, in the **main Codex thread**, say: `Read governance-migration-kit/prompts/00_START_HERE.md and execute it as Coordinator. Use named custom subagents and the independent review gates.`
6. Coordinator runs assessor -> independent assessment_reviewer -> (corrections) -> migrator -> evidence_verifier -> independent migration_reviewer -> (corrections) -> READY BASELINE. STOP if project intent cannot be resolved from sources, without inventing an owner decision.
7. After accepted baseline, use `prompts/05_NEXT_MILESTONE.md` for each milestone and separate `milestone_reviewer` before COMPLETE.

If custom named subagents cannot be selected, **this is not an OWNER DECISION or migration failure**. Use `prompts/MANUAL_CODEX_SESSIONS.md` and the standalone copy/paste prompts under `prompts/SESSIONS/`. All stages remain in Codex with **fresh, separate chats** for reviewers. No generic subagent is allowed to impersonate named custom roles.

## Who owns what

- Coordinator (main Codex chat) drives sequence, waits for results, and records reviewer reports verbatim in `docs/governance-reviews/`.
- Writer agents: `governance_assessor`, `governance_migrator`, `governance_fixer`.
- Independent checkers: `assessment_reviewer`, `evidence_verifier`, `migration_reviewer`, `milestone_reviewer`.
- No reviewer may approve work they authored, and the coordinator cannot manufacture reviewer PASS.

Project-scoped agent TOML files live in `.codex/agents/` after safe installation; reusable procedure skills live in `.agents/skills/` after separate safe installation using `install_skills.py`. These are different things.

## Role and skill setup

```bash
python governance-migration-kit/scripts/install_agents.py --repo .
python governance-migration-kit/scripts/install_agents.py --repo . --apply
python governance-migration-kit/scripts/install_skills.py --repo .
python governance-migration-kit/scripts/install_skills.py --repo . --apply
```

If subagent delegation is disabled in the project, manually merge `templates/codex-config-snippet.toml` into existing `.codex/config.toml`. **Do not overwrite existing configuration.** Keep concurrent writers at one for shared governance files.

The coordinator/migrator must merge `templates/AGENTS.addendum.md` into existing AGENTS.md, preserving all original instructions. Keep a copy of `COLLABORATION_POLICY.md` in `docs/codex-collaboration.md` for use after kit removal.

## Validation and smoke

After migration installs the validator in project `scripts/` and adapts actual requirements:

```bash
python scripts/update_progress_artifacts.py --write-summary
python scripts/update_progress_artifacts.py --check
python -m unittest discover governance-migration-kit/tests -v
bash scripts/smoke.sh   # only after it has been safely configured
```

Smoke placeholder exits nonzero (2): NOT CONFIGURED is not PASS. Validator mechanically checks statuses, IDs, and summary but **cannot prove semantic completion**. Independent verifier and reviewer check the actual implementation.

## Hooks, Git and safety

Do NOT automatically change `core.hooksPath`. Optional pre-commit setup follows accepted migration and review of existing hooks. No `git reset --hard`, production operations, real trading, destructive migrations, full training/backtests, automatic push/merge, sandbox bypass or fabricated CI/test claims.

Review agents inherit the parent's sandbox and approval settings. Their text instructions to be read-only are not a security boundary. For a stronger review use a separate Codex session in a read-only sandbox configured at the parent/session level.

## Google Research Harness²

This kit uses Codex-native custom agents and `SKILL.md` skills. It does not install or run Harness² recursion/evaluators, which require separate infrastructure and validation.
