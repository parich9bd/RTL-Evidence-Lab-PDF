"""Render frozen Phase 02 records with independent column geometry."""
import json
from itertools import accumulate
from pathlib import Path
import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
pdfmetrics.registerFont(TTFont('Body', str(ROOT.parent / 'fonts/Vazirmatn-Regular.ttf')))
for name, spec in json.loads((ROOT / 'truth.json').read_text()).items():
    edges = list(accumulate(spec['widths'], initial=20))
    for number, rows in enumerate(spec['cases'], 1):
        pdf = Canvas(str(ROOT / 'pdf' / f'{name}-{number}.pdf'), pagesize=(540, 200), invariant=1)
        pdf.setFont('Body', 15)
        for r, row in enumerate([spec['headers'], *rows]):
            for c, value in enumerate(row):
                if value is None:
                    continue
                text = get_display(arabic_reshaper.reshape(value))
                width = pdf.stringWidth(text, 'Body', 15)
                left, right = edges[c:c+2]
                assert width < right - left - 12
                # The last held-out template deliberately puts two neighbouring
                # columns close to their common boundary.
                fraction = spec['align'][c] if r else .5
                x = left + 6 + fraction * (right - left - width - 12)
                pdf.drawString(x, 155 - r * 40, text)
        pdf.save()
