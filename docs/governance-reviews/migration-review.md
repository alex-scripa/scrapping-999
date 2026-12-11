**Независимый FINAL BROWNFIELD MIGRATION review — 2026-10-30, 10:32 UTC**

**VERDICT: FAIL. Governance baseline остаётся BLOCKED.**

Разрешённый ограниченный harness выполнен и независимо подтверждён. Причина отказа — оставшиеся обязательные условия утверждённого migration plan. Работающая ML-модель и полная реализация будущего продукта для принятия governance здесь не требуются.

**Проверенный snapshot**

Workspace `D:/project/scrapping-999`, branch `master`, HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`; один доступный commit, 51 modified tracked / 343 untracked files, index пуст.

Независимый manifest: **529 файлов**, SHA-256:

```text
5330b288cf13e1b9e37c5a894ae5d7aaab7bb513b4981d1057e6cb2994b72cb5
```

Алгоритм: существующие уникальные пути `git ls-files --cached --others --exclude-standard -z`, Python sorting, SHA-256 последовательности UTF-8 `path + NUL + lowercase file SHA256 + LF`. Повторный замер совпал.

Подтверждены:

- assessment review **APPROVE** и воспроизводимый bridge: 332 файла / `8089c1aedc456066a83680c9542e3c1a01d52f5f385334b5fba77e26c7c3bae0`;
- неизменность owner source/matrix, assessment и approved migration plan;
- неизменность всех **204 существовавших backend/frontend/ml файлов**, POM и обоих Compose относительно входной baseline;
- новые backend paths ограничены разрешёнными test sources/resources.

Относительно smoke input изменены только административные записи `PROJECT_STATE.md`, `docs/testing.md`; добавлены 15 run artifacts и сохранённый runtime evidence review. Source snapshot smoke сохранён.

**Подтверждённые результаты**

Самостоятельно изучены исходные `HEAD:README.md`, architecture/history/tree/diff, текущие source/test paths, затем canonical governance, owner sources, assessment approval и цепочка независимых reviews.

Traceability сохранена: **47 уникальных ID**, без потерь/дубликатов; 10 SC имеют связи; каждый requirement имеет primary proposed milestone. Распределение: P-01 — 22, P-02 — 7, P-03 — 12, P-04 — 6. Критерии всех 47 acceptance entries совпадают с requirements. Все статусы — **«Неподтверждено»**; 47 не представлены знаменателем готовности продукта. Historical research intent отделён от текущего owner MVP; TECH остаются DERIVED, OP — OPEN.

Все 8 skills и 11 `.codex/agents/*.toml` совпадают с kit; TOML разбираются. AGENTS сохраняет sorting rules и разделение ролей, policy byte-identical kit, `core.hooksPath` отсутствует, `.codex/config.toml` отсутствует.

Для `smoke-20261030T102452Z-49e20c3e` независимо пересчитаны:

- contract SHA-256 `016429210d6a359c62c26c2bb1e8188eb383422c901ccdbcb768bcdcbcadec10`: все **177 pins** совпали;
- exact grant SHA-256 `e851958c75d10f3276ffc7431ffa278ce2206c98984c2d5e54008451b548a96a`;
- input manifest: 513 файлов / `da77456bacbcc06353f5f8ad0a55b254eea68dd665a43a2d31361584700cc159`;
- output manifest SHA-256 `27d1d848681695bab4cb046c3813ba5887f40d5db849acf3599435d7581efe11`: все 14 entries совпали, лишних файлов нет.

JUnit XML и Maven events согласованы: **15 safety + 2 main tests**, failures/errors/skipped **0**, exit **0**. Tests действительно проходят upsert→HTTPS detail/BNM→parser/normalization/persistence→PostgreSQL→GET API; отдельный cleanup проверяет API cutoff до DELETE и физические observations **2→1**. Проверены test-only guards, scheduling suppression и transport allowlist/redirect rejection.

Сохранённые inspect/events подтверждают runner `network=none`, PostgreSQL в его namespace, tmpfs, отсутствие host binds/published ports; два owned container removal завершились exit 0, `teardown_errors=[]`. Четыре предыдущих неуспешных запуска сохранены с исходными результатами.

С выводом `VERIFIED_NARROW_SMOKE` независимого evidence_verifier согласен. EV-005/EV-C001 документально закрыты; safety findings SH-001/SH-002 имеют отдельные corrections/reviews.

**MR-001 — HIGH: обязательный MGOV-6 выполнен частично**

**Источник:** `docs/brownfield-migration-plan.md:104,120`; `implementation-plan.md:25`; текущий exact contract и XML указанного run.

**Ожидалось:** выполнить обязательные проверки либо получить явно принятое изменение gate/N/A.

**Фактически:** доказаны узкая ingestion/API вертикаль и cleanup isolation. Нет свежего executed evidence обязательного набора sale/rental transitions, spaced 404/restoration, source-vs-FX events, frozen dataset, recovery ownership, checkpoints, server sorting/pagination/NULL и keyboard controls. Одноэлементный GET listings не проверяет этот sorting contract. План прямо оставляет неисполненные обязательные проверки blocking/OPEN. Narrow execution grant gate не изменяет.

**Безопасное воспроизведение:** сопоставить перечень строки 104 с двумя выбранными classes в `scripts/smoke/fixture-contract.json` и testcase names сохранённых XML; повторный runtime не нужен.

**Минимальная коррекция:** сохранить BLOCKED и получить owner decision: либо явно изменить migration gate, перенеся перечисленные product regression обязательства в отдельно разрешённый будущий milestone, либо разрешить конкретный ограниченный scope для недостающего evidence. Не запускать широкие suites автоматически и не создавать произвольные зеркальные тесты.

**MR-002 — HIGH: условие MGOV-4 о подтверждении milestone boundary не закрыто**

**Источник:** `docs/brownfield-migration-plan.md:75,80,180`; `implementation-plan.md:3`; `PROJECT_STATE.md:16,36`.

**Ожидалось:** owner подтвердил границу текущего milestone.

**Фактически:** formal product milestone остаётся OP-10 OPEN; P-01…04 — неподтверждённые предложения. Документы честно сохраняют MGOV-4 открытым. Разрешение bounded harness не подтверждает product milestone и не отменяет этот exit condition.

**Безопасное воспроизведение:** сопоставить буквальный Exit Gate MGOV-4 с указанными current-state statements и grant; подтверждающего решения нет.

**Минимальная коррекция:** owner явно фиксирует, что для migration acceptance текущая граница — только MGOV, а выбор product milestone отложен, с соответствующим уточнением gate; либо отдельно подтверждает конкретную milestone boundary. Решать все OP-10 infrastructure/security вопросы или начинать продуктовую разработку для этого не требуется.

**Ограничения и следующее действие**

Свежие собственные команды `update_progress_artifacts.py --check` и offline preflight завершились exit 0. Выполнены независимые Python hash/XML/crosswalk/event checks. Unit suites и runtime повторно не запускались; backend/БД/Docker/network, записи файлов, commit/push отсутствовали. Полный первоначальный owner chat недоступен; использована явно обозначенная transcription authority.

Retention/F13, historical/rental training, OSM coverage и будущие ML/admin/i18n/comparables gaps остаются открытыми product dependencies. Они не требуют реализовать весь MVP перед governance acceptance.

Следующее разрешённое действие — сохранить этот отчёт дословно и получить узкое owner decision по MR-001/MR-002. После разрешённых корректировок необходим fresh independent review. **Migration PASS и product COMPLETE не объявляются.**
