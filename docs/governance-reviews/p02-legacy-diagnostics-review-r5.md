**VERDICT: APPROVE.** Разрешена одна ограниченная попытка P-02 legacy restore и aggregate profile по указанному снимку после выдачи нового одноразового Coordinator grant. Grant должен зафиксировать этот review, точные хеши runner, SQL, контракта и входного архива, образ и ресурсные лимиты. Grant R4 использован.

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Рабочее дерево dirty, проверенный пакет untracked.

| Артефакт | Проверенный SHA-256 |
|---|---|
| Frozen checkpoint | `9faaed820a97976c4ef6210229de4b77ff30c0f758dbd9ea2e00def653a0408e` |
| Archive-r4 manifest | `17af18b82bed17ef4a3a0f2ae060704c3ad8b25cdbe75f07ebf77a314846ec79` |
| Runner | `6528ec8dfb51ffb2c9b08a45dc0872b38bfcaf3bb0fb4601741852029164dda8` |
| Contract | `7f5c943ed51d939d81570a679ddd8404fc075149691033226bb6f157217a6085` |
| SQL | `27e81308b3c8f8a2e748e5aa87a94bab67b23a49707cbf84133a2971e348a402` |

| Проверка | Exit | Наблюдение |
|---|---:|---|
| `git rev-parse HEAD` и `git status --short` | 0 | Ревизия и состояние указаны выше |
| `Get-FileHash` по снимку и манифесту архива | 0 | Совпали 13 файлов пакета, 33 исходных и governance-файла, 12 файлов архива |
| `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_legacy_audit -v` | 0 | 25 тестов, `OK` |
| `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` | 0 | `READY_FOR_ISOLATION_REVIEW_ONLY`, `runtime_started=false`, `container_created=false` |

Сравнение с одобренным R4 подтвердило, что контракт меняет только хеш runner. SQL, аргументы создания, лимиты и процедура cleanup/recovery сохранены. Все прежние условия допуска к запуску сохранены, а проверка `ReadonlyRootfs` требует буквального `true`. Отчёт сохраняет только проваленные проверки с фиксированными именами и нормализованными значениями. Сырые команды, переменные окружения, пути монтирования, вывод Docker и строки БД в диагностику не попадают. Нераспознанный размер tmpfs отображается как `null` и блокирует старт. При несовпадении cleanup проверяет полный ID контейнера, образ и метки владения. ID исходного контейнера исключён. [Runner](../../scripts/p02_legacy_audit.py#L411)

Исторический R4 завершился `FAILED_RUN_CLEANED` с `phases=[]`. Точное поле несовпадения и достаточность ресурсных лимитов остаются **UNVERIFIED**. Docker, restore, profile и фактический cleanup в этом review — **NOT RUN**. Acceptance P-02 остаётся неподтверждённым.
