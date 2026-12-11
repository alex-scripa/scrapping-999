# P-01: история версий и переиспользование объявления

Текущий результат: [VERIFIED_VERSION_HISTORY_PACKAGE](governance-reviews/p01-version-history-result-review.md), [actual run](evidence/smoke-20261030T145357Z-5c9ffdb5/result.json), bounded package подтверждён независимо. P-01 остаётся IN_PROGRESS; рабочая БД/deployment не обновлялись. Исходный план и gate ниже сохраняются для traceability.

Status: IN_PROGRESS, 2026-10-30. Decision: IN_SCOPE. Owner scope: [P-01 execution](decisions/2026-10-30-p01-execution.md), [reuse decisions](decisions/2026-10-30-reused-listing-history.md), root instruction «переходи к следующему пункту». Baseline accepted; first retention package independently verified and preserved.

## Goal / traceability

Сохранить прежние данные при обновлении source ID/URL и предоставить проверяемый путь ручного разрешения подозрений на замену объекта. REQ-002/005/008/012, OWN-015/016/018/023; SC-002/003/008/009; NFR-002/003/004. Это следующий bounded package в P-01, не весь milestone.

## Scope / deliverables

- Сохранение прежних характеристик/цен/времён наблюдения и обновление текущих данных; отделение истории другого объекта после ручного решения, без потери старой истории.
- Выявление подозрения при содержательном изменении адреса, площади или типа недвижимости; изменение цены само по себе не означает замену. Нормализация/точные критерии — документируемые технические решения, а не утверждённые ML thresholds.
- Ручная проверка с исходами SAME / DIFFERENT / UNSURE. SAME продолжает историю, DIFFERENT отделяет новую с сохранением прежней, UNSURE сохраняет ожидание и ограничения. Решения не должны применяться к незаметно изменившейся версии.
- Спорная новая версия хранится в БД, но исключается из пользовательских аналогов и новых обучающих выборок. После SAME/DIFFERENT снимается ручная блокировка; остальные правила качества/доступности/возраста продолжают действовать.
- Минимальный защищённый административный путь просмотра прежних/новых данных и решения; без анонимной возможности менять решения. Публичная account/security architecture остаётся P-04/OP-10. Новые таблицы/списки сохраняют server sort allowlist/pagination/default/NULL-last и keyboard controls.
- Версионированная additive migration и совместимость существующих API/архивных datasets. Не переинтерпретировать неизвестную старую историю как доказанно один объект.

Out: model training/promotion, численное age window OP-03, live scraping/public rollout, применение миграции к рабочей БД, полный admin account provider, unrelated refactors и весь остальной carried regression.

## Verification / exit

Meaningful pure tests, backend compilation и frontend check/build; затем disposable integration fixtures по полному циклу initial→обычное редактирование→подозрение→SAME/DIFFERENT/UNSURE. Проверить сохранность значений и временной принадлежности цен, stale/concurrent review refusal, отсутствие спорной версии в новых datasets/аналогах и отсутствие anonymous review writes. Существующий ingestion/retain-all smoke не должен регрессировать.

Backend/DB smoke только после fresh independent isolation/safety review актуальных source/contract и exact Coordinator grant; только локальные pinned cache/images, без network download/working DB. Старые grants не подходят изменённому contract. Fixtures/tests с runtime не запускаются автором до этого gate.

Writer freeze → fresh independent safety review → bounded disposable execution → fresh independent result/code review. Evidence хранится в docs/evidence/, reports дословно в docs/governance-reviews/. Acceptance статусы самостоятельно не повышаются; P-01 остаётся IN_PROGRESS до полного milestone gate. Если существенно новые продуктовые решения действительно блокируют корректное выполнение, Coordinator выносит только их владельцу.
