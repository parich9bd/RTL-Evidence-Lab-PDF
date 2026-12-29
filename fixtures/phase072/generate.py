"""Author ODF Draw documents, export with LibreOffice, and freeze source-led labels.

This deliberately never imports the application extractor. Text boxes in the PDF
are measurements; their semantic identity comes from the positioned ODF source.
"""
import argparse
import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pdfplumber

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CM = 72 / 2.54
NS = '''xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"'''


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def authored_frames(spec, variant):
    """Return positioned text and semantic relationships before PDF export."""
    frames = [dict(kind='title', text=spec['title'], x=2, y=.6, w=15, h=1),
              dict(kind='metadata_label', text='Reference', x=spec['meta_x'], y=spec['meta_y']-.7, w=3, h=.7),
              dict(kind='non-table', text=spec['metadata'].replace('{v}', str(variant)), x=spec['meta_x'], y=spec['meta_y'], w=2.5, h=.8)]
    for ti, table in enumerate(spec['tables']):
        x = table['x']
        tid = f'p0-t{ti+1}'
        for col, width in enumerate(table['widths']):
            common = dict(x=x, w=width, h=table['row_height'], size=table['size'])
            hid = f'{tid}-h{col+1}'
            frames.append(dict(kind='header', text=table['headers'][col], y=table['y'], table_id=tid, header_id=hid, **common))
            for row, values in enumerate(table['rows']):
                value = values[col]
                if value is not None:
                    frames.append(dict(kind='table', text=value.replace('{v}', str(variant)), y=table['y']+(row+1)*table['row_height'], table_id=tid, header_id=hid, **common))
            x += width
    return frames


def author(spec, variant):
    name = f"{spec['id']}-{variant}"
    path = HERE / 'source' / f'{name}.odg'
    frames = authored_frames(spec, variant)
    styles = []
    for size in {10, 11, 14} | {t['size'] for t in spec['tables']}:
        font = escape(spec['font'], {'"': '&quot;'})
        styles.append(f'<style:style style:name="T{size}" style:family="paragraph"><style:text-properties fo:font-family="{font}" style:font-family-complex="{font}" fo:font-size="{size}pt" style:font-size-complex="{size}pt"/></style:style>')
    drawings = []
    for table in spec['tables']:
        x, y = table['x'], table['y']
        total = sum(table['widths'])
        h = table['row_height']
        if table['shade']:
            drawings.append(f'<draw:rect draw:style-name="Shade" svg:x="{x}cm" svg:y="{y}cm" svg:width="{total}cm" svg:height="{h}cm"/>')
        if table['borders'] == 'grid':
            for row in range(len(table['rows'])+1):
                x = table['x']
                for width in table['widths']:
                    drawings.append(f'<draw:rect draw:style-name="Border" svg:x="{x}cm" svg:y="{y+row*h}cm" svg:width="{width}cm" svg:height="{h}cm"/>')
                    x += width
        elif table['borders'] == 'rules':
            for row in (0, 1, len(table['rows'])+1):
                yy = y+row*h
                drawings.append(f'<draw:line draw:style-name="Border" svg:x1="{x}cm" svg:x2="{x+total}cm" svg:y1="{yy}cm" svg:y2="{yy}cm"/>')
    for f in frames:
        size = 14 if f['kind'] == 'title' else f.get('size', 10)
        drawings.append(f'<draw:frame draw:style-name="Frame" svg:x="{f["x"]}cm" svg:y="{f["y"]}cm" svg:width="{f["w"]}cm" svg:height="{f["h"]}cm"><draw:text-box><text:p text:style-name="T{size}">{escape(f["text"])}</text:p></draw:text-box></draw:frame>')
    content = f'''<?xml version="1.0" encoding="UTF-8"?><office:document-content {NS} office:version="1.2"><office:automatic-styles><style:style style:name="Frame" style:family="graphic"><style:graphic-properties draw:fill="none" draw:stroke="none" draw:auto-grow-height="false" draw:auto-grow-width="false"/></style:style><style:style style:name="Border" style:family="graphic"><style:graphic-properties draw:fill="none" draw:stroke="solid" svg:stroke-color="#444444" svg:stroke-width="0.02cm"/></style:style><style:style style:name="Shade" style:family="graphic"><style:graphic-properties draw:fill="solid" draw:fill-color="#eeeeee" draw:stroke="none"/></style:style>{''.join(styles)}</office:automatic-styles><office:body><office:drawing><draw:page draw:name="page1" draw:master-page-name="Default">{''.join(drawings)}</draw:page></office:drawing></office:body></office:document-content>'''
    styles_xml = f'''<?xml version="1.0" encoding="UTF-8"?><office:document-styles {NS} office:version="1.2"><office:automatic-styles><style:page-layout style:name="Page"><style:page-layout-properties fo:page-width="21.59cm" fo:page-height="27.94cm" fo:margin="0cm"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Default" style:page-layout-name="Page"/></office:master-styles></office:document-styles>'''
    manifest = '''<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.graphics"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>'''
    with ZipFile(path, 'w') as archive:
        archive.writestr('mimetype', 'application/vnd.oasis.opendocument.graphics', compress_type=ZIP_STORED)
        archive.writestr('content.xml', content, compress_type=ZIP_DEFLATED)
        archive.writestr('styles.xml', styles_xml, compress_type=ZIP_DEFLATED)
        archive.writestr('META-INF/manifest.xml', manifest, compress_type=ZIP_DEFLATED)
    return path


