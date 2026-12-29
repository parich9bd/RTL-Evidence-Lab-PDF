"""Create image-only synthetic PDFs from frozen logical records."""
import json
import random
from itertools import accumulate
from pathlib import Path
import arabic_reshaper
from bidi.algorithm import get_display
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parent
for name, spec in json.loads((ROOT / 'truth.json').read_text()).items():
    for i, case in enumerate(spec['cases'], 1):
        scale = case['dpi'] / 72
        edges = list(accumulate(spec['widths'], initial=20))
        image = Image.new('RGB', (round(540*scale), round(200*scale)), 'white')
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype(str(ROOT.parent / 'fonts/Vazirmatn-Regular.ttf'), round(16*scale))
        for r, row in enumerate([spec['headers'], *case['rows']]):
            for c, text in enumerate(row):
                if text is not None:
                    if case.get('ambiguous_header') and r == 0 and c == 1:
                        continue
                    visual = get_display(arabic_reshaper.reshape(text))
                    x = edges[c]+12
                    if case.get('ambiguous_header') and r == 0 and c == 0:
                        x = (edges[0] + edges[1]) / 2 + 65
                    draw.text((x*scale, (25+r*40)*scale), visual, font=font, fill='black')
        if case['quality'] == 'degraded':
            image = image.filter(ImageFilter.GaussianBlur(radius=.35*scale))
            rng = random.Random(f'{name}-{i}')
            draw = ImageDraw.Draw(image)
            for _ in range(500):
                x, y = rng.randrange(image.width), rng.randrange(image.height)
                draw.point((x,y), fill=(200,200,200))
        pdf = Canvas(str(ROOT / 'pdf' / f'{name}-{i}.pdf'), pagesize=(540,200), invariant=1)
        pdf.drawImage(ImageReader(image), 0, 0, width=540, height=200)
        pdf.save()
