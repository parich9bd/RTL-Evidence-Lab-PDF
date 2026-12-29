"""Fresh synthetic stock/invoice documents, authored as ODF XML and rendered by Writer."""
from pathlib import Path
import subprocess
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

HERE = Path(__file__).resolve().parent
# Independent text and numbers; widths, alignments, row counts and borders vary.
PAGES = [
 {'name':'clinic-stock','title':'برگه کالا / Clinic stock','meta':'Location: Ward Seven', 'headers':['شناسه','Stock','مقدار'], 'rows':[['09001','4','۴'],['09002','6','۶'],['09003','9','۹']], 'widths':[4,5,4], 'align':'start', 'border':True},
 {'name':'market-order','title':'سفارش بازار / Market order','meta':'Reference: West counter', 'headers':['کد','Count','نرخ','Total'], 'rows':[['00671','۳','12','36'],['00672','۵','15','75'],['00673','۷','20','140'],['00674','۹','30','270']], 'widths':[3,3,3,4], 'align':'end', 'border':False},
 {'name':'depot-close','title':'انبار مرکزی / Depot closing','meta':'Prepared for review', 'headers':['کد','Qty','Count','قیمت','جمع'], 'rows':[['00701','11','11','۱۱','121'],['00702','12','12','۱۲','144']], 'widths':[3,2.7,2.7,2.8,3], 'align':'center', 'border':True},
 {'name':'supply-receipt','title':'رسید تحویل / Supply receipt','meta':'Reference: South desk', 'headers':['شماره','Units','مبلغ'], 'rows':[['00450','۱۷','17'],['00451','۲۱','21'],['00452','۲۴','24'],['00453','۲۸','28']], 'widths':[5,4,4], 'align':'end', 'border':True},
]
NS = 'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" xmlns:style="urn:oasis:names:tc:opendocument:xmlns:style:1.0" xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" xmlns:fo="urn:oasis:names:tc:opendocument:xmlns:xsl-fo-compatible:1.0"'


def author(spec):
    styles = ['<style:style style:name="Title" style:family="paragraph"><style:text-properties fo:font-size="16pt" fo:font-weight="bold"/></style:style>',
              f'<style:style style:name="CellText" style:family="paragraph"><style:paragraph-properties fo:text-align="{spec["align"]}"/><style:text-properties fo:font-family="DejaVu Sans" fo:font-size="11pt"/></style:style>',
              f'<style:style style:name="Cell" style:family="table-cell"><style:table-cell-properties fo:padding="0.16cm" fo:border="{"0.6pt solid #222222" if spec["border"] else "none"}"/></style:style>']
    for i, width in enumerate(spec['widths']):
        styles.append(f'<style:style style:name="C{i}" style:family="table-column"><style:table-column-properties style:column-width="{width}cm"/></style:style>')
    columns = ''.join(f'<table:table-column table:style-name="C{i}"/>' for i in range(len(spec['widths'])))
    rows = ''
    for row in [spec['headers'], *spec['rows']]:
        rows += '<table:table-row>' + ''.join(f'<table:table-cell table:style-name="Cell" office:value-type="string"><text:p text:style-name="CellText">{escape(text)}</text:p></table:table-cell>' for text in row) + '</table:table-row>'
    content = f'''<?xml version="1.0" encoding="UTF-8"?><office:document-content {NS} office:version="1.2"><office:automatic-styles>{''.join(styles)}</office:automatic-styles><office:body><office:text><text:p text:style-name="Title">{escape(spec['title'])}</text:p><text:p>{escape(spec['meta'])}</text:p><text:p>Verified stock record</text:p><table:table table:name="Entries">{columns}{rows}</table:table><text:p>End of record</text:p></office:text></office:body></office:document-content>'''
    manifest = '''<?xml version="1.0" encoding="UTF-8"?><manifest:manifest xmlns:manifest="urn:oasis:names:tc:opendocument:xmlns:manifest:1.0" manifest:version="1.2"><manifest:file-entry manifest:full-path="/" manifest:media-type="application/vnd.oasis.opendocument.text"/><manifest:file-entry manifest:full-path="content.xml" manifest:media-type="text/xml"/></manifest:manifest>'''
    path = HERE / 'source' / (spec['name'] + '.odt')
    with ZipFile(path, 'w') as archive:
        archive.writestr('mimetype', 'application/vnd.oasis.opendocument.text', compress_type=ZIP_STORED)
        archive.writestr('content.xml', content, compress_type=ZIP_DEFLATED)
        archive.writestr('META-INF/manifest.xml', manifest, compress_type=ZIP_DEFLATED)
    return path


def main():
    paths = [str(author(spec)) for spec in PAGES]
    subprocess.run(['soffice','--headless','--convert-to','pdf','--outdir',str(HERE / 'pdf'), *paths], check=True)

if __name__ == '__main__':
    main()
