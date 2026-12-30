"""Validate the frozen synthetic corpus without reading PDF text or running models."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import pypdfium2

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = ROOT / 'fixtures/phase084/manifest.json'
MANIFEST_SHA256 = 'd5638205f33906d35e2903598c290a8e761ad17fac2075ed55e0a60742537a06'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def valid_box(box, width, height):
    return (len(box) == 4 and 0 <= box[0] < box[2] <= width
            and 0 <= box[1] < box[3] <= height)


def preflight():
    if digest(MANIFEST) != MANIFEST_SHA256:
        raise ValueError('manifest hash mismatch')
    data = json.loads(MANIFEST.read_text(encoding='utf-8'))
    for name, expected in data['files_sha256'].items():
        path = (ROOT / name).resolve()
        if not path.is_relative_to(ROOT) or digest(path) != expected:
            raise ValueError(f'locked file hash mismatch: {name}')
    layout = json.loads((ROOT / data['layout']).read_text(encoding='utf-8'))
    if len(layout) != data['pages'] or len({p['id'] for p in layout}) != len(layout):
        raise ValueError('page count or identity mismatch')
    counts = Counter()
    ids = set()
    for page in layout:
        path = ROOT / 'fixtures/phase084/pdf' / (page['id'] + '.pdf')
        if str(path.relative_to(ROOT)) not in data['files_sha256']:
            raise ValueError('unlocked PDF')
        with pypdfium2.PdfDocument(path) as pdf:
            if len(pdf) != 1 or pdf.get_page_size(0) != (page['width'], page['height']):
                raise ValueError('PDF page count or geometry mismatch')
        for box in page['header_cells'].values():
            if not valid_box(box, page['width'], page['height']):
                raise ValueError('invalid header geometry')
        for span in page['spans']:
            if span['id'] in ids or not valid_box(span['region'], page['width'], page['height']):
                raise ValueError('invalid span identity or geometry')
            ids.add(span['id'])
            counts[span['classification']] += 1
            if span['classification'] == 'table_cell' and (not span['row_id'] or span['column_id'] not in page['header_cells']):
                raise ValueError('invalid table identity')
            if ''.join(c['text'] for c in span['characters']) != span['text']:
                raise ValueError('character identity mismatch')
            for char in span['characters']:
                b, r = char['region'], span['region']
                if (not valid_box(b, page['width'], page['height']) or
                        not (r[0] <= b[0] < b[2] <= r[2] and r[1] <= b[1] < b[3] <= r[3])):
                    raise ValueError('invalid character region')
    if sum(counts.values()) != data['numeric_spans'] or dict(counts) != data['class_counts']:
        raise ValueError('numeric span counts mismatch')
    if set(p['renderer'] for p in layout) != set(data['renderers']) or set(p['language'] for p in layout) != set(data['languages']):
        raise ValueError('renderer or language mismatch')
    return {'pages': len(layout), 'numeric_spans': len(ids), 'class_counts': dict(counts)}


if __name__ == '__main__':
    print(json.dumps(preflight(), indent=2))
