# P-01: availability и sale/rental transitions

Актуальный результат P-01: [availability/transitions + HTTP restoration independently verified](governance-reviews/p01-availability-result-review.md), [final run](evidence/smoke-20261030T164858Z-4e22b13b/result.json):15safety+2main/0failures/errors/skips. EV-001-P01-AV-01 CLOSED. GR-001 остаётся в следующем scheduler/queue пакете: explicit fixture requeue не доказывает автоматический повторный обход снятых. P-01 IN_PROGRESS, acceptance не повышена. Старые NOT RUN ниже — исторические.

Status: IN_PROGRESS, 2026-10-30. Decision: IN_SCOPE по [разрешению P-01](decisions/2026-10-30-p01-execution.md) и команде владельца перейти к следующему пункту. REQ-003/004/005/011, OWN-002/016, NFR-002/003; SC-002/008/009. Retain-all и version-history пакеты независимо подтверждены; их поведение сохраняется.

## Scope

- Проверить first404, слишком частые подтверждения, ровно24h/до24h, третье подтверждение не ранее48h, повторные/неупорядоченные вызовы и отсутствие ложных повторных DEACTIVATED событий.
- Успешное получение/валидация того же объекта восстанавливает доступность и сбрасывает серию404; HTTP200 без корректного объявления/сетевые ошибки не являются восстановлением. Спорная replacement-версия продолжает исключаться из аналогов/train до ручного решения независимо от успешного HTTP.
- Проверить sale→monthly→daily→sale, оба типа недвижимости, текущий subtype/price_basis/currency/date provenance и immutable history, разделение source-price/FX событий, обновления pending и неизменность frozen rows. Type-of-offer change само по себе не объявляется новым физическим объектом.
- Добавить substantive pure и bounded disposable integration assertions; исправить обнаруженные дефекты только в этих сценариях. Отдельные queue/checkpoint/UI/полные historical/rental-training gates не объявляются завершёнными.

## Verification and safety

Существующий pinned local fixture harness; без workingDB, live999, downloads/pulls, deployment. Автор готовит тесты/запускает безопасные pure tests, compile и offline preflight. Перед любым backend/DB run — fresh независимый safety review текущих файлов/contract, затем exact Coordinator grant. Старые grants не подходят изменённому contract. Если расширенный сценарий не укладывается в30s test budget, разделить assertions внутри допустимого bounded workflow и обосновать limits до safetyreview; не отключать timeout.

Freeze → fresh safety reviewer → disposable execution → fresh result/code reviewer. Exactcommands, versions, failedattempts, hash manifests и reports сохраняются. Полный P-01 ExitGate и47acceptance не закрываются этим пакетом.