def box_in_frame(char, frame):
    # ODF coordinates are top-left; all content must stay inside its authored frame.
    return (char['x0'] >= frame['x']*CM-.1 and char['x1'] <= (frame['x']+frame['w'])*CM+.1 and
            char['top'] >= frame['y']*CM-.1 and char['bottom'] <= (frame['y']+frame['h'])*CM+.1)


def measure(spec, variant):
    name = f"{spec['id']}-{variant}"
    pdf_path = HERE / 'pdf' / f'{name}.pdf'
    source_path = HERE / 'source' / f'{name}.odg'
    frames = authored_frames(spec, variant)
    with pdfplumber.open(pdf_path) as pdf:
        if len(pdf.pages) != 1:
            raise ValueError(f'{name}: expected one page, got {len(pdf.pages)}')
        page = pdf.pages[0]
        results = []
        for frame in frames:
            chars = [c for c in page.chars if box_in_frame(c, frame)]
            actual = ''.join(c['text'] for c in chars)
            if actual != frame['text']:
                raise ValueError(f"{name}: {frame['kind']} {frame['text']!r} in authored frame rendered as {actual!r}")
            bbox = [round(min(c['x0'] for c in chars), 3), round(page.height-max(c['bottom'] for c in chars), 3), round(max(c['x1'] for c in chars), 3), round(page.height-min(c['top'] for c in chars), 3)]
            results.append((frame, bbox, sorted(set(c['fontname'].split('+')[-1] for c in chars))))
        headers = [dict(id=f['header_id'], table_id=f['table_id'], page_index=0, text=f['text'], bbox=box) for f, box, _ in results if f['kind'] == 'header']
        by_id = {h['id']: h for h in headers}
        annotations = []
        for f, box, _ in results:
            if f['kind'] not in ('table', 'non-table'):
                continue
            h = by_id[f['header_id']] if f['kind'] == 'table' else None
            annotations.append(dict(id=f'n{len(annotations)+1}', document_id=name, page_index=0, value=f['text'], bbox=box, label=f['kind'], table_id=f.get('table_id'), header_id=f.get('header_id'), header_text=h['text'] if h else None, header_bbox=h['bbox'] if h else None, status='supported'))
        fonts = sorted(set(font for _, _, names in results for font in names))
        return dict(id=name, family=spec['id'], pdf=f'pdf/{name}.pdf', sha256=sha(pdf_path), source=f'source/{name}.odg', source_sha256=sha(source_path), pages=[dict(index=0,width=page.width,height=page.height)], headers=headers, annotations=annotations, embedded_fonts=fonts, exceptions=[])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--family')
    parser.add_argument('--replace', action='store_true', help='replace existing frozen files; use only for a new freeze')
    args = parser.parse_args()
    layouts = json.loads((HERE / 'source/layouts.json').read_text(encoding='utf-8'))
    layouts = [s for s in layouts if not args.family or s['id'] == args.family]
    if not layouts:
        parser.error('unknown family')
    existing = [HERE / 'source' / f"{s['id']}-{v}.odg" for s in layouts for v in (1, 2, 3)]
    existing += [HERE / 'pdf' / f"{s['id']}-{v}.pdf" for s in layouts for v in (1, 2, 3)]
    if not args.replace and any(p.exists() for p in existing):
        parser.error('refusing to overwrite frozen files; use --replace for a new freeze')
    paths = [author(s, v) for s in layouts for v in (1, 2, 3)]
    with tempfile.TemporaryDirectory(prefix='phase072-lo-') as tmp:
        env = os.environ.copy()
        env['XDG_CACHE_HOME'] = tmp
        subprocess.run(['soffice', f'-env:UserInstallation={Path(tmp).as_uri()}/profile', '--headless', '--convert-to', 'pdf', '--outdir', str(HERE / 'pdf'), *map(str, paths)], env=env, check=True)
    docs = [measure(s, v) for s in layouts for v in (1, 2, 3)]
    if args.family:
        dump(HERE / 'pilot.json', {'documents': docs})
        return
    groups = {'train': [s['id'] for s in layouts[:3]], 'validation': [layouts[3]['id']], 'heldout': [s['id'] for s in layouts[4:]]}
    for split, families in groups.items():
        dump(HERE / f'{split}.json', {'split':split, 'families':families, 'documents':[d for d in docs if d['family'] in families]})
    aggregate = {'version': '07.2', 'splits': {}}
    for split in groups:
        members = []
        for corpus in ('phase071', 'phase072'):
            manifest = PROJECT / 'fixtures' / corpus / f'{split}.json'
            data = json.loads(manifest.read_text(encoding='utf-8'))
            members.append({'manifest': f'../{corpus}/{split}.json', 'sha256': sha(manifest), 'families':data['families'], 'documents':[{'id':d['id'], 'pdf':f"../{corpus}/{d['pdf']}", 'sha256':d['sha256']} for d in data['documents']]})
        aggregate['splits'][split] = members
    dump(HERE / 'aggregate.json', aggregate)

if __name__ == '__main__':
    main()
