"""One-off source-led corpus authoring. Never calls an extractor or model."""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
FONT = ROOT / 'fixtures/fonts/Vazirmatn-Regular.ttf'
NS = 'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0" xmlns:svg="urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, obj):
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
        f.write('\n')


def layout(i):
    persian = i % 2 == 0
    values = (['۰۰۷', '۱۲٫۵', '١٬٢٣٤', '۰/۴'] if persian else ['007', '12.5', '1,234', '09/4'])
    values[0] = values[0] + ('۲' if persian and i == 6 else '3' if not persian and i == 7 else '')
    dx, top = (i % 3) * 13, 620 - (i % 4) * 29
    columns = {'value': [240+dx, top+15, 390+dx, top+40],
               'rate': [400+dx, top+15, 560+dx, top+40]}
    specs = [
        ('table_cell', values[0], 275+dx, top-20, 'r1', 'value'),
        ('table_cell', values[1], 445+dx, top-20, 'r1', 'rate'),
        ('table_cell', values[2], 275+dx, top-60, 'r2', 'value'),
        ('table_cell', values[3], 445+dx, top-60, 'r2', 'rate'),
        ('non_table', '۲۰۲۶' if persian else '2026', 45+dx, 735, None, None),
        ('label_fragment', '۱۹' if persian else '19', 96+dx, top-20, 'r1', None),
    ]
    return {'id': f'stress{i+1:02}', 'width': 600 if i < 4 else 612, 'height': 800 if i < 4 else 792, 'renderer': 'ReportLab' if i < 4 else 'LibreOffice Draw',
            'language': 'Persian' if persian else 'English', 'header_cells': columns, 'spans': [
                {'id': f's{i+1:02}-n{j+1}', 'classification': kind, 'text': text, 'x': x, 'baseline': y,
                 'row_id': row, 'column_id': col} for j, (kind, text, x, y, row, col) in enumerate(specs)]}


def author_regions(spec):
    for span in spec['spans']:
        x = span['x']; y = span['baseline']; chars = []
        for c in span['text']:
            width = pdfmetrics.stringWidth(c, 'StressVazir', 12) if spec['renderer'] == 'ReportLab' else 9.0
            frame_width = width if spec['renderer'] == 'ReportLab' else 24
            chars.append({'text': c, 'region': [round(x, 4), y-4, round(x+frame_width, 4), y+14]})
            x += width
        span['characters'] = chars
        span['region'] = [chars[0]['region'][0], y-4, chars[-1]['region'][2], y+14]


def reportlab_pdf(spec, path):
    pdf = canvas.Canvas(str(path), pagesize=(600, 800), invariant=1)
    pdf.setFont('StressVazir', 12)
    dx = spec['spans'][0]['x'] - 275
    top = spec['header_cells']['value'][1] - 15
    pdf.drawString(40+dx, 760, 'Synthetic سجل')
    pdf.drawString(55+dx, top-20, 'ID-')
    pdf.drawString(260+dx, top+22, 'Count')
    pdf.drawString(430+dx, top+22, 'Rate')
    for span in spec['spans']:
        pdf.drawString(span['x'], span['baseline'], span['text'])
    pdf.save()


