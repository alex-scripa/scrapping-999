**APPROVE WITH FINDING для офлайн-протокола P-02.** EV-001…EV-005 из R1 закрыты в пределах синтетической проверки.

- HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, рабочее дерево dirty, пакет untracked. SHA-256 манифеста R2 `7ee8b59b3d4a83fac940c0ec28779168ed5e1594944280f3f87a30d9e5a4dad0`. Проверка через `python.exe -B -` завершилась с exit 0. Совпали 7/7 хешей R2, 9/9 файлов архива R1 и 6/6 хешей исходного манифеста R1. Отчёт BLOCK и профиль R8 побайтно совпали с архивом.
- `D:/Miniconda3/python.exe -B scripts/p02_experiment_protocol.py --self-check` — exit 0, `PASS_SYNTHETIC_OFFLINE_ONLY`. 60 строк, шесть сегментов, 60 групп. Обычное разбиение 32/18/10, пространственное 41/9, все 10 sealed групп исключены.
- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_experiment_protocol` — exit 0, 22 теста, `OK`. Проверены схема, типы и даты, заявленный интервал FX, изоляция пространственного разбиения, фильтры review/duplicate, train-only baseline и allowlist признаков.

**R2 EV-001, неблокирующее замечание.** Self-check выставляет `legacy_review_policy_checked: true` константой. Независимый вызов через `python.exe -B -` завершился с exit 0 и показал, что self-check передаёт только `SAME_OBJECT`. Правило исключения подтверждено отдельно unit-тестами и прямой синтетической проверкой, где 60 строк `UNKNOWN_LEGACY` дали 0 допустимых групп.

R8 содержит 74 698 строк. Отсутствие review schema и immutable lineage исключает их все по текущей политике. Подлинность курса BNM, происхождение допустимых данных и фактическая поддержка сегментов остаются **UNVERIFIED**. Реальный экспорт, DB, обучение и final holdout — **NOT RUN**. Acceptance P-02 остаётся неподтверждённым.
