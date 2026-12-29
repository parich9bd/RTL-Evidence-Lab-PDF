"""Local OCR adapter. Boxes use top-left PDF points and page_index is zero-based."""
import csv
import io
import json
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path

import pdfplumber
import pypdfium2 as pdfium
from src.extract import extract_page


@dataclass(frozen=True)
class OCRCell:
    page_index: int
    bbox: tuple[float, float, float, float]
    text: str
    header: str | None
    confidence: float
    status: str


def pixel_box(box, image_size, page_size):
    width, height = image_size
    pw, ph = page_size
    x, y, w, h = box
    if width <= 0 or height <= 0 or min(x, y, w, h) < 0 or x+w > width or y+h > height:
        raise ValueError('invalid pixel box')
    return (x*pw/width, y*ph/height, (x+w)*pw/width, (y+h)*ph/height)


def check_engine():
    exe = shutil.which('tesseract')
    if not exe:
        raise RuntimeError('Tesseract executable is unavailable')
    result = subprocess.run([exe, '--list-langs'], capture_output=True, text=True, check=True)
    if not {'fas', 'eng'}.issubset(set(result.stdout.splitlines())):
        raise RuntimeError('Tesseract language data fas and eng are required')
    return exe


def associate(words):
    """Use repeated overlapping value tracks; uncertain header matches abstain."""
    lines = defaultdict(list)
    for word in words:
        lines[word['line']].append(word)
    ordered = sorted(lines.values(), key=lambda row: min(w['bbox'][1] for w in row))
    if len(ordered) < 2:
        return []
    headers, rows = ordered[0], ordered[1:]
    tokens = [(r, w) for r, row in enumerate(rows) for w in row]
    parent = list(range(len(tokens)))
    def root(i):
        while i != parent[i]:
            i = parent[i]
        return i
    for i, (row, word) in enumerate(tokens):
        for j in range(i):
            other_row, other = tokens[j]
            if row != other_row and min(word['bbox'][2], other['bbox'][2]) > max(word['bbox'][0], other['bbox'][0]):
                parent[root(i)] = root(j)
    clusters = defaultdict(list)
    for i, item in enumerate(tokens):
        clusters[root(i)].append(item)
    columns = [items for items in clusters.values() if len({r for r, _ in items}) >= 2 and len({r for r, _ in items}) == len(items)]
    candidates = defaultdict(list)
    ambiguous = set()
    for header in headers:
        centre = (header['bbox'][0]+header['bbox'][2])/2
        distances = sorted((max(min(w['bbox'][0] for _, w in col)-centre, 0,
                                centre-max(w['bbox'][2] for _, w in col)), i)
                           for i, col in enumerate(columns))
        if distances and (len(distances) == 1 or distances[1][0]-distances[0][0] >= 15) and distances[0][0] <= 45:
            candidates[distances[0][1]].append(header)
        elif distances:
            ambiguous.update(i for _, i in distances[:2])
    assigned = {}
    for i, col in enumerate(columns):
        group = candidates[i]
        # OCR text is kept as returned, without bidi correction or numeric repair.
        header = group[0]['text'] if i not in ambiguous and len(group) == 1 else None
        for _, word in col:
            assigned[id(word)] = header
    return [(word, assigned.get(id(word))) for _, word in tokens]


def ocr_page(page, page_index, exe, dpi):
    if page.get_rotation() != 0 or page.get_cropbox() != (0, 0, *page.get_size()):
        raise ValueError('rotated or cropped OCR pages are not supported')
    image = page.render(scale=dpi/72).to_pil().convert('RGB')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'page.png'
        image.save(path)
        result = subprocess.run([exe, str(path), 'stdout', '-l', 'fas+eng', '--psm', '6', '-c', 'tessedit_create_tsv=1'],
                                capture_output=True, text=True, check=True)
    words = []
    for record in csv.DictReader(io.StringIO(result.stdout), delimiter='\t'):
        text = record['text']
        if not text.strip():
            continue
        confidence = float(record['conf'])
        box = tuple(int(record[k]) for k in ('left','top','width','height'))
        words.append(dict(text=text, confidence=confidence,
                          bbox=pixel_box(box, image.size, page.get_size()),
                          line=tuple(record[k] for k in ('block_num','par_num','line_num'))))
    return [OCRCell(page_index, word['bbox'], word['text'], header,
                    word['confidence'], 'review' if header else 'abstain')
            for word, header in associate(words)]


def extract_document(path, dpi=200):
    """Route pages containing real text through existing geometry_v2."""
    output = []
    with pdfplumber.open(path) as source:
        pdf = pdfium.PdfDocument(path)
        try:
            for index, page in enumerate(source.pages):
                if page.chars:
                    output.extend(dict(source='text', page_index=index, bbox=cell.bbox, text=cell.value,
                                       header=cell.header, confidence=None, status=cell.status)
                                  for cell in extract_page(page, 'geometry_v2'))
                else:
                    exe = check_engine()
                    output.extend(dict(source='ocr', **asdict(cell)) for cell in ocr_page(pdf[index], index, exe, dpi))
        finally:
            pdf.close()
    return output


if __name__ == '__main__':
    print(json.dumps(extract_document(sys.argv[1]), ensure_ascii=False, indent=2))
