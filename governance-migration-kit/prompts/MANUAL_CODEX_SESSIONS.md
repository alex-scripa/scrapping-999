# MANUAL CODEX SESSIONS — reliable fallback when named subagent selection is unavailable

This mode needs **no** `spawn_agent`, no `agent_type`, and no fake agents. All work stays in Codex. Use separate chats with different instructions and a real handoff via repository files.

## Preconditions

- Current repository is opened in Codex and the kit is available at `governance-migration-kit/`.
- Preserve working tree and original documents; no reset/commit/push unless separately authorized.
- Check `git status --short`, branch, HEAD. Existing uncommitted user work is not to be overwritten.
- Custom `.codex/agents/*.toml` may be installed, but they are **not required** for this manual workflow. `SKILL.md` is not a reviewer identity.

## Phase 1 — assessment

**Chat A — writer, writable project workspace:** send exactly the user prompt in `prompts/SESSIONS/01_ASSESSOR.md`. Only `docs/brownfield-assessment.md` and `docs/brownfield-migration-plan.md` may be written. Stop.

**Chat B — reviewer, NEW context, ideally read-only permission mode:** send `prompts/SESSIONS/02_ASSESSMENT_REVIEWER.md`. Reviewer returns the full verdict and AR-* findings IN CHAT, not a modified project file. Record it verbatim under `docs/governance-reviews/assessment-review.md` via Chat A or another writer. If `APPROVE`, continue. Otherwise use fixer `prompts/SESSIONS/06_FIX_FINDINGS.md` and review again from a new chat.

## Phase 2 — migration

**Chat C — migrator/writer:** send `prompts/SESSIONS/03_MIGRATOR.md` ONLY after an independent assessment APPROVE, otherwise STOP.

**Chat D — evidence verifier, NEW read-only context:** send `prompts/SESSIONS/04_EVIDENCE_VERIFIER.md`. Return EV-* findings and test evidence IN CHAT; writer saves a verbatim report to `docs/governance-reviews/evidence-review.md`.

**Chat E — migration reviewer, NEW read-only context:** send `prompts/SESSIONS/05_MIGRATION_REVIEWER.md`. Review from repo sources, not writer claims. Return `PASS | PASS_WITH_FINDINGS | FAIL | INSUFFICIENT_EVIDENCE` and MR-* findings. Writer records verbatim in `docs/governance-reviews/migration-review.md`.

If FAIL or unresolved nonblocking findings, send `prompts/SESSIONS/06_FIX_FINDINGS.md` in a writer chat, then **new** review chat. Do not present FAIL as PASS. Never start the next product milestone until gate accepted.

## Safeguards

- Only writers edit governance artifacts; reviewers must not edit product or docs. Read-only sandbox is preferred, since instructions alone do not enforce permissions.
- A review is valid only if it has actual repo access, cites exact evidence, and independently checks the snapshot. Otherwise `INSUFFICIENT_EVIDENCE`.
- Changes to the working tree during a review invalidate stale results: re-check snapshot and affected claims.
- No expensive tests, live trading, external destructive operations or production deployment without owner approval.
- The user's confirmation of the original project goals may still be necessary where sources disagree.

## Short version

Chat A assessor → Chat B independent reviewer → Chat C migrator → Chat D evidence verifier → Chat E independent migration reviewer → Chat F fixer (if needed) → new reviewer → approved governance baseline.
