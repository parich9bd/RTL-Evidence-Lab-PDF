"""Paired OCR evaluation with unnormalised text and spatial reference regions."""
import argparse
import json
from collections import Counter
from itertools import accumulate
from pathlib import Path
from time import perf_counter
from evaluation.phase03 import distance
from src.ocr import extract_document as baseline
from src.ocr31 import extract_document

ROOT = Path(__file__).resolve().parents[1]


def score(cells, spec, case):
    expected = {(r,c): (spec['headers'][c], value)
                for r,row in enumerate(case['rows']) for c,value in enumerate(row)
                if value is not None}
    counts = Counter(expected=len(expected), emitted=len(cells))
    failures = []
    edges = list(accumulate(spec['widths'], initial=20))
    for cell in cells:
        counts['assigned'] += cell['header'] is not None
        counts['abstained'] += cell['status'] == 'abstain'
        x0,y0,x1,y1 = cell['bbox']
        x,y = (x0+x1)/2,(y0+y1)/2
        col = next((i for i in range(len(edges)-1) if edges[i] <= x < edges[i+1]), -1)
        row = int((y-60)//40)
        key = (row,col)
        if key not in expected or not (20 <= x < 520 and 60 <= y < 180):
            counts['extra'] += 1
            counts['edits'] += len(cell['text'])
            failures.append({'extra': cell})
            continue
        header, value = expected.pop(key)
        counts['characters'] += len(value)
        counts['edits'] += distance(value, cell['text'])
        counts['numeric_exact'] += cell['text'] == value
        counts['header_correct'] += cell['header'] == header
        counts['pairs'] += cell['text'] == value and cell['header'] == header
        if cell['text'] != value or cell['header'] != header:
            failures.append({'expected': [header,value], 'actual': cell})
    for header,value in expected.values():
        counts['missing'] += 1
        counts['characters'] += len(value)
        counts['edits'] += len(value)
        failures.append({'missing': [header,value]})
    return counts, failures


def evaluate(directory, split, strategies):
    truth = json.loads((directory / 'truth.json').read_text())
    totals = {method: Counter() for method in strategies}
    runs = []
    for name,spec in truth.items():
        if spec['split'] != split:
            continue
        for i,case in enumerate(spec['cases'], 1):
            path = directory / 'pdf' / f'{name}-{i}.pdf'
            for method in strategies:
                start = perf_counter()
                cells = baseline(path) if method == 'baseline' else extract_document(path, method)
                elapsed = perf_counter()-start
                counts,failures = score(cells,spec,case)
                counts['seconds'] = elapsed
                totals[method].update(counts)
                runs.append(dict(file=path.name, method=method, quality=case['quality'],
                                 counts=dict(counts), failures=failures))
    return dict(totals=totals, runs=runs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fresh', action='store_true')
    args = parser.parse_args()
    directory = ROOT / ('fixtures/phase031' if args.fresh else 'fixtures/phase03')
    strategies = ('baseline','sparse') if args.fresh else ('baseline','spatial','threshold','sparse')
    result = evaluate(directory, 'heldout' if args.fresh else 'dev', strategies)
    target = ROOT / ('reports/phase031-heldout.json' if args.fresh else 'reports/phase031-dev.json')
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    for method, c in result['totals'].items():
        print(method, dict(c))


if __name__ == '__main__':
    main()
