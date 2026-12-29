"""Score by physical location, independently of predicted headers and text."""
import argparse
import json
from collections import Counter
from dataclasses import asdict
from itertools import accumulate
from pathlib import Path
from time import perf_counter_ns

from src.extract import extract

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "fixtures"


def cases():
    for name, spec in json.loads((FIXTURES / "truth.json").read_text()).items():
        for number, rows in enumerate(spec["cases"], 1):
            yield FIXTURES / "pdf" / f"{name}-{number}.pdf", spec, rows


def score(cells, spec, rows):
    edges = list(accumulate(spec["widths"], initial=20))
    expected = {}
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            if value is not None:
                expected[(edges[c], 60 + r*40, edges[c+1], 100 + r*40)] = (
                    spec["headers"][c], value)
    counts = Counter(expected=len(expected), emitted=len(cells), pairs=0, numbers=0,
                     missing=0, extra=0, abstained=0, review=0)
    failures = []
    for cell in cells:
        counts["abstained"] += cell.status == "abstain"
        counts["review"] += cell.status == "review"
        x, y, right, bottom = cell.bbox
        region = next((box for box in expected if cell.page == 1
                       and box[0] <= x < right <= box[2]
                       and box[1] <= y < bottom <= box[3]), None)
        if region is None:
            counts["extra"] += 1
            failures.append(dict(extra=asdict(cell)))
            continue
        header, value = expected.pop(region)
        counts["numbers"] += cell.value == value
        if (cell.header, cell.value) == (header, value):
            counts["pairs"] += 1
        else:
            failures.append(dict(expected=[header, value], actual=asdict(cell)))
    counts["missing"] = len(expected)
    failures.extend(dict(missing=pair, region=box) for box, pair in expected.items())
    return counts, failures


def run(split):
    totals = {}
    results = []
    for i, (path, spec, rows) in enumerate(cases()):
        if split and split != spec["split"]:
            continue
        methods = ["baseline", "geometry"]
        if i % 2:
            methods.reverse()
        for method in methods:
            start = perf_counter_ns()
            cells = extract(path, method)
            elapsed = perf_counter_ns() - start
            counts, failures = score(cells, spec, rows)
            counts["ns"] = elapsed
            for key in (spec["split"], "all"):
                totals.setdefault(f"{key} {method}", Counter()).update(counts)
            results.append(dict(file=path.name, method=method, counts=counts, failures=failures))
    for key, c in sorted(totals.items()):
        print(f"{key:18} pairs {c['pairs']}/{c['expected']} numeric {c['numbers']}/{c['expected']} "
              f"missing {c['missing']} extra {c['extra']} abstain {c['abstained']}/{c['emitted']} "
              f"review {c['review']} {c['ns']/1e6:.2f} ms")
    if not split:
        report = ROOT / "reports/results.json"
        report.write_text(json.dumps(dict(totals=totals, runs=results),
                                     ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "heldout"])
    run(parser.parse_args().split)
