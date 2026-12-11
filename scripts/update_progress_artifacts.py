#!/usr/bin/env python3
"""Deterministic requirements/acceptance consistency checker and summary updater.

Never infers semantic requirement completion from code. Project adaptation: preserves OWN/TECH IDs and does not calculate product readiness.
Supports either
`docs/acceptance.md` or legacy root `acceptance.md`; prefers docs path.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import re
import sys

STATUSES = ('Выполнено', 'Частично', 'Не выполнено', 'Неприменимо', 'Неподтверждено')
RID = r'(?:(?:REQ|NFR|OWN)-\d{3,}|TECH-\d{2,})'
REQ_HEADING = re.compile(rf'^###\s+({RID})\b', re.M)
DETAIL_HEADING = re.compile(rf'^###\s+({RID})\b[^\n]*$', re.M)
STATUS_LINE = re.compile(r'^\*\*Статус:\*\*\s*([^\n]+)$', re.M)
SUMMARY_START = '## Сводка статуса'


def ids_from(text: str) -> list[str]:
    return REQ_HEADING.findall(text)


def detailed_entries(text: str):
    start_marker = '## Полный список требований'
    if start_marker not in text:
        return {}, ['acceptance missing "## Полный список требований"']
    detail = text.split(start_marker, 1)[1]
    detail = re.split(r'^##\s+', detail, maxsplit=1, flags=re.M)[0]
    headers = list(DETAIL_HEADING.finditer(detail))
    result, errors = {}, []
    for i, match in enumerate(headers):
        ident = match.group(1)
        block = detail[match.end():headers[i+1].start() if i+1 < len(headers) else len(detail)]
        if ident in result:
            errors.append('duplicate acceptance detail ID: '+ident)
            continue
        statuses = STATUS_LINE.findall(block)
        if len(statuses) != 1:
            errors.append(f'{ident}: expected exactly one **Статус:** line, found {len(statuses)}')
            continue
        status = statuses[0].strip()
        if status not in STATUSES:
            errors.append(f'{ident}: unknown status: {status!r}')
            continue
        if status == 'Выполнено':
            match_evidence = re.search(r'^\*\*Доказательство:\*\*\s*$', block, flags=re.M)
            if not match_evidence:
                errors.append(f'{ident}: completed without **Доказательство:** section')
            else:
                evidence = re.split(r'^\*\*[^\n]+\*\*|^###\s+', block[match_evidence.end():], maxsplit=1, flags=re.M)[0]
                meaningful = [x.strip().lstrip('-* ').strip() for x in evidence.splitlines() if x.strip()]
                blanks = {'—', '-', 'нет', 'отсутствует', 'none', 'todo', 'not run', 'not verified', 'tbd'}
                if not meaningful or all(x.casefold() in blanks or x.upper().startswith('TODO') for x in meaningful):
                    errors.append(f'{ident}: completed without concrete evidence')
        result[ident] = status
    if not headers:
        errors.append('acceptance has no detailed requirement entries')
    return result, errors


def parse_table(text: str):
    marker = '## Сводная таблица'
    if marker not in text:
        return {}, ['acceptance missing "## Сводная таблица"']
    region = text.split(marker, 1)[1]
    region = re.split(r'^##\s+', region, maxsplit=1, flags=re.M)[0]
    out, errors = {}, []
    for ln in region.splitlines():
        if not ln.startswith('|'):
            continue
        cells = [c.strip() for c in ln.strip().strip('|').split('|')]
        if len(cells) < 5 or not re.fullmatch(RID, cells[0]):
            continue
        if cells[0] in out:
            errors.append('duplicate acceptance table ID: '+cells[0])
            continue
        if cells[2] not in STATUSES:
            errors.append(f'{cells[0]}: invalid summary table status: {cells[2]!r}')
        out[cells[0]] = cells[2]
    return out, errors


def make_summary(statuses: list[str]) -> str:
    counts = Counter(statuses)
    total = len(statuses)
    rows = [SUMMARY_START, '', f'- Всего: {total}']
    rows.extend(f'- {s}: {counts[s]}' for s in STATUSES)
    rows.append('- Процент готовности продукта: не вычисляется (inventory содержит legacy candidates и TECH proposals)')
    return '\n'.join(rows)


def update_summary(text: str, summary: str) -> str:
    pat = re.compile(r'^## Сводка статуса\s*\n.*?(?=^##\s+|\Z)', re.S | re.M)
    if pat.search(text):
        return pat.sub(lambda _: summary+'\n\n', text, count=1).rstrip()+'\n'
    return text.rstrip()+'\n\n'+summary+'\n'


def check(root: Path, write: bool) -> tuple[list[str],str]:
    errors=[]
    requirements=root/'requirements.md'
    acceptance=(root/'docs'/'acceptance.md') if (root/'docs'/'acceptance.md').exists() else (root/'acceptance.md')
    changelog=root/'CHANGELOG.md'
    if not requirements.is_file():
        errors.append('requirements.md missing')
    if not acceptance.is_file():
        errors.append('acceptance.md missing')
    if not changelog.is_file():
        errors.append('CHANGELOG.md missing')
    if errors: return errors, ''
    req_ids=ids_from(requirements.read_text(encoding='utf-8'))
    for rid, cnt in Counter(req_ids).items():
        if cnt!=1: errors.append(f'duplicate requirement ID {rid}: {cnt} instances')
    if not req_ids: errors.append('requirements.md has no valid REQ/NFR/OWN/TECH headings')
    original=acceptance.read_text(encoding='utf-8')
    details,detail_errors=detailed_entries(original)
    table,table_errors=parse_table(original)
    errors+=detail_errors+table_errors
    missing=set(req_ids)-set(details)
    extra=set(details)-set(req_ids)
    if missing: errors.append('missing acceptance detail entries: '+', '.join(sorted(missing)))
    if extra: errors.append('acceptance entries without requirements: '+', '.join(sorted(extra)))
    table_missing=set(req_ids)-set(table)
    table_extra=set(table)-set(req_ids)
    if table_missing: errors.append('missing acceptance summary table IDs: '+', '.join(sorted(table_missing)))
    if table_extra: errors.append('unknown acceptance summary table IDs: '+', '.join(sorted(table_extra)))
    for rid, stat in details.items():
        if rid in table and table[rid]!=stat:
            errors.append(f'{rid}: detail status {stat!r} disagrees with summary table {table[rid]!r}')
    cl=changelog.read_text(encoding='utf-8')
    if not re.search(r'^## Unreleased\s*$',cl,re.M): errors.append('CHANGELOG.md missing ## Unreleased')
    # Stop if structural errors. Do not fix a damaged or inconsistent acceptance file.
    if errors: return errors,''
    revised=update_summary(original,make_summary(list(details.values())))
    if write:
        if revised!=original:
            acceptance.write_text(revised, encoding='utf-8')
        return [],f'Summary synced: {acceptance.relative_to(root)} ({len(details)} requirements)'
    if revised!=original:
        return ['acceptance summary is stale; run --write-summary'],''
    return [],f'Governance consistency PASS: {len(details)} requirements'


def main()->int:
    p=argparse.ArgumentParser()
    p.add_argument('--check',action='store_true', help='read-only consistency check (default)')
    p.add_argument('--write-summary',action='store_true', help='update numeric summary only')
    p.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    args=p.parse_args()
    if args.check and args.write_summary:
        p.error('choose --check or --write-summary')
    root=args.root.resolve()
    errors,message=check(root,args.write_summary)
    if errors:
        for error in errors: print('ERROR:',error,file=sys.stderr)
        return 1
    print(message)
    return 0

if __name__=='__main__':
    raise SystemExit(main())
