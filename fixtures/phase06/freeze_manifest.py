"""Freeze author-specified values and physical table regions; does not invoke extraction."""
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
    for name, title, meta, headers, rows, width in PAGES:
        path = HERE / 'pdf' / f'{name}.pdf'
        with pdfplumber.open(path) as pdf:
            assert len(pdf.pages) == 1
            page = pdf.pages[0]
            assert page.chars and not page.images
            assert any('DejaVuSans' in c['fontname'] for c in page.chars)
            vertical = cluster([l['x0'] for l in page.lines if l['width'] == 0 and l['height'] > 100])
            horizontal = cluster([l['top'] for l in page.lines if l['height'] == 0 and l['width'] > 20])
            assert len(vertical) == 5 and len(horizontal) == 5, (name, vertical, horizontal)
            regions = []
            for r, row in enumerate(rows):
                for c, value in enumerate(row):
                    regions.append({'id': f'r{r+1}c{c+1}', 'header': headers[c], 'value': value,
                                    'bbox': [vertical[c], horizontal[r+1], vertical[c+1], horizontal[r+2]]})
            docs.append({'file': path.name, 'sha256': sha(path), 'page': 1, 'eligible': True, 'regions': regions})
    mixed = HERE / 'pdf' / 'mixed-scan.pdf'
    with pdfplumber.open(mixed) as pdf:
        assert len(pdf.pages) == 1 and pdf.pages[0].chars and pdf.pages[0].images
    docs.append({'file': mixed.name, 'sha256': sha(mixed), 'page': 1, 'eligible': False,
                 'exclusion': 'Rasterised table with selectable caption: mixed image/text, separately investigated.'})
    manifest = {'version': 1, 'renderer': 'LibreOfficeDev 26.8.0.0.alpha0 Writer/Web HTML to PDF',
                'font': 'DejaVu Sans (LibreOffice bundled; see fonts/LICENSE.txt)',
                'font_sha256': sha(HERE / 'fonts' / 'DejaVuSans.ttf'),
                'extractor_sha256': sha(ROOT / 'src' / 'extract.py'),
                'eligibility': 'One-page authored digital invoices/inventory with a four-column, three-row table; selectable text and no images. All six included. Mixed scan/text excluded from aggregate, tested separately.',
                'matching': 'For each page, sort emitted boxes by (top, left, bottom, right); match each to the first unmatched truth region fully containing the box. Unmatched predictions are extras and unmatched regions missing. No text-based matching. Headers and values are exact Unicode strings with no normalisation.',
                'metrics': 'Numeric exact and pair accuracy count matching regions / all 72 expected cells. Coverage is matched non-abstaining predictions / expected cells. Abstentions count all emitted cells with status abstain. Missing and extra count unmatched regions/predictions. Ambiguous neighbouring Qty/Count columns are included and scored against their authored labels.',
                'documents': docs}
    (HERE / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')

if __name__ == '__main__':
    main()
