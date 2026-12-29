"""Experimental table discovery for digital pages; independent of the MVP extractor."""
import unicodedata
from statistics import median

import pdfplumber
from src.extract import Cell


def numeric(text):
    """Keep the original token unchanged; reject strings containing letters."""
    return bool(text) and any(ch.isdecimal() for ch in text) and all(ch.isdecimal() or ch in '.,٫٬+-−' for ch in text)


def header_text(word):
    text = word['text']
    if text.isascii() and text.isalpha():
        return text
    if not text or not all(unicodedata.bidirectional(c) in ('AL', 'R', 'NSM') for c in text):
        return None
    # PDF words are in visual x order; for RTL recover reading order by glyph position.
    chars = word.get('chars')
    if chars:
        text = ''.join(c['text'] for c in sorted(chars, key=lambda c: -c['x0']))
    return unicodedata.normalize('NFKC', text)


def rows_of(words):
    rows = []
    for word in sorted(words, key=lambda w: (w['top'], w['x0'])):
        if rows and abs(word['top'] - rows[-1][0]['top']) <= 4:
            rows[-1].append(word)
        else:
            rows.append([word])
    return [sorted(row, key=lambda w: w['x0']) for row in rows]


def compatible(left, right):
    # Repeated horizontal tracks must be close and one-to-one; no fixed page coordinates.
    used = set()
    for word in right:
        choices = sorted((abs(word['x0'] - other['x0']), i) for i, other in enumerate(left) if i not in used)
        if choices and choices[0][0] <= 25:
            used.add(choices[0][1])
    return len(used) >= 2


def extract_page(page):
    if page.images:
        return []
    rows = rows_of(page.extract_words(return_chars=True, expand_ligatures=False))
    numeric_rows = [(i, [word for word in row if numeric(word['text'])]) for i, row in enumerate(rows)]
    numeric_rows = [(i, row) for i, row in numeric_rows if len(row) >= 2]
    groups = []
    for index, row in numeric_rows:
        if groups and row[0]['top'] - groups[-1][-1][1][0]['top'] <= 60 and compatible(groups[-1][-1][1], row):
            groups[-1].append((index, row))
        else:
            groups.append([(index, row)])
    candidates = [group for group in groups if len(group) >= 2]
    if not candidates:
        return []
    group = max(candidates, key=lambda g: (len(g), sum(len(row) for _, row in g)))
    reference = group[0][1]
    tracks = [[] for _ in reference]
    for row_index, row in group:
        assigned = {}
        for word in row:
            distances = sorted((abs(word['x0'] - anchor['x0']), i) for i, anchor in enumerate(reference))
            if distances[0][0] > 25 or (len(distances) > 1 and distances[1][0] - distances[0][0] < 8):
                continue
            assigned.setdefault(distances[0][1], []).append(word)
        for col, words in assigned.items():
            if len(words) == 1:
                tracks[col].append((row_index, words[0]))
    anchors = [median(w['x0'] for _, w in track) if len(track) >= 2 else None for track in tracks]
    first_index, first_row = group[0]
    headers = []
    for row in reversed(rows[:first_index]):
        if first_row[0]['top'] - max(word['bottom'] for word in row) > 55:
            break
        if sum(header_text(word) is not None for word in row) >= 2:
            headers = row
            break
    labels = [[] for _ in tracks]
    ambiguous = set()
    for word in headers:
        label = header_text(word)
        if label is None:
            continue
        distances = sorted((abs(word['x0'] - anchor), i) for i, anchor in enumerate(anchors) if anchor is not None)
        if not distances or distances[0][0] > 40:
            continue
        if len(distances) > 1 and distances[1][0] - distances[0][0] < 8:
            ambiguous.update(i for _, i in distances[:2])
            continue
        labels[distances[0][1]].append(label)
    results = []
    for col, track in enumerate(tracks):
        header = labels[col][0] if len(labels[col]) == 1 and col not in ambiguous and len(track) >= 2 else None
        for _, word in track:
            box = tuple(word[k] for k in ('x0', 'top', 'x1', 'bottom'))
            results.append(Cell(page.page_number, box, word['text'], header, 'assigned' if header else 'abstain'))
    return sorted(results, key=lambda cell: (cell.bbox[1], cell.bbox[0]))


def extract(path):
    with pdfplumber.open(path) as pdf:
        return [cell for page in pdf.pages if not page.images for cell in extract_page(page)]
