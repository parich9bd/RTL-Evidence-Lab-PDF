"""Compare frozen Phase 03.1 and strict-TSV candidate on identical scans."""
import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter
from evaluation.phase031 import score
from src.ocr31 import extract_document as original
from src.ocr32 import extract_document as repaired

ROOT = Path(__file__).resolve().parents[1]


def evaluate(directory, split):
    totals = {'frozen': Counter(), 'repaired': Counter()}
    runs = []
    for name, spec in json.loads((directory / 'truth.json').read_text()).items():
        if spec['split'] != split:
            continue
        for i, case in enumerate(spec['cases'], 1):
            path = directory / 'pdf' / f'{name}-{i}.pdf'
            for method, extractor in (('frozen', original), ('repaired', repaired)):
                start = perf_counter()
                cells = extractor(path)
                counts, failures = score(cells, spec, case)
                counts['seconds'] = perf_counter()-start
                totals[method].update(counts)
                runs.append(dict(file=path.name, method=method, counts=dict(counts), failures=failures))
    return dict(totals=totals, runs=runs)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--fresh', action='store_true')
    args = parser.parse_args()
    directory = ROOT / ('fixtures/phase032' if args.fresh else 'fixtures/phase03')
    result = evaluate(directory, 'heldout' if args.fresh else 'dev')
    target = ROOT / ('reports/phase032-heldout.json' if args.fresh else 'reports/phase032-dev.json')
    target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    for method, counts in result['totals'].items():
        print(method, dict(counts))


if __name__ == '__main__':
    main()
