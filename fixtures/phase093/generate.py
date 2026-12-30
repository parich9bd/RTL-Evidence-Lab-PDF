"""Create the public synthetic release demo; no real records are represented."""
from pathlib import Path
from reportlab.pdfgen import canvas

HERE = Path(__file__).resolve().parent
pdf = canvas.Canvas(str(HERE / 'demo.pdf'), pagesize=(420, 250), invariant=1, pageCompression=0)
for title, a, b in [('Synthetic demo - page 1', '0012', '0034'), ('Synthetic demo - page 2', '0025', '0046')]:
    pdf.setFont('Helvetica-Bold', 15)
    pdf.drawString(35, 210, title)
    pdf.setFont('Helvetica-Bold', 13)
    pdf.drawString(55, 155, 'Count A')
    pdf.drawString(230, 155, 'Count B')
    pdf.setFont('Helvetica', 14)
    pdf.drawString(55, 110, a)
    pdf.drawString(230, 110, b)
    pdf.showPage()
pdf.save()
