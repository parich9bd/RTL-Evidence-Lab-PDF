"""Freeze author-specified strings and source-cell regions without running extractors."""
import hashlib
import json
from pathlib import Path
import pdfplumber
from generate import HERE, PAGES

ROOT = HERE.parents[1]

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def cluster(values):
    groups = []
    for value in sorted(values):
        if groups and value - groups[-1][-1] < 2:
            groups[-1].append(value)
        else:
            groups.append([value])
    return [round(sum(g) / len(g), 3) for g in groups]

def main():
    docs = []
    for spec in PAGES:
        pdf_path = HERE / 'pdf' / (spec['name'] + '.pdf')
        with pdfplumber.open(pdf_path) as pdf:
            assert len(pdf.pages) == 1 and pdf.pages[0].chars and not pdf.pages[0].images
            page = pdf.pages[0]
            if spec['border']:
                x = cluster([line['x0'] for line in page.lines if line['width'] == 0])
                y = cluster([line['top'] for line in page.lines if line['height'] == 0])
                assert len(x) == len(spec['headers']) + 1 and len(y) == len(spec['rows']) + 2, (spec['name'], x, y)
            else:
                # Manual physical boundaries for the borderless ODF table, checked against the rendered PDF.
                x = [56.7, 171.7, 286.7, 401.7, 555.5]
                y = [102, 125.5, 148.5, 171.5, 194.5, 217]
            regions = []
            for row, values in enumerate(spec['rows']):
                for col, value in enumerate(values):
                    regions.append({'id': f'r{row+1}c{col+1}', 'header': spec['headers'][col], 'value': value,
                                    'bbox': [x[col], y[row+1], x[col+1], y[row+2]]})
            docs.append({'file': pdf_path.name, 'sha256': sha(pdf_path), 'page': 1, 'eligible': True, 'regions': regions})
    manifest = {'version': 1, 'description': 'Fresh synthetic ODF-authored pages; 3/4/5 columns, 2–4 data rows, multiple alignments and borderless/ruled styles.',
                'extractor_sha256': sha(ROOT / 'src/extract.py'), 'v3_sha256': sha(ROOT / 'src/geometry_v3.py'),
                'eligibility': 'All four independently authored single-page digital table documents included; no image pages.',
                'matching': 'Same physical containment, exact Unicode, one-to-one region matching and metrics frozen in Phase 06 manifest; no value-based matching.',
                'documents': docs}
    (HERE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')

if __name__ == '__main__':
    main()
