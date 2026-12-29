"""Score OCR independently by expected PDF regions, without normalising strings."""
import json
import subprocess
import importlib.metadata
from collections import Counter
from pathlib import Path
from itertools import accumulate
from time import perf_counter
from src.ocr import extract_document

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / 'fixtures/phase03'


def distance(a, b):
    previous = list(range(len(b)+1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(current[-1]+1, previous[j]+1, previous[j-1]+(ca != cb)))
        previous = current
    return previous[-1]


def run():
    totals = {}
    runs = []
    truth = json.loads((FIX / 'truth.json').read_text())
    for name, spec in truth.items():
        for n, case in enumerate(spec['cases'], 1):
            path = FIX / 'pdf' / f'{name}-{n}.pdf'
            start = perf_counter()
            cells = extract_document(path)
            elapsed = perf_counter() - start
            expected = {(r,c): (spec['headers'][c], value)
                        for r,row in enumerate(case['rows']) for c,value in enumerate(row)
                        if value is not None}
            count = Counter(expected=len(expected), emitted=len(cells), seconds=elapsed)
            failures = []
            for cell in cells:
                count['assigned'] += cell['header'] is not None
                count['abstained'] += cell['status'] == 'abstain'
                count['review'] += cell['status'] == 'review'
                x0,y0,x1,y1 = cell['bbox']
                x,y = (x0+x1)/2,(y0+y1)/2
                edges = list(accumulate(spec['widths'], initial=20))
                col = next((i for i in range(len(edges)-1) if edges[i] <= x < edges[i+1]), -1)
                row = int((y-60)//40)
                key = (row,col)
                if key not in expected or not (20 <= x < 520 and 60 <= y < 180):
                    count['extra'] += 1
                    count['edits'] += len(cell['text'])
                    failures.append({'extra': cell})
                    continue
                header,value = expected.pop(key)
                count['characters'] += len(value)
                count['edits'] += distance(value, cell['text'])
                count['numeric_exact'] += cell['text'] == value
                count['header_correct'] += cell['header'] == header
                count['pairs'] += cell['text'] == value and cell['header'] == header
                if cell['text'] != value or cell['header'] != header:
                    failures.append({'expected': [header,value], 'actual': cell})
            for header,value in expected.values():
                count['missing'] += 1
                count['characters'] += len(value)
                count['edits'] += len(value)
                failures.append({'missing': [header,value]})
            for key in (spec['split'], case['quality'], f"{spec['split']} {case['quality']}", f'template {name}'):
                totals.setdefault(key, Counter()).update(count)
            runs.append(dict(file=path.name, split=spec['split'], quality=case['quality'], counts=dict(count), failures=failures))
    report = dict(metadata={'tesseract': subprocess.run(['tesseract', '--version'], capture_output=True, text=True, check=True).stdout.splitlines()[0], 'languages': 'fas+eng', 'pypdfium2': importlib.metadata.version('pypdfium2'), 'render_dpi': 200, 'psm': 6}, totals=totals, runs=runs)
    (ROOT / 'reports/phase03-results.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    for key,c in sorted(totals.items()):
        print(f"{key:20} CER {c['edits']}/{c['characters']} numeric {c['numeric_exact']}/{c['expected']} pairs {c['pairs']}/{c['expected']} coverage {c['assigned']}/{c['emitted']} abstain {c['abstained']}/{c['emitted']} missing {c['missing']} extra {c['extra']} {c['seconds']:.2f}s")


if __name__ == '__main__':
    run()
