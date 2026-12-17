# P-01: historical/rental datasets и воспроизводимость

Актуальный P-01 результат: [VERIFIED_DATASETS_REPRODUCIBILITY_PACKAGE](governance-reviews/p01-datasets-result-review.md) по [изолированному run](evidence/smoke-20261030T182355Z-58f9c873/result.json):15safety+2main/0failures/errors/skips, V21 onlydisposable. Подтверждён experimental historical/rental selection/replay, не final train admission/MLquality/OP-03. Старые NOT RUN/UNVERIFIED ниже описывают подготовку до исполнения; workingDB/deployment/training не обновлялись. P-01 IN_PROGRESS.

Status: IN_PROGRESS, 2026-10-30. Decision: IN_SCOPE. Основание: утверждённый P-01/execution, [экспериментальный выбор окна](decisions/2026-10-30-training-window-evaluation.md), [история/ручные решения](decisions/2026-10-30-reused-listing-history.md) и команда владельца начать следующий пункт. REQ-004/005/008/012, OWN-002/015/018/023; NFR-002/003; SC-002/003/009. Предыдущие verified пакеты сохраняются.

## Goal и deliverables

- Frozen version-based experimental datasets для APARTMENT/HOUSE × SALE/RENT_MONTHLY/RENT_DAILY, включая корректные наблюдения объектов, впоследствии снятых с публикации. Цель — проверенная база экспериментов, не обучение/продвижение модели и не объявление dataset автоматически пригодным для production train.
- Явные temporal bounds и as-of selection на неизменяемых версиях; не выбирать90days/3months/default training age. Технический отбор по observed_at не является утверждением окончательного OP-03 origin/retention policy. Параметры, режим и ограничения сохраняются в metadata.
- Цена/валюта/basis/точные source/EUR rates/dates и признаки берутся из одной сохранённой observation, а не из обновившегося current listing или future enrichment. Pending/UNSURE/superseded unresolved и неизвестная legacy identity/provenance не получают молчаливый допуск; ручное решение после as-of не должно открывать данные задним числом.
- Стабильные example/version/group identifiers с честной границей группировки: подтверждённая lineage source-observations не доказывает отсутствие дублей разных source IDs. Physical duplicate split/calibration/ML quality gates остаются P-02/OPEN.
- Freeze включает критерии/версии кода/схемы/правил и содержание rows; повторный экспорт одного frozen dataset идентичен после последующих обновлений/снятия/ручного решения. Детерминированный content hash/rowcount и экспорт/пагинация/allowlist/default/NULL-last; не менять старые frozen profiles/exports.
- Административный генератор/просмотр/export используют существующий fail-closed internal capability при добавлении новых endpoints. Публичная account architecture и новый public UX не входят.

## Verification / safety

Meaningful pure tests и offline compile; bounded disposable fixtures:6segments, снятый объект included in historical while excluded public analogues, temporal boundaries/future observation & future decision rejection, pending/legacy rejection, SAME/DIFFERENT grouping, currency/basis association, repeat export/hash equality after source/review mutation и неизменность старых frozen rows. Значения fixture windows — тестовые параметры, не owner thresholds. Проверить request validation и authorization для новых endpoints.

Source freeze → fresh independent safety review exact contract → Coordinator exact grant → bounded local disposable run/owned teardown → fresh independent result/code review. WorkingDB/deployment, live sources, downloads и training не входят. Если192+ fixture body не укладывается в30s, организовать отдельный bounded case с reviewed lifecycle/guard и явным budget, не ослаблять таймауты молча.

AR-002/OWN-002/015/018 не закрываются автором: reviewer указывает, что именно доказано и какие admission/quality/OP-03 gates остаются. Полный P-01 ExitGate и47acceptance остаются отдельными gates.
