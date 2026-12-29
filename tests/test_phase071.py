"""Verify authored labels against the frozen PDFs, without using the extractor."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import pdfplumber
import pypdfium2
from PIL import ImageStat
import arabic_reshaper
from bidi.algorithm import get_display

ROOT = Path(__file__).resolve().parents[1] / 'fixtures/phase071'


def load(name):
    return json.loads((ROOT / name).read_text(encoding='utf-8'))


def verify_document(doc):
    path = ROOT / doc['pdf']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == doc['sha256']
    ids = set()
    headers = {h['id']: h for h in doc['headers']}
    assert len(headers) == len(doc['headers'])
    rendered = pypdfium2.PdfDocument(str(path))
    layout = next(x for x in load('source/layouts.json') if x['id'] == doc['family'])
    variant = doc['id'].rsplit('-', 1)[1]
    expected = []
    for ti, table in enumerate(layout['tables']):
        for row in table['rows']:
            for col, value in enumerate(row):
                if value is not None:
                    expected.append((value.replace('{v}', variant), f'p0-t{ti+1}-h{col+1}'))
    assert [(a['value'], a['header_id']) for a in doc['annotations'] if a['label'] == 'table'] == expected
    with pdfplumber.open(path) as pdf:
        assert len(pdf.pages) == len(doc['pages'])
        for page_spec, page in zip(doc['pages'], pdf.pages):
            index = page_spec['index']
            assert (page.width, page.height) == (page_spec['width'], page_spec['height'])
            bitmap = rendered[index].render(scale=2).to_pil().convert('RGB')
            labels = [a for a in doc['annotations'] if a['page_index'] == index]
            for h in (h for h in doc['headers'] if h['page_index'] == index):
                hx0, hy0, hx1, hy1 = h['bbox']
                chars = [c['text'] for c in page.chars if hx0-.02 <= c['x0'] and c['x1'] <= hx1+.02 and abs((page.height-c['bottom'])-hy0) < .02]
                visual = get_display(arabic_reshaper.reshape(h['text'])) if any('\u0600' <= c <= '\u06ff' and not c.isdigit() for c in h['text']) else h['text']
                assert ''.join(chars) == visual
            # Every PDF numeric word must have a matching authored label, including
            # repeated values. This uses PDF text geometry, never extractor output.
            words = [w for w in page.extract_words() if w['text'].isdecimal()]
            assert len(words) == len(labels)
            unmatched = words[:]
            for a in labels:
                assert a['document_id'] == doc['id'] and a['id'] not in ids
                ids.add(a['id'])
                assert a['status'] == 'supported' and a['value'].isdecimal()
                x0, y0, x1, y1 = a['bbox']
                assert 0 <= x0 < x1 <= page.width and 0 <= y0 < y1 <= page.height
                crop = bitmap.crop((int(x0*2), int((page.height-y1)*2), int(x1*2)+1, int((page.height-y0)*2)+1))
                assert min(ImageStat.Stat(crop).extrema[channel][0] for channel in range(3)) < 200
                candidates = [w for w in unmatched if w['text'] == a['value'] and abs(w['x0']-x0) < .02 and abs(w['x1']-x1) < .02 and abs((page.height-w['bottom'])-y0) < .02 and abs((page.height-w['top'])-y1) < .02]
                assert len(candidates) == 1, (doc['id'], a, unmatched)
                unmatched.remove(candidates[0])
                if a['label'] == 'non-table':
                    assert all(a[k] is None for k in ('table_id', 'header_id', 'header_text', 'header_bbox'))
                else:
                    assert a['label'] == 'table'
                    h = headers[a['header_id']]
                    assert (h['table_id'], h['page_index'], h['text'], h['bbox']) == (a['table_id'], index, a['header_text'], a['header_bbox'])
                    hx0, hy0, hx1, hy1 = h['bbox']
                    assert 0 <= hx0 < hx1 <= page.width and 0 <= hy0 < hy1 <= page.height
                    assert any(hx0-.02 <= c['x0'] and c['x1'] <= hx1+.02 and abs((page.height-c['bottom'])-hy0) < .02 for c in page.chars)
        assert len(ids) == len(doc['annotations'])


def test_frozen_corpus():
    manifests = [load(f'{s}.json') for s in ('train', 'validation', 'heldout')]
    assert [len(m['families']) for m in manifests] == [6, 3, 3]
    families, documents = set(), set()
    counts = load('counts.json')
    for m in manifests:
        assert not families.intersection(m['families'])
        families.update(m['families'])
        assert Counter(d['family'] for d in m['documents']) == Counter({f: 3 for f in m['families']})
        assert counts[m['split']]['documents'] == len(m['documents'])
        assert counts[m['split']]['tokens'] == sum(len(d['annotations']) for d in m['documents'])
        for family in m['families']:
            ds = [d for d in m['documents'] if d['family'] == family]
            assert counts[m['split']]['families'][family] == {'documents': len(ds), 'tokens': sum(len(d['annotations']) for d in ds)}
        for d in m['documents']:
            assert d['id'] not in documents
            documents.add(d['id'])
            assert any(a['label'] == 'non-table' for a in d['annotations'])
            verify_document(d)
    assert len(documents) == 36 and len(families) == 12
    labels = [a for m in manifests for d in m['documents'] for a in d['annotations']]
    assert any('۰' <= c <= '۹' for a in labels for c in a['value'])
    assert any(a['value'].startswith('0') and len(a['value']) > 1 for a in labels)
