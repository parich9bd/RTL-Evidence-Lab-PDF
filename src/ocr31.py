"""Phase 03.1 candidates; values and word boxes come directly from Tesseract TSV."""
import csv
import io
import subprocess
import tempfile
from pathlib import Path
from dataclasses import asdict
import pdfplumber
import pypdfium2 as pdfium
from PIL import ImageOps
from src.ocr import OCRCell, associate, check_engine, pixel_box
from src.extract import extract_page


def spatial_lines(words):
    """Group by vertical overlap instead of trusting OCR paragraph boundaries."""
    lines = []
    for word in sorted(words, key=lambda w: (w['bbox'][1], w['bbox'][0])):
        top, bottom = word['bbox'][1], word['bbox'][3]
        candidates = [(max(0, min(bottom, max(w['bbox'][3] for w in line)) -
                           max(top, min(w['bbox'][1] for w in line))), i)
                      for i, line in enumerate(lines)]
        overlap, index = max(candidates, default=(0, -1))
        if overlap >= (bottom-top)*0.45:
            lines[index].append(word)
        else:
            lines.append([word])
    for i, line in enumerate(lines):
        for word in line:
            word['line'] = (i,)
    return words


def recognize(page, index, exe, strategy, dpi=200):
    if page.get_rotation() != 0 or page.get_cropbox() != (0, 0, *page.get_size()):
        raise ValueError('rotated or cropped OCR pages are not supported')
    image = page.render(scale=dpi/72).to_pil().convert('RGB')
    if strategy == 'threshold':
        image = ImageOps.grayscale(image).point(lambda pixel: 255 if pixel >= 190 else 0)
    psm = '11' if strategy == 'sparse' else '6'
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'page.png'
        image.save(path)
        result = subprocess.run([exe, str(path), 'stdout', '-l', 'fas+eng', '--psm', psm,
                                 '-c', 'tessedit_create_tsv=1'], capture_output=True, text=True, check=True)
    words = []
    for record in csv.DictReader(io.StringIO(result.stdout), delimiter='\t'):
        if not record['text'].strip():
            continue
        box = tuple(int(record[k]) for k in ('left', 'top', 'width', 'height'))
        words.append(dict(text=record['text'], confidence=float(record['conf']),
                          bbox=pixel_box(box, image.size, page.get_size()),
                          line=tuple(record[k] for k in ('block_num', 'par_num', 'line_num'))))
    spatial_lines(words)
    return [OCRCell(index, word['bbox'], word['text'], header, word['confidence'],
                    'review' if header else 'abstain') for word, header in associate(words)]


def extract_document(path, strategy='sparse', dpi=200):
    if strategy not in ('spatial', 'threshold', 'sparse'):
        raise ValueError(strategy)
    result = []
    with pdfplumber.open(path) as source:
        pdf = pdfium.PdfDocument(path)
        try:
            for i, page in enumerate(source.pages):
                if page.chars:
                    for cell in extract_page(page, 'geometry_v2'):
                        result.append(dict(source='text', page_index=i, bbox=cell.bbox,
                                           text=cell.value, header=cell.header,
                                           confidence=None, status=cell.status))
                else:
                    result.extend(dict(source='ocr', **asdict(cell))
                                  for cell in recognize(pdf[i], i, check_engine(), strategy, dpi))
        finally:
            pdf.close()
    return result
