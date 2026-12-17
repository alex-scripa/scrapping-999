import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT=Path(__file__).resolve().parents[1]/'scripts'/'update_progress_artifacts.py'
spec=importlib.util.spec_from_file_location('progress',SCRIPT)
progress=importlib.util.module_from_spec(spec)
spec.loader.exec_module(progress)

REQUIREMENTS='''# Requirements\n\n### REQ-001 — Core A\n\n### NFR-002 — Quality\n'''
ACCEPT='''# Acceptance Matrix

## Сводная таблица
| ID | Требование/факт | Статус | Комментарий | Доказательство |
|---|---|---|---|---|
| REQ-001 | Core A | Выполнено | Verified | `tests/test_a.py` and observed check |
| NFR-002 | Quality | Неподтверждено | Unknown | — |

## Полный список требований

### REQ-001 — Core A
**Статус:** Выполнено
**Доказательство:**
- `tests/test_a.py`, local test result PASS at SHA 123abc

### NFR-002 — Quality
**Статус:** Неподтверждено
**Доказательство:**
- Отсутствует

## Сводка статуса

- stale

## Риски / блокеры
TBD
'''

class ProgressTests(unittest.TestCase):
    def prepare(self):
        temp=tempfile.TemporaryDirectory()
        root=Path(temp.name)
        (root/'docs').mkdir()
        (root/'requirements.md').write_text(REQUIREMENTS,encoding='utf-8')
        (root/'docs'/'acceptance.md').write_text(ACCEPT,encoding='utf-8')
        (root/'CHANGELOG.md').write_text('# Changelog\n\n## Unreleased\n',encoding='utf-8')
        self.addCleanup(temp.cleanup)
        return root

    def test_roundtrip(self):
        root=self.prepare()
        errors,_=progress.check(root, False)
        self.assertTrue(any('stale' in x for x in errors))
        errors,_=progress.check(root, True)
        self.assertEqual(errors,[])
        errors,_=progress.check(root, False)
        self.assertEqual(errors,[])
        summary=(root/'docs'/'acceptance.md').read_text()
        self.assertIn('Всего: 2',summary)
        self.assertIn('50.0%',summary)
        self.assertIn('## Риски / блокеры',summary)

    def test_missing_id(self):
        root=self.prepare()
        (root/'requirements.md').write_text(REQUIREMENTS+'\n### REQ-003 — Missing\n')
        errors,_=progress.check(root, True)
        self.assertTrue(any('REQ-003' in e for e in errors))

    def test_stale_table(self):
        root=self.prepare()
        a=root/'docs'/'acceptance.md'
        a.write_text(a.read_text().replace('| REQ-001 | Core A | Выполнено |','| REQ-001 | Core A | Частично |'))
        errors,_=progress.check(root, True)
        self.assertTrue(any('disagrees' in e for e in errors))

    def test_duplicate_requirement(self):
        root=self.prepare()
        (root/'requirements.md').write_text(REQUIREMENTS+'\n### REQ-001 — Duplicate\n')
        errors,_=progress.check(root, True)
        self.assertTrue(any('duplicate requirement' in e for e in errors))

    def test_missing_evidence(self):
        root=self.prepare()
        a=root/'docs'/'acceptance.md'
        a.write_text(a.read_text().replace('- `tests/test_a.py`, local test result PASS at SHA 123abc','- Отсутствует'))
        errors,_=progress.check(root, True)
        self.assertTrue(any('without concrete evidence' in e for e in errors))

    def test_legacy_acceptance(self):
        root=self.prepare()
        (root/'docs'/'acceptance.md').rename(root/'acceptance.md')
        errors,_=progress.check(root, True)
        self.assertEqual(errors,[])

if __name__=='__main__': unittest.main()
