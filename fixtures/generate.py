"""Render frozen logical records into deterministic, selectable text."""
import json
from itertools import accumulate
from pathlib import Path

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).parent


def render(name, plan, rows, index):
    pdf = Canvas(str(ROOT / "pdf" / f"{name}-{index}.pdf"),
                 pagesize=(540, 200), invariant=1)
    pdf.setTitle(f"Synthetic table / {name} {index}")
    edges = list(accumulate(plan["widths"], initial=20))
    pdf.setFillColorRGB(.08, .20, .30)
    pdf.rect(20, 140, 500, 40, stroke=0, fill=1)
    pdf.setFillColorRGB(.93, .97, .98)
    pdf.rect(20, 60, 500, 40, stroke=0, fill=1)
    pdf.setStrokeColorRGB(.67, .76, .80)
    pdf.setLineWidth(.6)
    if plan["ruled"]:
        for x in edges:
            pdf.line(x, 20, x, 180)
        for y in range(20, 181, 40):
            pdf.line(20, y, 520, y)
    pdf.setFont("Body", 15)
    for r, row in enumerate([plan["headers"], *rows]):
        pdf.setFillColorRGB(*((.08, .20, .30) if r else (1, 1, 1)))
        for c, value in enumerate(row):
            if value is None:
                continue
            text = get_display(arabic_reshaper.reshape(value))
            left, right = edges[c:c+2]
            width = pdf.stringWidth(text, "Body", 15)
            assert width < right - left - 20
            positions = [(left + right - width) / 2, left + 12, right - width - 12]
            pdf.drawString(positions[(index + c) % 3], 155 - r * 40, text)
    pdf.save()


if __name__ == "__main__":
    pdfmetrics.registerFont(TTFont("Body", str(ROOT / "fonts/Vazirmatn-Regular.ttf")))
    (ROOT / "pdf").mkdir(exist_ok=True)
    for template, spec in json.loads((ROOT / "truth.json").read_text()).items():
        for number, case in enumerate(spec["cases"], 1):
            render(template, spec, case, number)