def odg(spec, path):
    # ODF frames are authored independently as per-character containing regions.
    def cm(pt): return f'{pt*2.54/72:.8f}cm'
    def frame(text, x, bottom, width, height, style='T'):
        y = spec['height']-bottom-height
        return (f'<draw:frame draw:style-name="F" svg:x="{cm(x)}" svg:y="{cm(y)}" '
                f'svg:width="{cm(width)}" svg:height="{cm(height)}"><draw:text-box>'
                f'<text:p text:style-name="{style}">{escape(text)}</text:p></draw:text-box></draw:frame>')
    dx = spec['spans'][0]['x'] - 275
    top = spec['header_cells']['value'][1] - 15
    frames = [frame('Synthetic', 40+dx, 755, 100, 25), frame('ID-', 55+dx, top-24, 40, 18),
              frame('Count', 260+dx, top+16, 70, 18), frame('Rate', 430+dx, top+16, 70, 18)]
    for span in spec['spans']:
        for c in span['characters']:
            x0,y0,x1,y1 = c['region']
            frames.append(frame(c['text'], x0, y0, x1-x0, y1-y0))
    content = f'''<?xml version="1.0" encoding="UTF-8"?><office:document-content {NS} office:version="1.2"><office:automatic-styles><style:style style:name="F" style:family="graphic"><style:graphic-properties draw:fill="none" draw:stroke="none" draw:auto-grow-height="false" draw:auto-grow-width="false" fo:padding="0cm"/></style:style><style:style style:name="T" style:family="paragraph"><style:text-properties fo:font-family="Arial" style:font-family-complex="Arial" fo:font-size="12pt" style:font-size-complex="12pt"/></style:style></office:automatic-styles><office:body><office:drawing><draw:page draw:name="page1" draw:master-page-name="Default">{''.join(frames)}</draw:page></office:drawing></office:body></office:document-content>'''
    styles = f'''<?xml version="1.0" encoding="UTF-8"?><office:document-styles {NS} office:version="1.2"><office:automatic-styles><style:page-layout style:name="P"><style:page-layout-properties fo:page-width="{cm(spec['width'])}" fo:page-height="{cm(spec['height'])}" fo:margin="0cm"/></style:page-layout></office:automatic-styles><office:master-styles><style:master-page style:name="Default" style:page-layout-name="P"/></office:master-styles></office:document-styles>'''
    manifest = '''<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.graphics"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/><manifest:file-entry manifest:full-path="styles.xml" manifest:media-type="text/xml"/></manifest:manifest>'''
    with ZipFile(path, 'x') as out:
        out.writestr('mimetype', 'application/vnd.oasis.opendocument.graphics', compress_type=ZIP_STORED)
        out.writestr('content.xml', content, compress_type=ZIP_DEFLATED)
        out.writestr('styles.xml', styles, compress_type=ZIP_DEFLATED)
        out.writestr('META-INF/manifest.xml', manifest, compress_type=ZIP_DEFLATED)


def main():
    if (HERE / 'manifest.json').exists() or any((HERE / 'pdf').iterdir()) or any((HERE / 'source').iterdir()):
        raise FileExistsError('refusing to regenerate frozen corpus')
    pdfmetrics.registerFont(TTFont('StressVazir', str(FONT)))
    specs = [layout(i) for i in range(8)]
    for spec in specs: author_regions(spec)
    # Write all authored identities and regions before rendering PDF source bytes.
    dump(HERE / 'source/layouts.json', specs)
    for spec in specs:
        if spec['renderer'] == 'ReportLab':
            reportlab_pdf(spec, HERE / 'pdf' / (spec['id'] + '.pdf'))
        else:
            odg(spec, HERE / 'source' / (spec['id'] + '.odg'))
    with tempfile.TemporaryDirectory() as tmp:
        sources = sorted((HERE / 'source').glob('*.odg'))
        subprocess.run(['soffice', '-env:UserInstallation=' + (Path(tmp) / 'profile').as_uri(), '--headless',
                        '--convert-to', 'pdf', '--outdir', str(HERE / 'pdf'), *map(str, sources)], check=True)
    files = sorted((HERE / 'source').iterdir()) + sorted((HERE / 'pdf').iterdir())
    locked = [ROOT / 'experiments/phase084/characters.py', ROOT / 'experiments/phase083/diagnostics.py',
              ROOT / 'experiments/phase082/scoring.py', ROOT / 'docs/phase084a-protocol.md',
              ROOT / 'tests/test_phase084_characters.py', FONT, Path(__file__)]
    manifest = {'status': 'LOCKED SYNTHETIC STRESS CORPUS; NO EXTRACTION BENCHMARK',
                'pages': 8, 'numeric_spans': sum(len(s['spans']) for s in specs),
                'class_counts': {'table_cell': 32, 'non_table': 8, 'label_fragment': 8},
                'renderers': ['ReportLab', 'LibreOffice Draw'], 'languages': ['Persian', 'English'],
                'layout': 'fixtures/phase084/source/layouts.json',
                'files_sha256': {str(p.relative_to(ROOT)): sha(p) for p in files + locked}}
    dump(HERE / 'manifest.json', manifest)
    print('Locked', manifest['pages'], 'pages and', manifest['numeric_spans'], 'spans')


if __name__ == '__main__': main()
