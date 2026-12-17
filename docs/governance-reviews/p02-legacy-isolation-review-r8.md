**APPROVE** для одной разрешённой владельцем ограниченной попытки восстановления и агрегированного профилирования P-02 после выдачи нового точного одноразового Coordinator grant. Grant R7 использован.

Проверен снимок `8c61bb709c29daa4c7d924a8c5d69b2db4050d4d5feabed6f3ab925ace9adc3e` при HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`. Рабочее дерево dirty. Совпали 70/70 хешей снимка, 22/22 файла и 47/47 ссылок архива R7. Историческая попытка R7 завершилась `FAILED_RUN_CLEANED` после несовпадения числа socket mounts. Restore/profile в ней отсутствуют.

Исправление запускает `readlink` по точному проверенному ID контейнера с лимитом 5 секунд в пределах общего дедлайна и 4 КиБ stdout. Runner принимает только два разрешённых пути и требует ровно одну запись mountinfo по разрешившемуся пути с прежними проверками `tmpfs`, `rw`, `noexec`, `nosuid` и точного размера. Проверки `HostConfig`, SQL, лимиты и удаление по проверенному ID совпадают с R7. В контракте изменился только SHA runner.

- `D:/Miniconda3/python.exe -B -m unittest discover -s scripts/tests -p test_p02_legacy_audit.py` — exit 0, 39 тестов, `OK`. Сквозной тест использует фактический контракт и входной архив с подменой Docker и проверки grant.
- `D:/Miniconda3/python.exe -B scripts/p02_legacy_audit.py --preflight-only` — exit 0, `READY_FOR_ISOLATION_REVIEW_ONLY`.

Docker, PostgreSQL, фактические restore/profile и очистка в этом review — **NOT RUN**. Acceptance P-02 остаётся неподтверждённым.
