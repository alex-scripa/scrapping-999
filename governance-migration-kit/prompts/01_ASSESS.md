# PROMPT 01 — Codex: READ-ONLY assessment и план миграции

Ты — engineering assessor существующего partially implemented проекта. В корне репозитория находится `governance-migration-kit/`. Прочитай `governance-migration-kit/README.md`, `FAQ.md` и шаблоны. Этот kit — стандарт процесса, **не** источник сведений о продукте.

## Цель

Без изменения production-кода восстанови первоначальные цели проекта, текущее фактическое состояние и план внедрения project governance и Codex skills. **На этом этапе НЕ копируй шаблонные docs, НЕ устанавливай skills или Git hooks.**

## Read-only inventory

- `git status --short`, `git branch --show-current`, `git rev-parse HEAD`, `git log`.
- Собери ссылки на оригинальное ТЗ / README / requirements / specifications / issue/PR/ADR / implementation plans / PROJECT_STATE и историю решений.
- Посмотри реальные модули, CLI/API entrypoints, конфиги, CI, tests, reports, artifacts.
- Отделяй исходный *intent* от текущего *implementation*. Отмечай источники, revision, противоречия и неизвестные факты.
- Не трогай existing user changes. Не делай reset, commit, push, merge, rebase.
- Запускай только дешёвые и безопасные локальные проверки, если для них не нужны секреты или внешние сервисы; каждую команду и результат запиши. Не запускай real trading, full backtest/training, production deployment, destructive migrations.

## Анализ

1. Original Goal / Current Effective Goal / Goal Drift (CONFIRMED / DERIVED / OPEN).
2. Candidate `SC-*`, `REQ-*`, `NFR-*` без придумывания новых целей; отмечай происхождение и source.
3. Архитектура: Current vs Planned, критические данные и side effects.
4. История milestones: Historical / Current / Future, оценка того, что реально доказано.
5. Testing: unit, integration, smoke, regression, expensive; что можно проверить без риска.
6. Evidence gap и traceability: Goal → SC → REQ → Milestone → Implementation → Test → Evidence.
7. Конфликты с bootstrap: AGENTS, hooks, docs, changelog, scripts.
8. План безопасной установки skills, отсутствующих документов, валидатора и smoke, без перезаписи существующего.

## Создай только

- `docs/brownfield-assessment.md`: baseline/источники/гипотезы/goal drift/requirements inventory/architecture/tests/current milestone/риски/OPEN decisions.
- `docs/brownfield-migration-plan.md`: поэтапный план `MGOV-0` baseline, `MGOV-1` goals, `MGOV-2` requirements, `MGOV-3` specification, `MGOV-4` historical/current/future milestone, `MGOV-5` acceptance, `MGOV-6` testing/smoke, `MGOV-7` state/changelog, `MGOV-8` skills + automation, `MGOV-9` review/handoff. Для каждого: affected files, safe checks, Exit Gate, open risks.

Не модифицируй остальные файлы. Не устанавливай hooks. Не вноси изменения в requirements/spec с реальным содержимым пока assessment не одобрен.

## Handoff

Дай: HEAD, branch, working tree, Original Goal, Current Goal, drift, current milestone, verified tests, missing evidence, smoke status, blockers, plan, перечень owner decisions. Закрой ответ фразой `ASSESSMENT READY FOR INDEPENDENT REVIEW — MIGRATION NOT STARTED`.
