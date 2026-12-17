"""Explain legacy connected groups using the pinned archive, without restoring it."""
import argparse
from collections import Counter, defaultdict
import hashlib
import itertools
import json
import math
from pathlib import Path

from p02_improvement_data import read_csv, write_json
from p02_lightweight_experiment import BACKUP_SHA, digest, norm, number, table_rows


def archive_graph(restore, backup):
    sales = {r['listing_id']: number(r['sale_price'], 5000, 1_000_000)
             for r in table_rows(restore, backup, 'property_sale_listing', ('listing_id', 'sale_price', 'currency'))
             if r['currency'] == 'EUR'}
    links = defaultdict(set)
    for r in table_rows(restore, backup, 'property_object_listing_link', ('listing_id', 'object_id')):
        links[r['listing_id']].add(r['object_id'])
    fields = ('id', 'source', 'property_type', 'offer_type', 'is_active', 'parse_status', 'source_currency',
              'source_price_amount', 'total_area_m2', 'rooms', 'floor', 'floors_total', 'region', 'city',
              'locality', 'street', 'street_number', 'latitude', 'longitude')
    for r in table_rows(restore, backup, 'property_listing', fields):
        if (r['source'], r['property_type'], r['offer_type'], r['is_active'], r['parse_status'], r['source_currency']) != (
                'SOURCE_999_MD', 'APARTMENT', 'SALE', 't', 'PARSED', 'EUR'):
            continue
        price = sales.get(r['id'])
        area, rooms = number(r['total_area_m2'], 12, 350), number(r['rooms'], 1, 12)
        lat, lon = number(r['latitude'], 45.4, 48.6), number(r['longitude'], 26.5, 30.3)
        if None in (price, area, rooms, lat, lon) or number(r['source_price_amount'], 5000, 1_000_000) != price:
            continue
        if len(links[r['id']]) != 1:
            continue
        city, street, building = norm(r['locality']) or norm(r['city']), norm(r['street']), norm(r['street_number'])
        address = (norm(r['region']), city, street, building) if city and street and building else None
        key = hashlib.sha256(('p02-development:' + r['id']).encode()).hexdigest()
        yield dict(key=key, obj=next(iter(links[r['id']])), address=address, cell=(round(lat, 4), round(lon, 4)),
                   point=(lat, lon), area=area, rooms=rooms, floor=number(r['floor'], -3, 70),
                   floors_total=number(r['floors_total'], 1, 80))


def components(rows, edge):
    parent = {}

    def find(key):
        while parent.setdefault(key, key) != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    for r in rows:
        obj = ('object', r['obj'])
        for key in edge(r):
            parent[find(key)] = find(obj)
    return [find(('object', r['obj'])) for r in rows]


def edges(row):
    if row['address']:
        yield 'address', row['address']
    yield 'cell', row['cell']


def summarize(assignment, indices):
    sizes = Counter(assignment[i] for i in indices)
    return {'components': len(sizes), 'largest': sorted(sizes.values(), reverse=True)[:10],
            'singletons': sum(n == 1 for n in sizes.values())}


def distance(p, q):
    return math.hypot((p[0] - q[0]) * 111_000, (p[1] - q[1]) * 75_000)


