"""Build a local pair-review page and measure two separate grouping rules."""
import argparse
from collections import Counter, defaultdict
import itertools
import json
from pathlib import Path
import re

from p02_group_audit import archive_graph, components, distance, edges, summarize
from p02_improvement_data import read_csv, write_json
from p02_lightweight_experiment import BACKUP_SHA, digest, table_rows
from p02_review_pilot_cards import copy_json
import hashlib


ROOT = Path('runtime/exports')
AUDIT_SHA = '9690e994f16c5ecc1a472cac70f6567c63c891eecf0126a0e7b930831b2d12d6'


def listing_key(listing_id):
    return hashlib.sha256(('p02-development:' + listing_id).encode()).hexdigest()


def card_details(restore, backup, wanted):
    fields = ('id', 'source_listing_id', 'city', 'locality', 'street', 'street_number', 'latitude', 'longitude',
              'location_precision', 'total_area_m2', 'rooms', 'floor', 'floors_total', 'condition_normalized',
              'source_price_amount', 'source_currency', 'first_seen_at')
    cards, ids = {}, {}
    for row in table_rows(restore, backup, 'property_listing', fields):
        key = listing_key(row['id'])
        if key not in wanted:
            continue
        ids[row['id']] = key
        source = row.pop('source_listing_id')
        row.pop('id')
        cards[key] = {**row, 'url': f'https://999.md/ru/{source}' if re.fullmatch(r'[0-9]+', source or '') else None,
                      'history': []}
    if cards.keys() != wanted:
        raise ValueError('Archive does not cover all review cards')
    fields = ('listing_id', 'captured_at', 'source_price_amount', 'source_currency', 'is_active', 'typed_features', 'raw_location')
    for row in table_rows(restore, backup, 'property_listing_snapshot', fields):
        key = ids.get(row['listing_id'])
        if key is None:
            continue
        features, location = copy_json(row.pop('typed_features')), copy_json(row.pop('raw_location'))
        row.pop('listing_id')
        row.update({k: features.get(k) for k in ('total_area_m2', 'rooms', 'floor')})
        row.update({k: location.get(k) for k in ('street', 'latitude', 'longitude')})
        row['street_number'] = location.get('streetNumber') or location.get('street_number')
        cards[key]['history'].append(row)
    for card in cards.values():
        card['history_count'] = len(card['history'])
        card['history'] = sorted(card['history'], key=lambda row: row['captured_at'], reverse=True)[:8]
    return cards


def check_rules(restore, backup, pairs):
    rows = list(archive_graph(restore, backup))
    dev = {r['row_key']: r['group'] for r in read_csv(ROOT / 'p02-improvement-20261117/development-enriched.csv')}
    indices = [i for i, row in enumerate(rows) if row['key'] in dev]
    by_key = {row['key']: i for i, row in enumerate(rows)}
    by_address = defaultdict(set)
    for row in rows:
        if row['address']:
            by_address[row['address']].add(row['point'])
    stable = {key for key, points in by_address.items()
              if all(distance(a, b) <= 150 for a, b in itertools.combinations(points, 2))}
    geographic_keys = [row['address'] if row['address'] in stable else None for row in rows]
    legacy = components(rows, edges)
    identity = components(rows, lambda row: ())
    # Use a separate split guard to keep both legacy object links and compact addresses together.
    split_guard = components(rows, lambda row: [('building', row['address'])] if row['address'] in stable else ())
    target = [i for i in indices if dev[rows[i]['key']] == '1055']
    if len(indices) != 8038 or len(target) != 2200:
        raise ValueError('Unexpected archive coverage')
    compatible_split = Counter()
    for row in read_csv(ROOT / 'p02-improvement-20261117/duplicate-manual-queue.csv'):
        a, b = (by_key[row[k]] for k in ('left_row_key', 'right_row_key'))
        if row['category'] == 'compatible_unit_features' and split_guard[a] != split_guard[b]:
            compatible_split['all'] += 1
            if legacy[a] == legacy[b]:
                compatible_split['previously_together'] += 1
    summaries = {}
    for name, assigned in [('legacy', legacy), ('legacy_object_only', identity), ('object_and_compact_address', split_guard)]:
        summaries[name] = {'all_development': summarize(assigned, indices), 'group_1055': summarize(assigned, target)}
    for pair in pairs:
        a, b = (by_key[key] for key in pair['keys'])
        left, right = geographic_keys[a], geographic_keys[b]
        pair['archive_signals'] = {'legacy_link': identity[a] == identity[b],
                                   'compact_address': left is not None and left == right,
                                   'candidate_split_together': split_guard[a] == split_guard[b]}
    return {'coverage': len(indices), 'compact_address_keys': len(stable), 'address_keys': len(by_address),
            'groups': summaries, 'compatible_pairs_crossing_candidate_groups': dict(compatible_split),
            'human_labels': 0, 'threshold_m': 150,
            'interpretation': 'Diagnostic only. Legacy object links are provisional. Compact-address grouping does not prove a common building or apartment.'}


def main(restore, backup, html, evaluation):
    audit = ROOT / 'p02-group-audit-20261118.json'
    if digest(audit) != AUDIT_SHA or digest(backup) != BACKUP_SHA:
        raise ValueError('Pinned source changed')
    data = json.loads(audit.read_text())
    pairs = [{'keys': [r['key'] for r in p['listings']], 'kind': p['signal'], 'distance': p['distance_m_approx']}
             for p in data['bridge_examples']]
    pairs += [{'keys': [p['left_row_key'], p['right_row_key']], 'kind': p['category'], 'distance': float(p['distance_m_approx'])}
              for p in data['example_compatible_pairs']]
    for pair in pairs:
        pair['id'] = hashlib.sha256((pair['kind'] + ':' + ':'.join(pair['keys'])).encode()).hexdigest()[:20]
    if len(pairs) != 30 or len({p['id'] for p in pairs}) != len(pairs):
        raise ValueError('Unexpected review sample')
    result = check_rules(restore, backup, pairs)
    payload = {'pairs': pairs, 'cards': card_details(restore, backup, {k for pair in pairs for k in pair['keys']})}
    encoded = json.dumps(payload, ensure_ascii=True, allow_nan=False)
    payload['batch'] = hashlib.sha256(encoded.encode()).hexdigest()
    encoded = json.dumps(payload, ensure_ascii=True, allow_nan=False).replace('<', '\\u003c')
    template = Path(__file__).with_name('p02_group_review_template.html').read_text(encoding='utf-8')
    with html.open('x', encoding='utf-8') as stream:
        stream.write(template.replace('@@DATA@@', encoded))
    result.update(batch=payload['batch'], pairs=len(pairs), cards=len(payload['cards']),
                  cards_with_history=sum(bool(c['history']) for c in payload['cards'].values()),
                  cards_with_public_url=sum(bool(c['url']) for c in payload['cards'].values()), html_sha256=digest(html))
    write_json(evaluation, result)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pg-restore', type=Path, required=True)
    parser.add_argument('--backup', type=Path, required=True)
    parser.add_argument('--html', type=Path, default=ROOT / 'p02-duplicate-review-20261118.html')
    parser.add_argument('--evaluation', type=Path, default=ROOT / 'p02-group-rules-20261118.json')
    args = parser.parse_args()
    main(args.pg_restore, args.backup, args.html, args.evaluation)
