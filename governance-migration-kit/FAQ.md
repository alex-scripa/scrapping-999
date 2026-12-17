# FAQ — multi-agent governance for Codex

**Q: Who reviews if I do not use ChatGPT?** Independent Codex subagents `assessment_reviewer`, `migration_reviewer` and later `milestone_reviewer`. Each starts a fresh context, independently checks repository sources, and returns a verdict. The main Codex thread coordinates but may not invent PASS.

**Q: How is an agent different from a skill?** A custom agent is a separate Codex context with a role configured in `.codex/agents/<role>.toml`. A skill is reusable instructions in `.agents/skills/<task>/SKILL.md`. Skills can be used by multiple agents; they are not independent reviewers.

**Q: How do I launch the flow?** Copy kit as a folder, install `.codex/agents` with the safe installer, restart Codex if needed, and prompt the main Codex thread to follow `prompts/00_START_HERE.md`. If tools do not support subagents, use the manual multi-session recipe.

**Q: Can one writer and reviewer run at the same time?** Not on shared files. Reviewers should start only after writers finish; read-heavy independent discovery can run in parallel if there is no write conflict.

**Q: Are reviewers technically prevented from editing?** No. Codex subagents inherit the parent sandbox. Instructions request no edits, but for hard read-only use a separate review session with read-only sandbox at the session level.

**Q: When does Codex stop and ask the owner?** If original goal/requirements cannot be safely reconstructed, there are conflicting approved sources, a change to goal/scope is required, a destructive/full/production action would be needed, or real approvals are needed.

**Q: Does reviewer PASS guarantee correct behavior?** No. It improves separation of duties but remains LLM judgment. Deterministic validator and safe tests are independent evidence. No evidence => Неподтверждено.

**Q: Who can mark a product milestone COMPLETE?** Coordinator after fresh milestone_reviewer PASS, only if all required exit-gate checks truly ran and passed. Writer may only say READY_FOR_REVIEW.

**Q: Should a reviewer edit acceptance?** No. Reviewer returns findings. Fixer/migrator apply changes, then a **new** reviewer checks them.

**Q: Should I install project bootstrap templates directly?** No. Template REQ IDs and goals are not actual project facts. Assess original intent before constructing requirements and acceptance matrix.

**Q: How do I view reviewers?** Codex CLI: `/subagents`. UI in supported IDE/desktop versions displays subagent activity. If your installed version does not support this feature, use separate Codex chats.

**Q: Will Harness² run by itself?** No. These are native Codex agents and skills only.

**Q: What if the project already has .codex/agents or config?** `install_agents.py` dry-run reports conflicts and refuses changes on any conflict. It never writes `.codex/config.toml`; merge `[agents]` manually only if needed. `install_skills.py` also refuses overwrite conflicts.

**Q: Do we still maintain project state and changelog?** Yes. Agent reviews improve how work is checked, but source of truth remains goals/requirements/plan; acceptance reflects evidence; PROJECT_STATE reflects current facts; CHANGELOG includes only actual project changes.

**Q: Can pre-commit determine statuses?** No. It may validate and recalculate summary, but semantic completion is set using evidence and reviews.

**Q: What if the reviewers disagree?** Keep both evidence-backed positions, use new independent review for specifically disputed facts, and ask project owner for genuinely ambiguous intent/scope. Never majority-vote an unsupported requirement into completion.


## Greenfield — новый проект

**С чего начать?** Сначала автор проекта заполняет `docs/idea-brief.md` (образец в `templates/docs/idea-brief.md`). Потом `prompts/GREENFIELD/01_GOALS_WRITER.md`, а НЕ brownfield `01_ASSESS.md`.

**Агент может сам определить цель?** Может предложить формулировку на основании твоего brief, но не утверждать её от твоего имени. После независимого review цель и высокоуровневые этапы должен подтвердить владелец.

**Когда составляем конкретные milestones?** После первого approval. `03_PLAN_WRITER.md` строит requirements/specification/M0..Mn, а `04_PLAN_REVIEWER.md` проводит review. После второго approval Codex создаёт acceptance baseline.

**Когда писать код?** Только после второго owner approval, `06_BOOTSTRAP_REVIEWER.md: PASS` и отдельного разрешения начать M0.

**Если нет named subagents?** Используй разные чаты Codex и файлы `prompts/GREENFIELD/`. Reviewer должен быть новым контекстом. Это не повод останавливать проект.

**Каков статус требований в пустом проекте?** Не выполнено, только если достоверно отсутствует реализация; иначе Неподтверждено. Любой `Выполнено` должен иметь настоящее evidence. Все placeholder-IDs из шаблонов удалить.
