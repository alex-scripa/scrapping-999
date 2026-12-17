# Migration baseline — 2026-10-30

BROWNFIELD / Session C / governance_migrator. Основание: явное поручение владельца выполнить Session C и независимый [APPROVE](governance-reviews/assessment-review.md). Автор не принимает миграцию. Current handoff: READY_FOR_INDEPENDENT_REVIEW; acceptance baseline ещё не принята.

## Snapshot и соответствие review

Branch `master`; HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5` + dirty tree. До записи миграционных файлов: 333 существующих tracked/untracked non-ignored файла, 51 modified tracked, 147 untracked, staged 0. Точный входной manifest, полный porcelain status и diffstat: [input-snapshot.json](evidence/migration-2026-10-30/input-snapshot.json).

Проверено Python SHA-256 по алгоритму reviewer: unique existing paths из `git ls-files --cached --others --exclude-standard -z`, Python sort, UTF-8 `path + NUL + lowercase SHA256 + LF`.
Архив `docs/governance-reviews/history/assessment-review.2026-10-30.c213c340d036.md` имеет SHA-256 `c213c340d0361d2e382cbf5158b0183791e5f36afdec0c0bf26f5368a8ee5be5`.
Исключение этого архива и подстановка того же хеша для активного review дают 332 файла и **точное совпадение** с reviewed manifest `8089c1aedc456066a83680c9542e3c1a01d52f5f385334b5fba77e26c7c3bae0`. После review writer только сохранил отчёт и архивировал предыдущий.

Неизменённые входы:

| Источник | SHA-256 |
|---|---|
| owner-requirements.ru.md | 65bdaa64c286ca28c09e885401119bd557035f98977432d6bb2bdac0725ede80 |
| owner-requirements-matrix.md | d0f853f3e9bd49f49b6319115fe149b4f2b4ff201bc038086bb4eaa55afea6e9 |
| brownfield-assessment.md | d8c1983f98cc8779953164e107f9d3995ae5fde52084cb92f6ccc1c582cf026f |
| brownfield-migration-plan.md | 64124d409d7fb52da84e6ef6233fc87a8842c264be95c807e3a14e6b57d768a2 |
| активный assessment-review.md | c6c6838726f00198d04b05802f5468675cd2f1c5d25b560c30e5231cd4ea17fb |

Это идентификация содержимого, не backup и не Git commit. Проверка финального scope сравнивает **все** входные файлы: существующие пользовательские изменения сохраняются. Финальный manifest исключает только себя для устранения циклического хеширования; точные exclusions и файлы записаны в артефакте. Reviewer обязан пересчитать manifest перед проверкой.

## Источники и authority

1. [Owner U01–U19/F01–F20 и OP-01…10](owner-requirements.ru.md): текущее намерение. ORIGINAL означает прямое текущее требование, не исходное ТЗ первого коммита. Полный первичный чат отсутствует; transcription не signed approval.
2. [Owner matrix](owner-requirements-matrix.md): OWN-001…026 / TECH-01…05, ориентиры E01…E11. Исходный draft сохранён.
3. [Assessment](brownfield-assessment.md) и [plan](brownfield-migration-plan.md), включая дополнения 2026-10-29/30: исторические REQ/NFR/SC и AR-001/002.
4. HEAD README / phase-3 / architecture: ранний research intent; WT sources показывают реализацию, не owner approval.
5. [Assessment APPROVE](governance-reviews/assessment-review.md) принимает документальную оценку; product gates и MGOV final review не пройдены.
6. [Collaboration policy](codex-collaboration.md) / Session C: ручные отдельные Codex-чаты, без дочерних агентов в этой сессии.

## Инвентарь до изменения

PROJECT_GOALS.md, requirements.md, specification.md, implementation-plan.md, PROJECT_STATE.md, CHANGELOG.md, docs/acceptance.md, docs/testing.md, scripts/ отсутствовали. Исходный AGENTS.md содержит только table sorting rules; сохраняется полностью с additive governance section. .codex/config.toml отсутствует. 8 skills и 11 roles установлены до миграции, byte-identical kit dry-run; повторный apply не нужен. `core.hooksPath` не задан; hooks не активируются.

## Ограничения / divergences / OPEN

- D01: owner U18 установил ceiling 200/min; старые 40/100 исторические. Доказательство effective shared limiter остаётся нужно.
- D02: first404/confirmed/restored политика F18 принята; текущие 3/24h не owner thresholds (OP-04).
- D03: MVP sale/daily/monthly Moldova apartments/houses U06; weekly/long-term/UNKNOWN implementation не расширяет MVP.
- D04: frozen active SALE и historicalReplayAvailable=false не доказывают historical/rental training/leakage safety (AR-002).
- D05: business Chişinău focus не сужает U06; commercial scope не принят.
- D06: WT OSM/map — foundation, не доказательство geo uplift.
- AR-001: default discovery retention 30 days скрывает API observations и удаляет их независимо от scraping.schedule.enabled; конфликт F13 не разрешён.
- OP-01…OP-10 перенесены без выбора чисел; формальный product milestone и его порядок OPEN.
- Smoke blocked до проверенной изоляции cleanup/disposable DB/fixture HTTP. Placeholder exit 2 не исполняет backend.
- Ignored XML/runtime остаются historical и непереносимыми; нет свежего Maven/UI/API evidence. Секреты, .env, DB dump, сырой HTML не копируются.

## Порядок и handoff

MGOV-0 snapshot → MGOV-1 goals → MGOV-2 requirements → MGOV-3 specification → MGOV-4 proposed milestones → MGOV-5 conservative acceptance → MGOV-6 validator/testing/blocked smoke → MGOV-7 state/changelog → MGOV-8 preserve installed skills/agents + AGENTS addendum → MGOV-9 writer checks/handoff.

Это подготовленные артефакты, не утверждение исполнения всех Exit Gates. Особенно MGOV-4 owner milestone decision, MGOV-6 executed isolated smoke и MGOV-9 независимые verdicts остаются blocking. Реальные команды и результаты: [writer-checks](evidence/migration-2026-10-30/writer-checks.json), [handoff](governance-reviews/migration-handoff.md).
