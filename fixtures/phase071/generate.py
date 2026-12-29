"""Generate Phase 07.1 synthetic documents from the authored layout definitions."""
import argparse
import hashlib
import json
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parents[1]
LAYOUTS = json.loads((ROOT / 'source/layouts.json').read_text(encoding='utf-8'))
pdfmetrics.registerFont(TTFont('Vazir', str(PROJECT / 'fixtures/fonts/Vazirmatn-Regular.ttf')))
pdfmetrics.registerFont(TTFont('DejaVu', str(PROJECT / 'fixtures/phase06/fonts/DejaVuSans.ttf')))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def generate(layout, variant):
    name = layout['id']
    doc_id = f'{name}-{variant}'
    path = ROOT / 'pdf' / f'{doc_id}.pdf'
    canvas = Canvas(str(path), pagesize=(layout['width'], layout['height']), invariant=1, pageCompression=1)
    canvas.setTitle(f'Synthetic {name} {variant}')
    font = layout['font']
    annotations, headers, pages = [], [], []

    def draw(text, x, y, size, *, numeric=False, table=None, header=None, page=0):
        visual = get_display(arabic_reshaper.reshape(text)) if any('\u0600' <= c <= '\u06ff' and not c.isdigit() for c in text) else text
        canvas.setFont(font, size)
        canvas.drawString(x, y, visual)
        ascent, descent = pdfmetrics.getAscentDescent(font, size)
        box = [round(x, 3), round(y + descent, 3), round(x + pdfmetrics.stringWidth(visual, font, size), 3), round(y + descent + size, 3)]
        if numeric:
            annotations.append({'id': f'n{len(annotations)+1}', 'document_id': doc_id, 'page_index': page, 'value': text, 'bbox': box, 'table_id': table, 'header_id': header['id'] if header else None, 'header_text': header['text'] if header else None, 'header_bbox': header['bbox'] if header else None, 'label': 'table' if table else 'non-table', 'status': 'supported'})
        return box

    def make_page(page, tables):
        pages.append({'index': page, 'width': layout['width'], 'height': layout['height']})
        canvas.setFillColor(colors.black)
        draw(layout['title'], 32, layout['height']-35, 14, page=page)
        draw(str(variant).zfill(3), layout['width']-80, layout['height']-35, 10, numeric=True, page=page)
        for ti, t in enumerate(tables):
            tid = f'p{page}-t{ti+1}'
            x, top, widths = t['x'], t['top'], t['widths']
            row_height = t['row_height']
            xs = [x]
            for w in widths:
                xs.append(xs[-1] + w)
            if t['style'] == 'grid':
                for edge in xs:
                    canvas.line(edge, top, edge, top-row_height*(len(t['rows'])+1))
                for ri in range(len(t['rows'])+2):
                    canvas.line(x, top-ri*row_height, xs[-1], top-ri*row_height)
            elif t['style'] == 'rules':
                for ri in (0, 1, len(t['rows'])+1):
                    canvas.line(x, top-ri*row_height, xs[-1], top-ri*row_height)
            hs = []
            for col, text in enumerate(t['headers']):
                hx = xs[col]+6
                bbox = draw(text, hx, top-row_height+8, t['header_size'], page=page)
                h = {'id': f'{tid}-h{col+1}', 'table_id': tid, 'page_index': page, 'text': text, 'bbox': bbox}
                hs.append(h); headers.append(h)
            if t.get('group_header'):
                # One physical cell spans all columns above the leaf headers.
                canvas.rect(x, top, xs[-1] - x, 22, stroke=1, fill=0)
                draw(t['group_header'], x+6, top+7, 9, page=page)
            for ri, row in enumerate(t['rows']):
                for ci, value in enumerate(row):
                    if value is not None:
                        # Variant offsets preserve equal-number and leading-zero cases.
                        value = value.replace('{v}', str(variant))
                        draw(value, xs[ci]+6, top-(ri+2)*row_height+8, t['value_size'], numeric=True, table=tid, header=hs[ci], page=page)
        canvas.showPage()

    make_page(0, layout['tables'])
    if layout.get('non_table_page'):
        make_page(1, [])
    canvas.save()
    return {'id': doc_id, 'family': name, 'pdf': f'pdf/{doc_id}.pdf', 'sha256': digest(path), 'pages': pages, 'headers': headers, 'annotations': annotations, 'exceptions': []}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--family', help='generate a single family for incremental verification')
    args = parser.parse_args()
    chosen = [x for x in LAYOUTS if not args.family or x['id'] == args.family]
    if not chosen:
        parser.error('unknown family')
    docs = [generate(layout, variant) for layout in chosen for variant in (1, 2, 3)]
    if args.family:
        (ROOT / 'pilot.json').write_text(json.dumps({'documents': docs}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
        return
    splits = {'train': [x['id'] for x in LAYOUTS[:6]], 'validation': [x['id'] for x in LAYOUTS[6:9]], 'heldout': [x['id'] for x in LAYOUTS[9:12]]}
    for split, families in splits.items():
        entries = [d for d in docs if d['family'] in families]
        (ROOT / f'{split}.json').write_text(json.dumps({'split': split, 'families': families, 'documents': entries}, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    counts = {split: {'families': {f: {'documents': sum(d['family'] == f for d in docs), 'tokens': sum(len(d['annotations']) for d in docs if d['family'] == f)} for f in families}, 'documents': sum(d['family'] in families for d in docs), 'tokens': sum(len(d['annotations']) for d in docs if d['family'] in families)} for split, families in splits.items()}
    (ROOT / 'counts.json').write_text(json.dumps(counts, ensure_ascii=False, indent=2)+'\n')

if __name__ == '__main__':
    main()
