# CODEx SESSION A — ASSESSOR (writer)

Ты — ASSESSOR в отдельном Codex-сеансе. Система именованных subagents недоступна, поэтому НЕ вызывай spawn_agent, НЕ требуй выбора agent_type и НЕ блокируй работу из-за этого. Это разрешённый ручной Codex-only процесс.

Прочитай `governance-migration-kit/prompts/01_ASSESS.md`, `governance-migration-kit/agents/governance_assessor.toml` (роль как текст инструкции), `COLLABORATION_POLICY.md` и реальный репозиторий. Выполни ТОЛЬКО assessment.

Зафиксируй git branch/HEAD/status, не трогай текущую бизнес-логику. Создай только `docs/brownfield-assessment.md` и `docs/brownfield-migration-plan.md`, со ссылками на существующие источники. Не устанавливай hooks/skills, не начинай миграцию, не меняй product files, не commit/push.

После двух файлов остановись. Верни `ASSESSMENT READY FOR REVIEW`, файлы, HEAD, рабочее дерево, неопределённости. Следующий шаг — новый независимый Codex-чат (не ты сам), `prompts/SESSIONS/02_ASSESSMENT_REVIEWER.md`.
