"""Compare prior and candidate split guards against this batch's human decisions."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from p02_improvement_data import read_csv
from p02_lightweight_experiment import digest


ROOT = Path('runtime/exports')
DEV_SHA = '81a4c93d43373f6406d6db380f559f638d7ad5555d069b96ec58c48bd12ce28e'
CHOICES = {'same', 'different', 'unknown', 'pending'}


def load_json(text):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f'Duplicate JSON key: {key}')
            result[key] = value
        return result

    return json.loads(text, object_pairs_hook=unique)


def score(payload, document, groups):
    pairs = {p['id']: p for p in payload['pairs']}
    if (not isinstance(document, dict) or type(document.get('version')) is not int
            or document['version'] != 1 or document.get('batch') != payload['batch']
            or not isinstance(document.get('decisions'), dict)):
        raise ValueError('Expected version 1 decisions for this HTML batch')
    decisions = document['decisions']
    for key, decision in decisions.items():
        if (key not in pairs or not isinstance(decision, dict)
                or any(type(decision.get(axis)) is not str or decision[axis] not in CHOICES
                       for axis in ('apartment', 'building'))
                or not isinstance(decision.get('note'), str) or len(decision['note']) > 2000):
            raise ValueError(f'Invalid decision for pair {key}')

    counts = {axis: Counter() for axis in ('apartment', 'building')}
    comparison = {name: Counter({k: 0 for k in ('same_apartment_split', 'different_apartments_kept_together',
                                                'same_building_split', 'different_buildings_kept_together')})
                  for name in ('legacy', 'candidate')}
    contradictions, separated = [], {name: [] for name in comparison}
    for key, pair in pairs.items():
        decision = decisions.get(key, {'apartment': 'pending', 'building': 'pending'})
        apartment, building = decision['apartment'], decision['building']
        counts['apartment'][apartment] += 1
        counts['building'][building] += 1
        if apartment == 'same' and building == 'different':
            contradictions.append(key)
            continue
        left, right = pair['keys']
        together = {'legacy': groups[left] == groups[right],
                    'candidate': pair['archive_signals']['candidate_split_together']}
        for name, joined in together.items():
            if apartment == 'same' and not joined:
                comparison[name]['same_apartment_split'] += 1
                separated[name].append(key)
            if apartment == 'different' and joined:
                comparison[name]['different_apartments_kept_together'] += 1
            if building == 'same' and not joined:
                comparison[name]['same_building_split'] += 1
            if building == 'different' and joined:
                comparison[name]['different_buildings_kept_together'] += 1
    return {'batch': payload['batch'], 'pairs': len(pairs), 'labels': counts,
            'comparison': comparison, 'same_apartment_split_pair_ids': separated,
            'contradictory_pair_ids_excluded_from_comparison': contradictions,
            'interpretation': 'Only human labels in this selected batch. Co-location within a split guard is not an identity merge. A split pair may still land in the same partition.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('decisions', type=Path)
    parser.add_argument('--page', type=Path, default=ROOT / 'p02-duplicate-review-20261118.html')
    parser.add_argument('--rules', type=Path, default=ROOT / 'p02-group-rules-20261118.json')
    args = parser.parse_args()
    development = ROOT / 'p02-improvement-20261117/development-enriched.csv'
    rules = load_json(args.rules.read_text(encoding='utf-8'))
    if digest(args.page) != rules['html_sha256'] or digest(development) != DEV_SHA:
        raise ValueError('Reviewed page or development input hash mismatch')
    embedded = re.search(r'<script type="application/json" id="dataset">(.*?)</script>',
                         args.page.read_text(encoding='utf-8'), re.DOTALL)
    if not embedded:
        raise ValueError('Missing review data block')
    payload = load_json(embedded.group(1))
    if payload['batch'] != rules['batch'] or len(payload['pairs']) != rules['pairs']:
        raise ValueError('Page is not the expected review batch')
    if args.decisions.stat().st_size > 300_000:
        raise ValueError('Decisions file exceeds 300 kB')
    labels = load_json(args.decisions.read_text(encoding='utf-8-sig'))
    groups = {row['row_key']: row['group'] for row in read_csv(development)}
    print(json.dumps(score(payload, labels, groups), indent=2, allow_nan=False))


if __name__ == '__main__':
    main()
