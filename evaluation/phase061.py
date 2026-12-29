"""Compare frozen methods using committed physical-region manifests."""
import argparse
import json
from collections import Counter
from pathlib import Path

from evaluation.phase06 import ROOT, digest, score
from src.extract import extract as legacy_extract
from src.geometry_v3 import extract as candidate_extract

METHODS = ('baseline', 'geometry_v2', 'geometry_v3')


def evaluate(manifest_path):
    manifest_path = Path(manifest_path)
    manifest = json.loads(manifest_path.read_text())
    if digest(ROOT / 'src/extract.py') != manifest['extractor_sha256']:
        raise ValueError('Frozen baseline extractor changed')
    if manifest.get('v3_sha256') and digest(ROOT / 'src/geometry_v3.py') != manifest['v3_sha256']:
        raise ValueError('Frozen candidate extractor changed')
    results = []
    totals = {method: Counter() for method in METHODS}
    for spec in manifest['documents']:
        path = manifest_path.parent / 'pdf' / spec['file']
        if digest(path) != spec['sha256']:
            raise ValueError(f'PDF changed: {path}')
        if not spec['eligible']:
            continue
        methods = {}
        for method in METHODS:
            cells = candidate_extract(path) if method == 'geometry_v3' else legacy_extract(path, method)
            counts, failures = score(cells, spec['regions'])
            totals[method].update(counts)
            methods[method] = {'counts': counts, 'failures': failures}
        results.append({'file': spec['file'], 'methods': methods,
                        'paired_v3_minus_v2': {key: methods['geometry_v3']['counts'][key] - methods['geometry_v2']['counts'][key]
                                               for key in ('numeric_exact', 'pairs', 'covered', 'abstentions', 'missing', 'extra')}})
    return {'manifest_sha256': digest(manifest_path), 'v3_sha256': digest(ROOT / 'src/geometry_v3.py'),
            'totals': {method: dict(value) for method, value in totals.items()}, 'documents': results}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('manifest')
    parser.add_argument('output')
    parser.add_argument('--v3-sha256', help='Require the previously frozen candidate hash')
    args = parser.parse_args()
    if args.v3_sha256 and digest(ROOT / 'src/geometry_v3.py') != args.v3_sha256:
        raise ValueError('Candidate differs from the pre-held-out freeze')
    result = evaluate(args.manifest)
    Path(args.output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps(result['totals'], ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
