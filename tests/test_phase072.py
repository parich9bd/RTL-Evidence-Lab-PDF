"""Check ODF-authored semantics and independently measured PDF geometry."""
import hashlib
import json
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import pdfplumber
import pypdfium2
from PIL import ImageStat

ROOT = Path(__file__).resolve().parents[1] / 'fixtures' / 'phase072'
OLD = ROOT.parent / 'phase071'
CM = 72 / 2.54
NS = {'draw': 'urn:oasis:names:tc:opendocument:xmlns:drawing:1.0',
      'svg': 'urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0',
      'text': 'urn:oasis:names:tc:opendocument:xmlns:text:1.0'}


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def authored_frames(spec, variant):
    """Independently reconstruct the intended text, cell region and semantics."""
    frames = [(spec['title'], (2, .6, 15, 1), None),
              ('Reference', (spec['meta_x'], spec['meta_y']-.7, 3, .7), None),
              (spec['metadata'].replace('{v}', variant), (spec['meta_x'], spec['meta_y'], 2.5, .8), ('non-table', None))]
    for i, t in enumerate(spec['tables']):
        x = t['x']
        for col, width in enumerate(t['widths']):
            header_id = f'p0-t{i+1}-h{col+1}'
            frames.append((t['headers'][col], (x, t['y'], width, t['row_height']), ('header', header_id)))
            for row, values in enumerate(t['rows']):
                value = values[col]
                if value is not None:
                    frames.append((value.replace('{v}', variant), (x, t['y']+(row+1)*t['row_height'], width, t['row_height']), ('table', header_id)))
            x += width
    return frames


def close_box(a, b):
    return all(abs(x-y) < .02 for x, y in zip(a, b))


def verify_document(doc, spec):
    assert digest(ROOT / doc['pdf']) == doc['sha256']
    assert digest(ROOT / doc['source']) == doc['source_sha256']
    frames = authored_frames(spec, doc['id'].rsplit('-', 1)[1])
    with ZipFile(ROOT / doc['source']) as odf:
        xml = ET.fromstring(odf.read('content.xml'))
    odf_frames = xml.findall('.//draw:frame', NS)
    assert len(odf_frames) == len(frames)
    for element, (value, region, _) in zip(odf_frames, frames):
        assert ''.join(element.find('.//text:p', NS).itertext()) == value
        actual = tuple(float(element.get(f'{{{NS["svg"]}}}{key}')[:-2]) for key in ('x', 'y', 'width', 'height'))
        assert all(abs(a-b) < .00001 for a, b in zip(actual, region))

    headers = {h['id']: h for h in doc['headers']}
    assert len(headers) == len(doc['headers'])
    annotations = doc['annotations']
    assert len({a['id'] for a in annotations}) == len(annotations)
    assert len(annotations) == sum(semantic is not None and semantic[0] in ('table', 'non-table') for _, _, semantic in frames)
    expected_header_ids = {semantic[1] for _, _, semantic in frames if semantic and semantic[0] == 'header'}
    assert set(headers) == expected_header_ids
    assert len(doc['pages']) == 1 and not doc['exceptions']
    rendered = pypdfium2.PdfDocument(str(ROOT / doc['pdf']))
    with pdfplumber.open(ROOT / doc['pdf']) as pdf:
        assert len(pdf.pages) == 1
        page = pdf.pages[0]
        assert doc['pages'][0] == {'index': 0, 'width': page.width, 'height': page.height}
        raster = rendered[0].render(scale=2).to_pil().convert('RGB')
        unused = annotations[:]
        for value, (x, y, w, h), semantic in frames:
            chars = [c for c in page.chars if c['x0'] >= x*CM-.1 and c['x1'] <= (x+w)*CM+.1 and c['top'] >= y*CM-.1 and c['bottom'] <= (y+h)*CM+.1]
            assert ''.join(c['text'] for c in chars) == value, (doc['id'], value)
            box = [min(c['x0'] for c in chars), page.height-max(c['bottom'] for c in chars), max(c['x1'] for c in chars), page.height-min(c['top'] for c in chars)]
            x0, y0, x1, y1 = box
            assert 0 <= x0 < x1 <= page.width and 0 <= y0 < y1 <= page.height
            if not semantic:
                continue
            kind, hid = semantic
            if kind == 'header':
                header = headers[hid]
                assert header['text'] == value and header['table_id'] == hid.rsplit('-h', 1)[0] and header['page_index'] == 0
                assert close_box(header['bbox'], box)
                continue
            matches = [a for a in unused if a['value'] == value and a['label'] == kind and a['header_id'] == hid and close_box(a['bbox'], box)]
            assert len(matches) == 1, (doc['id'], value, hid)
            annotation = matches[0]
            unused.remove(annotation)
            assert annotation['document_id'] == doc['id'] and annotation['page_index'] == 0 and annotation['status'] == 'supported'
            assert value.isdecimal()
            if hid:
                header = headers[hid]
                assert (annotation['table_id'], annotation['header_text'], annotation['header_bbox']) == (header['table_id'], header['text'], header['bbox'])
            else:
                assert all(annotation[k] is None for k in ('table_id', 'header_id', 'header_text', 'header_bbox'))
            crop = raster.crop((int(x0*2), int((page.height-y1)*2), int(x1*2)+1, int((page.height-y0)*2)+1))
            assert min(c[0] for c in ImageStat.Stat(crop).extrema) < 200
        assert not unused
        assert sum(c['text'].isdecimal() for c in page.chars) == sum(len(a['value']) for a in annotations)
        words = [w for w in page.extract_words() if w['text'].isdecimal()]
        assert len(words) == len(annotations)
        for word in words:
            box = [word['x0'], page.height-word['bottom'], word['x1'], page.height-word['top']]
            assert sum(a['value'] == word['text'] and close_box(a['bbox'], box) for a in annotations) == 1


