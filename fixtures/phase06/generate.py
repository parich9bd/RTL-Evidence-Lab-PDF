"""Author synthetic HTML and render with LibreOffice Writer/Web. Never runs an extractor."""
from pathlib import Path
import subprocess
import pypdfium2 as pdfium

HERE = Path(__file__).resolve().parent
PAGES = [
 ('invoice-north', 'فاکتور فروش / Invoice North', 'Invoice N-104 | 2026-03-15', ['کد', 'تعداد', 'Price', 'مبلغ'], [['00012','۱۲','12','12'],['00013','۲۵','25','50'],['00014','۳۰','30','90']], 90),
 ('invoice-east', 'صورتحساب / Invoice East', 'Invoice E-207 | 2026-04-04', ['شناسه', 'Qty', 'نرخ', 'Total'], [['00301','4','۴','16'],['00302','8','۸','64'],['00303','12','۱۲','144']], 85),
 ('inventory-parts', 'موجودی انبار / Parts inventory', 'Warehouse A | 2026-05-12', ['کد', 'Stock', 'شمارش', 'Reserved'], [['00021','7','۷','7'],['00022','10','۱۰','10'],['00023','11','۱۱','11']], 95),
 ('inventory-depot', 'فهرست کالا / Depot stock', 'Depot B | 2026-06-20', ['شناسه', 'موجودی', 'Count', 'سفارش'], [['00031','۱۲','12','۱۲'],['00032','۲۰','20','۲۱'],['00033','۲۲','22','۲۳']], 80),
 ('invoice-service', 'صورت حساب خدمات / Service invoice', 'Invoice S-309 | 2026-07-07', ['کد', 'Hours', 'نرخ', 'Total'], [['00401','5','۵','25'],['00402','6','۶','36'],['00403','7','۷','49']], 88),
 ('inventory-close', 'گزارش انبار / Inventory close', 'Depot C | 2026-08-08', ['کد', 'Qty', 'Count', 'مبلغ'], [['00501','8','8','۸'],['00502','15','15','۱۵'],['00503','20','20','۲۰']], 92),
]


def main():
    source = HERE / 'source'; pdfdir = HERE / 'pdf'
    source.mkdir(exist_ok=True); pdfdir.mkdir(exist_ok=True)
    htmls = []
    for name, title, meta, headers, rows, width in PAGES:
        table = '<tr>' + ''.join(f'<th>{v}</th>' for v in headers) + '</tr>'
        table += ''.join('<tr>' + ''.join(f'<td>{v}</td>' for v in row) + '</tr>' for row in rows)
        html = f'''<!doctype html><html><head><meta charset="utf-8"><style>@page {{size:A4; margin:18mm}} body,table {{font-family:DejaVu Sans; font-size:12pt}} h1 {{font-size:16pt}}</style></head><body><h1>{title}</h1><p>{meta}</p><table border="1" width="{width}%" cellpadding="8">{table}</table></body></html>'''
        path = source / f'{name}.html'; path.write_text(html, encoding='utf-8'); htmls.append(str(path))
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', str(pdfdir), *htmls], check=True)
    # Rasterise a synthetic page, then embed it in a different Writer/Web page with a selectable caption.
    pdf = pdfium.PdfDocument(pdfdir / 'inventory-parts.pdf')
    image = source / 'synthetic-scan.png'; scan = pdf[0].render(scale=1.2).to_pil(); scan.thumbnail((380, 540)); scan.save(image); pdf.close()
    mixed = source / 'mixed-scan.html'
    mixed.write_text('<!doctype html><html><head><meta charset="utf-8"></head><body><p>Scanned inventory attachment / پیوست اسکن</p><img src="synthetic-scan.png" width="300"></body></html>', encoding='utf-8')
    subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', str(pdfdir), str(mixed)], check=True)


if __name__ == '__main__':
    main()
