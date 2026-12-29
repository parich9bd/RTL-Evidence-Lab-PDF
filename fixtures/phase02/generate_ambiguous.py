"""An isolated challenge with a header exactly between two value tracks."""
from pathlib import Path
from reportlab.pdfgen.canvas import Canvas

path = Path(__file__).with_name('ambiguous.pdf')
pdf = Canvas(str(path), pagesize=(300, 180), invariant=1)
pdf.setFont('Helvetica', 14)
pdf.drawCentredString(150, 145, 'Code')
for row, values in enumerate((('0012', '0034'), ('0056', '0078'), ('0090', '0011'))):
    pdf.drawCentredString(100, 110 - row * 30, values[0])
    pdf.drawCentredString(200, 110 - row * 30, values[1])
pdf.save()