def test_frozen_corpus_and_aggregate():
    layouts = {s['id']: s for s in load(ROOT / 'source/layouts.json')}
    assert len(layouts) == 6
    manifests = {s: load(ROOT / f'{s}.json') for s in ('train', 'validation', 'heldout')}
    assert [len(manifests[s]['families']) for s in manifests] == [3, 1, 2]
    families, docs = set(), set()
    all_labels = []
    for split, m in manifests.items():
        assert m['split'] == split and not families.intersection(m['families'])
        families.update(m['families'])
        assert Counter(d['family'] for d in m['documents']) == Counter({f: 3 for f in m['families']})
        for d in m['documents']:
            assert d['id'] not in docs
            docs.add(d['id'])
            verify_document(d, layouts[d['family']])
            all_labels.extend(d['annotations'])
            assert any(a['label'] == 'non-table' for a in d['annotations'])
    assert len(docs) == 18 and families == set(layouts)
    assert any('۰' <= c <= '۹' for a in all_labels for c in a['value'])
    assert any(len(t['tables']) > 1 for t in layouts.values())
    assert any(None in row for t in layouts.values() for table in t['tables'] for row in table['rows'])
    assert any(' ' in header for t in layouts.values() for table in t['tables'] for header in table['headers'])

    counts = load(ROOT / 'counts.json')
    for split, m in manifests.items():
        assert counts[split]['documents'] == len(m['documents'])
        assert counts[split]['tokens'] == sum(len(d['annotations']) for d in m['documents'])
        for family in m['families']:
            ds = [d for d in m['documents'] if d['family'] == family]
            assert counts[split]['families'][family] == {'documents': len(ds), 'tokens': sum(len(d['annotations']) for d in ds)}
    for font in load(ROOT / 'provenance.json')['font_sources']:
        assert digest(ROOT / font['path']) == font['sha256']
        assert (ROOT / font['licence']).is_file()

    aggregate = load(ROOT / 'aggregate.json')
    assert aggregate['version'] == '07.2'
    family_splits, doc_splits = {}, {}
    for split, members in aggregate['splits'].items():
        assert [Path(m['manifest']).parts[1] for m in members] == ['phase071', 'phase072']
        for member in members:
            manifest = ROOT / member['manifest']
            assert digest(manifest) == member['sha256']
            data = load(manifest)
            assert data['split'] == split and data['families'] == member['families']
            assert len(data['documents']) == len(member['documents'])
            for f in member['families']:
                assert f not in family_splits
                family_splits[f] = split
            for record, original in zip(member['documents'], data['documents']):
                assert record['id'] == original['id'] and record['sha256'] == original['sha256']
                assert (ROOT / record['pdf']).resolve() == (manifest.parent / original['pdf']).resolve()
                assert digest(ROOT / record['pdf']) == record['sha256']
                assert record['id'] not in doc_splits
                doc_splits[record['id']] = split
    assert set(aggregate['splits']) == {'train', 'validation', 'heldout'}
    assert len(family_splits) == 18 and len(doc_splits) == 54


def test_phase071_byte_inventory():
    frozen = load(ROOT / 'phase071-files.json')
    actual = {p.relative_to(OLD).as_posix(): digest(p) for p in OLD.rglob('*') if p.is_file()}
    assert actual == frozen
