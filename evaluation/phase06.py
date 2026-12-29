"""Frozen region-based renderer-transfer evaluation; no extractor tuning."""
import hashlib
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

import pdfplumber
from src.extract import extract

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / 'fixtures' / 'phase06'
METHODS = ('baseline', 'geometry_v2')


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def score(cells, regions):
    unmatched = {region['id']: region for region in regions}
    counts = Counter(expected=len(regions), emitted=len(cells), numeric_exact=0, pairs=0,
                     covered=0, abstentions=0, missing=0, extra=0)
    failures = []
    for cell in sorted(cells, key=lambda c: (c.bbox[1], c.bbox[0], c.bbox[3], c.bbox[2])):
        counts['abstentions'] += cell.status == 'abstain'
        x0, y0, x1, y1 = cell.bbox
        region = next((r for r in unmatched.values() if r['bbox'][0] <= x0 < x1 <= r['bbox'][2]
                       and r['bbox'][1] <= y0 < y1 <= r['bbox'][3]), None)
        if region is None:
            counts['extra'] += 1
            failures.append({'kind': 'extra', 'actual': asdict(cell)})
            continue
        del unmatched[region['id']]
        counts['covered'] += cell.status != 'abstain'
        counts['numeric_exact'] += cell.value == region['value']
        counts['pairs'] += (cell.header, cell.value) == (region['header'], region['value'])
        if (cell.header, cell.value) != (region['header'], region['value']):
            failures.append({'kind': 'mismatch', 'expected': region, 'actual': asdict(cell)})
    counts['missing'] = len(unmatched)
    failures.extend({'kind': 'missing', 'expected': r} for r in unmatched.values())
    return dict(counts), failures


def main():
    manifest = json.loads((CORPUS / 'manifest.json').read_text())
    if digest(ROOT / 'src' / 'extract.py') != manifest['extractor_sha256']:
        raise RuntimeError('Extractor does not match the pre-evaluation freeze')
    totals = {method: Counter() for method in METHODS}
    documents = []
    for doc in manifest['documents']:
        path = CORPUS / 'pdf' / doc['file']
        if digest(path) != doc['sha256']:
            raise RuntimeError(f"PDF hash changed: {doc['file']}")
        if not doc['eligible']:
            with pdfplumber.open(path) as pdf:
                page = pdf.pages[0]
                mixed = {'file': doc['file'], 'selectable_characters': len(page.chars),
                         'images': len(page.images), 'workspace_classification': 'digital' if page.chars else 'scanned',
                         'expected_classification': 'mixed scan/text', 'excluded': doc['exclusion']}
            continue
        result = {'file': doc['file'], 'methods': {}}
        for method in METHODS:
            counts, failures = score(extract(path, method), doc['regions'])
            totals[method].update(counts)
            result['methods'][method] = {'counts': counts, 'failures': failures}
        result['paired_difference_geometry_v2_minus_baseline'] = {key: result['methods']['geometry_v2']['counts'][key] - result['methods']['baseline']['counts'][key] for key in ('numeric_exact', 'pairs', 'covered', 'abstentions', 'missing', 'extra')}
        documents.append(result)
    output = {'manifest_sha256': digest(CORPUS / 'manifest.json'), 'extractor_sha256': manifest['extractor_sha256'],
              'totals': {key: dict(value) for key, value in totals.items()}, 'documents': documents, 'mixed_case': mixed}
    (ROOT / 'reports' / 'phase06-results.json').write_text(json.dumps(output, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'totals': output['totals'], 'mixed_case': mixed}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