def run(root, restore, backup, output):
    if digest(backup) != BACKUP_SHA:
        raise ValueError('Archive hash mismatch')
    dataset = root / 'development-enriched.csv'
    if digest(dataset) != '81a4c93d43373f6406d6db380f559f638d7ad5555d069b96ec58c48bd12ce28e':
        raise ValueError('Development file hash mismatch')
    dev = {r['row_key']: r['group'] for r in read_csv(dataset)}
    rows = list(archive_graph(restore, backup))
    full = components(rows, edges)
    by_group, by_component = defaultdict(set), defaultdict(set)
    dev_indices = []
    for i, r in enumerate(rows):
        if r['key'] in dev:
            dev_indices.append(i)
            label = dev[r['key']]
            by_group[label].add(full[i])
            by_component[full[i]].add(label)
    if len(dev_indices) != len(dev) or any(len(v) != 1 for v in itertools.chain(by_group.values(), by_component.values())):
        raise ValueError('Legacy connected membership failed exact replay')
    target = [i for i in dev_indices if dev[rows[i]['key']] == '1055']
    if len(target) != 2200:
        raise ValueError('Unexpected target group')
    members = [r for r, label in zip(rows, full, strict=True) if label == full[target[0]]]
    addresses, cells = defaultdict(list), defaultdict(list)
    for r in members:
        if r['address']:
            addresses[r['address']].append(r)
        cells[r['cell']].append(r)
    ambiguous_cells = {k for k, part in cells.items() if len({r['address'] for r in part if r['address']}) > 1}
    broad_addresses = {k for k, part in addresses.items()
                       if max((distance(a, b) for a, b in itertools.combinations({r['point'] for r in part}, 2)), default=0) > 150}
    variants = {'legacy': full, 'object_only': components(rows, lambda r: ()),
                'object_and_address': components(rows, lambda r: [e for e in edges(r) if e[0] == 'address']),
                'object_and_cell': components(rows, lambda r: [e for e in edges(r) if e[0] == 'cell']),
                'omit_multi_address_cells': components(rows, lambda r: [e for e in edges(r) if e != ('cell', r['cell']) or e[1] not in ambiguous_cells]),
                'omit_multi_address_cells_and_broad_addresses': components(rows, lambda r: [e for e in edges(r)
                    if not (e[0] == 'cell' and e[1] in ambiguous_cells or e[0] == 'address' and e[1] in broad_addresses)])}
    queue, pair_counts = [], Counter()
    for r in read_csv(root / 'duplicate-manual-queue.csv'):
        if dev[r['left_row_key']] == dev[r['right_row_key']] == '1055':
            pair_counts[r['category']] += 1
            if r['category'] != 'insufficient_unit_features':
                queue.append(r)
    examples = []
    for kind, groups, flag in (('one_location_multiple_addresses', cells, ambiguous_cells),
                              ('one_address_distant_coordinates', addresses, broad_addresses)):
        ranked = sorted(flag, key=lambda k: (-len(groups[k]), k))
        for key in ranked[:10]:
            part = [r for r in groups[key] if r['key'] in dev]
            if len(part) < 2:
                continue
            if kind == 'one_location_multiple_addresses':
                pairs = ((a, b) for a, b in itertools.combinations(part, 2)
                         if a['address'] and b['address'] and a['address'] != b['address'])
                pair = next(pairs, None)
            else:
                pair = max(itertools.combinations(part, 2), key=lambda p: distance(p[0]['point'], p[1]['point']))
                if distance(pair[0]['point'], pair[1]['point']) <= 150:
                    continue
            if pair:
                a, b = pair
                examples.append({'signal': kind, 'archive_rows_using_key': len(groups[key]),
                                 'distance_m_approx': round(distance(a['point'], b['point']), 1),
                                 'listings': [{f: r[f] for f in ('key', 'area', 'rooms', 'floor', 'floors_total')} for r in pair],
                                 'manual_decision': 'PENDING'})
    result = {'archive_eligible_rows': len(rows), 'development_rows_reconciled': len(dev_indices),
              'development_groups_reconciled': len(by_group), 'group': '1055', 'archive_component_rows': len(members),
              'archive_object_links': len({r['obj'] for r in members}), 'address_keys': len(addresses), 'cell_keys': len(cells),
              'cells_with_multiple_address_keys': len(ambiguous_cells), 'address_keys_spanning_over_150m': len(broad_addresses),
              'development_group_sensitivity': {k: summarize(v, target) for k, v in variants.items()},
              'pairs_from_previous_queue': dict(pair_counts), 'bridge_examples': examples,
              'example_compatible_pairs': [r for r in queue if r['category'] == 'compatible_unit_features'][:10],
              'limits': 'Sensitivity changes edges only. Identity remains unverified. No merge or regrouping for training.'}
    write_json(output, result)
    print(json.dumps({k: v for k, v in result.items() if not k.endswith(('examples', '_pairs'))}, indent=2))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=Path('runtime/exports/p02-improvement-20261117'))
    p.add_argument('--pg-restore', type=Path, required=True)
    p.add_argument('--backup', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    run(a.root, a.pg_restore, a.backup, a.output)
