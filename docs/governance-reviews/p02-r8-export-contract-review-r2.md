**APPROVE — исправленный офлайн-пакет; EV-001…EV-005 CLOSED в проверенном scope.**

HEAD `623f3d494d864e529a3f032c93646ecfe3ef37e5`, рабочее дерево dirty, пакет untracked. Точный SHA-256 `snapshot-sha256.txt`: `978b80f4daf481a6234fce4727925ac595e520a652e214b31b751d7465b0be29`. Все **7/7** файлов соответствуют манифесту. Изменений не вносил.

Фактически выполнены:

- `D:/Miniconda3/python.exe -B scripts/p02_r8_research_export.py --self-check` — **exit 0**, `PASS_SYNTHETIC_OFFLINE_ONLY`; SHA результата `51e7a00206ba8f5787f0288b09ad175fe1a02dad54b3a96f094d596113b5df06`.
- `D:/Miniconda3/python.exe -B -m unittest scripts.tests.test_p02_r8_research_export` — **exit 0**, **23 tests, OK**, 0.047s.
- Независимые синтетические пробы через `D:/Miniconda3/python.exe -B -` — **exit 0**, все assertions прошли.
- `D:/Miniconda3/python.exe -B scripts/update_progress_artifacts.py --check` — **exit 0**, `Governance consistency PASS: 47 requirements`.

Закрытие findings:

- **EV-001:** активные hashes совпали. Архив R1 сохраняет исходное соответствие 6/7 и прежний handoff mismatch; архивный reviewer report побайтово совпадает с исходным. Hash профиля R8 подтверждён.
- **EV-002:** восемь вариантов отсутствующей, неположительной, неконечной или некорректной площади исключены и учтены через `MISSING_OR_NONPOSITIVE_AREA`. Допустимая площадь экспортируется.
- **EV-003:** девять eligible development groups подавляют токен; десять раскрывают. Девять eligible плюс одна USD-only группа оставляют токен подавленным. Пустые по допустимым строкам группы больше не увеличивают K.
- **EV-004:** закрыты поля агрегатов, reason enums и optional-feature counters; проверяются типы и диапазоны. Шесть независимых мутаций, включая raw address, bool/negative count, посторонний nested key и NaN share, отвергнуты.
- **EV-005:** `land_area_m2=20.25` сохраняется. Отсутствующие rooms и некорректные floor/floors_total превращаются в null с соответствующими счётчиками.

Это обычные исправления утверждённого дизайна; дополнительных owner decisions для их закрытия не требуется. K=10, параметры candidate matching, раскрытие географии, использование legacy-строк и custody/retention ключа остаются политиками для отдельного решения перед реальным экспортом.

Реальная схема, полнота поиска R8 и достаточность privacy policy — **UNVERIFIED**. Docker, DB/SQL, реальные строки/экспорт, обучение и открытие holdout — **NOT RUN**. Следующий gate — отдельный точный runtime/isolation contract и предусмотренный независимый review/grant. Продуктовый acceptance этим заключением не принимается.
