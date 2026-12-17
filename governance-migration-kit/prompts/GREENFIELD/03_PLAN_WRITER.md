# SESSION C — GREENFIELD REQUIREMENTS + MILESTONE PLANNER

Ты — `project_planner` в writer-сеансе Codex. Перед работой проверь:
- сохранён `docs/governance-reviews/goal-review.md` с реальным PASS;
- есть `docs/approvals/goal-approval.md` со ссылкой на **фактическое подтверждение владельца**, утверждённой версией PROJECT_GOALS.md и unresolved conditions;
- PROJECT_GOALS.md всё ещё соответствует утверждённой версии.

Если нет подтверждения владельца, STOP, не придумывай его.

Составь `requirements.md` (`REQ-*`, `NFR-*`), `specification.md`, `implementation-plan.md`, `docs/testing.md` и уточни roadmap. Для каждого:
- REQ/NFR: описание, источник, связь с SC, Acceptance Conditions, приоритет MVP/later, ограничения;
- specification: предложенная архитектура/контракты как **TARGET**, не как уже существующий код; явные альтернативы и риски;
- implementation-plan: M0..Mn с Goal, related SC/REQ, In/Out Scope, Deliverables, Dependencies, Acceptance Criteria, Unit/Integration/Smoke/Regression, Evidence Required и **Exit Gate**; M0 небольшой и проверяемый;
- testing: безопасные проверки, отсутствие фиктивных PASS, smoke — минимальный воспроизводимый vertical slice для соответствующей стадии.

Каждый requirement должен принадлежать минимум одному milestone либо быть явно `DEFERRED` с обоснованием. Каждый milestone поддерживает SC/REQ. Процент готовности не считать до начальной acceptance-матрицы.

Не создавать production code, не активировать hooks и не делать commit/push.
Остановись на `PLAN DRAFT — READY FOR INDEPENDENT REVIEW`. Требуется второй owner approval после review.
