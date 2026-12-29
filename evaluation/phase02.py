"""Evaluate fixed corpora and store per-document failures and denominators."""
import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter_ns

from evaluation.run import ROOT, cases, score
from src.extract import extract

NEW = ROOT / 'fixtures' / 'phase02'
METHODS = ('baseline', 'geometry', 'geometry_v2')


def new_cases():
    for name, spec in json.loads((NEW / 'truth.json').read_text()).items():
        for number, rows in enumerate(spec['cases'], 1):
            yield NEW / 'pdf' / f'{name}-{number}.pdf', spec, rows


def evaluate(corpus, split=None):
    totals = {}
    runs = []
    for index, (path, spec, rows) in enumerate(corpus):
        if split and split != spec['split']:
            continue
        methods = METHODS[index % 3:] + METHODS[:index % 3]
        for method in methods:
            start = perf_counter_ns()
            cells = extract(path, method)
            elapsed = perf_counter_ns() - start
            counts, failures = score(cells, spec, rows)
            counts['assigned'] = sum(cell.header is not None for cell in cells)
            counts['ns'] = elapsed
            template = path.stem.rsplit('-', 1)[0]
            for key in (f"{spec['split']} {method}", f"template {template} {method}"):
                totals.setdefault(key, Counter()).update(counts)
            runs.append(dict(file=path.name, split=spec['split'], method=method,
                             counts=dict(counts), failures=failures))
    return dict(totals=totals, runs=runs)


def show(name, data):
    print(name)
    for key, c in sorted(data['totals'].items()):
        print(f"{key:30} pairs {c['pairs']}/{c['expected']} numeric {c['numbers']}/{c['expected']} "
              f"assigned accuracy {c['pairs']}/{c['assigned']} coverage {c['assigned']}/{c['emitted']} "
              f"abstain {c['abstained']}/{c['emitted']} review {c['review']} "
              f"missing/extra {c['missing']}/{c['extra']} {c['ns']/1e6:.2f}ms")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--split', choices=['dev', 'heldout'])
    parser.add_argument('--corpus', choices=['phase01', 'phase02', 'both'], default='both')
    args = parser.parse_args()
    result = {}
    for name, source in [('phase01', cases), ('phase02', new_cases)]:
        if args.corpus not in (name, 'both'):
            continue
        result[name] = evaluate(source(), args.split)
        show(name, result[name])
    if args.corpus == 'both' and not args.split:
        (ROOT / 'reports' / 'phase02-results.json').write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
