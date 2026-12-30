"""Page-scoped access to the frozen Phase 07.3 observation pipeline."""
from experiments.phase073.run import features, text_candidates

import pdfplumber


def observe_page(path, page_index):
    """Observe one zero-based PDF page, returning the legacy page object.

    Coordinates and dimensions are exactly those returned by the legacy
    pdfplumber observer, including for rotated pages and non-default crop boxes.
    No annotations are accepted or consulted.
    """
    if isinstance(page_index, bool) or not isinstance(page_index, int):
        raise TypeError('page_index must be an integer')
    if page_index < 0:
        raise IndexError('page_index out of range')

    # Legacy word dictionaries include doctop, which accumulates the heights of
    # preceding pages. Load page metadata to preserve it; extract only this page.
    with pdfplumber.open(path) as pdf:
        if page_index >= len(pdf.pages):
            raise IndexError('page_index out of range')
        page = pdf.pages[page_index]
        words = page.extract_words(x_tolerance=3, y_tolerance=3, expand_ligatures=False)
        numbers = [dict(w) for w in words if w['text'].isdecimal()]
        candidates = text_candidates(words)
        items = []
        for number in numbers:
            options = []
            for header in candidates:
                if header['bottom'] > number['top'] + .1 or number['top']-header['bottom'] > page.height*.5:
                    continue
                if abs(number['x0']-header['x0']) > page.width*.3:
                    continue
                options.append({'header': header, 'features': features(number, header, numbers, candidates, page.width, page.height)})
            items.append({'number': number, 'options': options})
        return {'width': page.width, 'height': page.height, 'items': items}
