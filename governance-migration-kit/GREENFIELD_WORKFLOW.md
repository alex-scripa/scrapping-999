# Новый проект — Greenfield workflow (только Codex)

Этот процесс **не** является brownfield migration. Не запускай `prompts/01_ASSESS.md`, `02_MIGRATE.md` или агентов с названием `governance_*` для первоначального greenfield-планирования.

## Цель процесса

Сначала определить **зачем** строится проект, **для кого**, **как измерить успех**, **что НЕ входит в MVP**. Только после проверки цели зафиксировать требования, архитектуру, milestones и контрольные тесты. До двух явных согласований владельца проекта нельзя начинать product implementation.

## Подготовка

1. Создай/открой Git-репозиторий; `git init` при необходимости. Сохрани существующие пользовательские изменения.
2. Распакуй архив в `governance-migration-kit/` в корне проекта. Шаблоны **не** копируй как реальное ТЗ.
3. Заполни `docs/idea-brief.md` из `templates/docs/idea-brief.md` **своими словами** либо дай тот же текст прямо в Codex-чате; не оставляй placeholder в рабочем brief.
4. Установка агентов не обязательна, если runtime не поддерживает их выбор; отдельные Codex-сессии работают без неё. Опционально preview: `python governance-migration-kit/scripts/install_agents.py --repo .` и `... --apply` после проверки.
5. Прочитай `prompts/GREENFIELD/README.md` и выполняй шаги по порядку.

## Этапы и остановки

| Шаг | Codex-сеанс (отдельный контекст для review) | Результат | Обязательный gate |
|---|---|---|---|
| G1 | `01_GOALS_WRITER.md` | `PROJECT_GOALS.md` (draft), `docs/roadmap-proposal.md`, `docs/open-questions.md` | `02_GOALS_REVIEWER.md`, затем явное согласие владельца |
| G2 | `03_PLAN_WRITER.md` | `requirements.md`, `specification.md`, `implementation-plan.md`, `docs/testing.md` (draft) | `04_PLAN_REVIEWER.md`, затем явное согласие владельца |
| G3 | `05_BOOTSTRAPPER.md` | `AGENTS.md`, `PROJECT_STATE.md`, `docs/acceptance.md`, `CHANGELOG.md`, skills/automation, smoke placeholder | `06_BOOTSTRAP_REVIEWER.md` (PASS) |
| G4 | `07_MILESTONE_EXECUTOR.md` | Только текущий M0 и необходимые тесты | `08_MILESTONE_REVIEWER.md` (PASS) |

**G1:** исходная идея принадлежит владельцу проекта, а не агенту. Reviewer проверяет качество формулировки, но не может самостоятельно санкционировать смену цели. Согласие пользователя фиксируется с источником (ссылка/текст сообщения, дата, revision goals) в `docs/approvals/goal-approval.md`.

**G2:** milestones содержат Goal → SC → REQ/NFR, deliverables, In/Out Scope, Acceptance Criteria, Test/Smoke, Evidence Required, Exit Gate. Запрещён M0 без явных критериев завершения. Согласие владельца фиксируется аналогично в `docs/approvals/plan-approval.md`.

**G3:** начальная матрица содержит каждый реальный REQ/NFR. Если требования точно не реализованы, `Не выполнено`; если доказательств нет, `Неподтверждено`. Нельзя переносить шаблонные `REQ-001` как факты. Процент только по заполненным статусам. Не включай hooks автоматически. `smoke.sh` должен возвращать non-zero, пока не настроен безопасный сценарий.

**G4:** Codex исполнитель не может объявить свой milestone COMPLETE без независимого reviewer PASS. Если автоматические именованные subagents недоступны, новые чаты Codex из `prompts/GREENFIELD/` обязательны для review.

## Переходы и запреты

- `DRAFT_GOALS → GOAL_REVIEWED → GOAL_OWNER_APPROVED → PLAN_REVIEWED → PLAN_OWNER_APPROVED → BASELINE_REVIEWED → M0_IN_PROGRESS`.
- Если review = FAIL / INSUFFICIENT_EVIDENCE, исправить замечания в отдельном writer-сеансе и повторить review в новом сеансе.
- Никакие automatic subagents, skills или Harness² не могут отменить owner approval целей и scope.
- Не изменять исходные цели по факту наличия кода; изменение через explicit change request/ADR и новые approval.
- Не выполнять commit/push/merge, production deploy, реальные платежи/торговлю или дорогие запуски без согласования.
