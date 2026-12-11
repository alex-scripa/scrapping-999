# PROMPT 02 — Codex: имплементация согласованной brownfield-миграции

Ты — Migration Agent. Прочитай `governance-migration-kit/README.md`, `FAQ.md`, `docs/brownfield-assessment.md`, `docs/brownfield-migration-plan.md`, исходные проектные источники и findings independent Codex assessment_reviewer. Assessment/plan должны иметь сохранённый независимый Codex verdict APPROVE в docs/governance-reviews/assessment-review.md; при отсутствии — остановись.

## Цель

Внедрить в **существующий проект** матрицу соответствия, доказательную traceability, controlled milestones, Codex skills и безопасную проверку артефактов. **Production behaviour должен оставаться неизменным.** Не переходи к новой product-feature реализации.

## Безопасность

- Сначала запиши текущую branch/HEAD/git status и инвентаризацию существующих путей. Не перезаписывай существующие файлы шаблонами.
- Если рабочая копия содержит пользовательские изменения — сохрани их, работай additive и не меняй чужие незакоммиченные файлы без причины; не делай reset/force checkout.
- Документы из `templates/` — только scaffolding. Не переносить шаблонные NFR, статусы и метрики как реальные факты.
- При конфликте двух источников правды сформулируй divergence и укажи `OPEN`, не выбирай текущий код лишь потому, что он существует.
- Historical milestone ≠ `COMPLETE` по новым exit gates.
- Не запускай expensive/production/destructive проверки и не отключай sandbox.
- Не делай push/merge. Не делай commit без явного разрешения пользователя.

## Выполняй этапы

**MGOV-0 — Baseline.** Создай `docs/migration-baseline.md`: дата, branch, SHA, git status, источники, baseline files, ограничения и конфликтные источники.

**MGOV-1 — Goals.** Адаптируй/аккуратно объедини `PROJECT_GOALS.md` с исходным проектом: Problem, Primary Goal, SC, In/Out scope, invariants, source provenance; explicit OPEN items.

**MGOV-2 — Requirements.** Создай/обнови `requirements.md` со всеми подтверждёнными/восстановленными REQ и NFR. Для каждого: стабильный ID, source, ORIGINAL/DERIVED/OPEN, acceptance, SC. Не придумывай feature requirements для готовой технической реализации.

**MGOV-3 — Specification.** Документируй Current vs Planned. Укажи architecture divergence без рефакторинга.

**MGOV-4 — Milestones.** Сохрани исторические ID/номера. Отдели Historical от Current Controlled и Future. Для текущего milestone и будущих определи Goal/REQ/SC/Scope/Deliverables/verification/evidence/Exit Gate. Следующий продуктовый milestone не начинать.

**MGOV-5 — Acceptance.** Создай/обнови `docs/acceptance.md` или существующий `acceptance.md` по приоритету проекта. Статусы строго: `Выполнено`, `Частично`, `Не выполнено`, `Неприменимо`, `Неподтверждено`. Каждый REQ/NFR ровно один раз. Для `Выполнено` — фактическое evidence (существующий путь, проверяющий тест, наблюдаемый результат с revision); source alone не доказывает поведение. Отсутствие данных = `Неподтверждено`.

**MGOV-6 — Testing/Smoke.** Сохрани реальные существующие команды и fixtures; опиши `docs/testing.md`. Определи минимальный safe end-to-end smoke. Настрой `scripts/smoke.sh` только если safe и реализуемо без production/секретов; иначе оставь non-zero placeholder и `NOT CONFIGURED`. Не утверждай `PASS` без запуска.

**MGOV-7 — State/History.** Обнови `PROJECT_STATE.md` с current milestone, последними реально выполненными checks, blockers, next action, Do Not Start Yet. `CHANGELOG.md`: только фактические изменения миграции, никаких реконструированных задним числом событий.

**MGOV-8 — Skills/Agents/Automation.** Копируй skills из kit в `.agents/skills/` через `python governance-migration-kit/scripts/install_skills.py --repo . --apply` **только после проверки списка конфликтов**. При conflicts: ручной merge, не заменяй. Установи проектные роли через `python governance-migration-kit/scripts/install_agents.py --repo .` (dry-run) и затем `--apply` только если нет конфликтов. Не перезаписывай `.codex/config.toml`, а предложи merge секции `[agents]` из `templates/codex-config-snippet.toml`. Добавь небольшие правила вызова из `templates/AGENTS.addendum.md` в существующий `AGENTS.md`, сохрани project-specific instructions. Скопируй валидатор в `scripts/update_progress_artifacts.py` только если нет конфликта, иначе сравни и объедини вручную. Опциональный pre-commit НЕ включать: предложи интеграцию с существующими hooks и оставь на одобрение review.

**MGOV-9 — Verification/Handoff.** Проверь тождество ID requirements ↔ acceptance, корректность statuses/evidence, ссылки SC/M, `python scripts/update_progress_artifacts.py --write-summary`, `python scripts/update_progress_artifacts.py --check`. Запусти tests валидатора из kit, а product fast tests — только если безопасно. Smoke запускать только после оценки безопасности. Все фактические команды, версии и результаты задокументируй.

## Stop conditions

Если нет original goal, requirements невозможно восстановить без владельца или обязательные изменения затрагивают business logic — зафиксируй BLOCKER и не придумывай выход. Не объявляй MIGRATION PASS самостоятельно.

## Output

Короткий markdown handoff: branch/HEAD, altered paths, counts by status, current milestone, tests + exact results, smoke configured/executed/result, known conflicts, open decisions, next action, замечания для independent Codex migration_reviewer.

Финальный статус: `READY_FOR_INDEPENDENT_REVIEW`, а не `COMPLETE`.
