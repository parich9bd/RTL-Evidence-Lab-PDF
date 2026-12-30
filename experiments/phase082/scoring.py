"""Pure Phase 08.2 region matching and association scoring.

See docs/phase082-scoring.md for the input contract and fixed rules.
"""
import math
import unicodedata
from collections import Counter


def _box(box):
    if not isinstance(box, (tuple, list)) or len(box) != 4:
        raise ValueError('rectangle must have four coordinates')
    if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) for v in box):
        raise ValueError('rectangle coordinates must be finite numbers')
    x0, y0, x1, y1 = box
    if x0 >= x1 or y0 >= y1:
        raise ValueError('rectangle must have positive area')
    return tuple(box)


def _inside(box, bounds):
    return bounds[0] <= box[0] < box[2] <= bounds[2] and bounds[1] <= box[1] < box[3] <= bounds[3]


def _area(box):
    return (box[2] - box[0]) * (box[3] - box[1])


def _intersection(a, b):
    return max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))


def _eligible(pred, truth):
    cx, cy = (pred[0] + pred[2]) / 2, (pred[1] + pred[3]) / 2
    overlap = _intersection(pred, truth)
    return (truth[0] <= cx <= truth[2] and truth[1] <= cy <= truth[3]
            and overlap >= .5 * _area(pred) and overlap >= .5 * _area(truth))


def normalize_digits(text):
    if not isinstance(text, str) or not text:
        raise ValueError('token must be a non-empty string')
    return ''.join(str(unicodedata.decimal(c)) if c.isdecimal() else c for c in text)


def to_pdf_region(word, *, media_box, crop_box, rotation, page_size):
    """Convert pdfplumber x0/top/x1/bottom to unrotated PDF coordinates."""
    media, crop = _box(media_box), _box(crop_box)
    if media[:2] != (0, 0) or not _inside(crop, media):
        raise ValueError('unsupported media origin or crop box')
    if isinstance(rotation, bool) or rotation not in (0, 90, 180, 270):
        raise ValueError('unsupported rotation')
    w, h = media[2:]
    expected = (w, h) if rotation in (0, 180) else (h, w)
    if not isinstance(page_size, (list, tuple)) or tuple(page_size) != expected:
        raise ValueError('page size does not match media box and rotation')
    try:
        display = _box([word['x0'], word['top'], word['x1'], word['bottom']])
    except (KeyError, TypeError) as exc:
        raise ValueError('missing pdfplumber rectangle') from exc
    if not _inside(display, (0, 0, *expected)):
        raise ValueError('rectangle outside page')
    def inverse(x, y):
        return {0: (x, h-y), 90: (y, x), 180: (w-x, y), 270: (w-y, h-x)}[rotation]
    corners = [inverse(x, y) for x in (display[0], display[2]) for y in (display[1], display[3])]
    result = (min(p[0] for p in corners), min(p[1] for p in corners),
              max(p[0] for p in corners), max(p[1] for p in corners))
    if not _inside(result, crop):
        raise ValueError('rectangle outside crop box')
    return result


def _key(record):
    source, page = record['source_hash'], record['page_index']
    if not isinstance(source, str) or not source or isinstance(page, bool) or not isinstance(page, int) or page < 0:
        raise ValueError('invalid source or page')
    return source, page


def match_regions(annotations, predictions, bounds):
    """Return index pairs and explicit unresolved prediction/annotation statuses."""
    bounds = _box(bounds)
    truth = []
    for a in annotations:
        box = _box(a['region'])
        if not _inside(box, bounds):
            raise ValueError('annotation outside page')
        truth.append((_key(a), normalize_digits(a['text']), box))
    pred, statuses = {}, {}
    for i, p in enumerate(predictions):
        try:
            box = _box(p['region'])
            if not _inside(box, bounds):
                raise ValueError('prediction outside page')
            pred[i] = (_key(p), normalize_digits(p['text']), box)
        except (ValueError, KeyError, TypeError):
            statuses[i] = 'invalid'
    edges = {i: [j for j, (key, text, box) in enumerate(truth)
                 if key == p[0] and text == p[1] and _eligible(p[2], box)] for i, p in pred.items()}
    reverse = {j: [i for i in edges if j in edges[i]] for j in range(len(truth))}
    partials = {i: [j for j, t in enumerate(truth)
                    if t[0] == p[0] and _intersection(t[2], p[2]) > 0
                    and t[1] != p[1] and (t[1] in p[1] or p[1] in t[1])]
                for i, p in pred.items()}
    pairs = []
    for i, candidates in edges.items():
        if (len(candidates) == 1 and len(reverse[candidates[0]]) == 1
                and not any(candidates[0] in js for js in partials.values())):
            pairs.append((i, candidates[0]))
            statuses[i] = 'matched'
        elif candidates:
            statuses[i] = 'ambiguous'
        else:
            # Surface overlapping partial token identities as unresolved split/merge.
            statuses[i] = 'split_or_merged' if partials[i] else 'unmatched'
    matched_truth = {j for _, j in pairs}
    annotation_status = {j: ('matched' if j in matched_truth else 'ambiguous' if reverse[j] or any(j in js for js in partials.values()) else 'unmatched') for j in range(len(truth))}
    return {'pairs': pairs, 'prediction_status': statuses, 'annotation_status': annotation_status}


def score(annotations, predictions, headers, bounds):
    """Score explicit header assignments; preserve token and header identities."""
    bounds = _box(bounds)
    header_boxes = {}
    for identity, region in headers.items():
        b = _box(region)
        if not _inside(b, bounds):
            raise ValueError('header outside page')
        header_boxes[identity] = b
    for a in annotations:
        if a['classification'] not in ('table_cell', 'non_table', 'label_fragment'):
            raise ValueError('unknown annotation classification')
        if a['classification'] == 'table_cell':
            if not all(a.get(k) for k in ('table_id', 'row_id', 'column_id')) or (a['table_id'], a['column_id']) not in header_boxes:
                raise ValueError('missing table identity or header')
    matches = match_regions(annotations, predictions, bounds)
    paired = dict(matches['pairs'])
    counts = Counter()
    details = []
    for i, p in enumerate(predictions):
        status = matches['prediction_status'][i]
        assigned = p.get('header_region') is not None
        header = None
        header_status = 'abstained'
        if assigned:
            try:
                header = _box(p['header_region'])
                if not _inside(header, bounds):
                    raise ValueError('header outside page')
                eligible = [identity for identity, region in header_boxes.items() if _eligible(header, region)]
                header_status = 'matched' if len(eligible) == 1 else 'ambiguous' if eligible else 'unmatched'
            except (ValueError, TypeError):
                eligible = []
                header_status = 'invalid'
        counts['predictions_' + status] += 1
        if status != 'matched':
            if assigned:
                counts['fp'] += 1
            outcome = status
        else:
            a = annotations[paired[i]]
            category = a['classification']
            if category == 'label_fragment':
                counts['fragment_matched'] += 1
                counts['fragment_assigned' if assigned else 'fragment_abstained'] += 1
                outcome = 'label_fragment'
            elif category == 'non_table':
                if assigned:
                    counts['fp'] += 1
                outcome = 'non_table_assignment' if assigned else 'non_table_abstention'
            elif assigned and header_status == 'matched' and eligible[0] == (a['table_id'], a['column_id']):
                counts['tp'] += 1
                outcome = 'correct'
            else:
                counts['fn'] += 1
                if assigned:
                    counts['fp'] += 1
                outcome = 'wrong_assignment' if assigned else 'abstention'
        details.append({'prediction_index': i, 'annotation_index': paired.get(i), 'outcome': outcome,
                        'header_status': header_status})
    matched = set(paired.values())
    for j, a in enumerate(annotations):
        if j not in matched:
            if a['classification'] == 'table_cell':
                counts['fn'] += 1
            elif a['classification'] == 'label_fragment':
                counts['fragment_missing'] += 1
    tp, fp, fn = counts['tp'], counts['fp'], counts['fn']
    return {'counts': {'tp': tp, 'fp': fp, 'fn': fn, **dict(counts)},
            'denominators': {'annotations': len(annotations), 'table_cells': sum(a['classification'] == 'table_cell' for a in annotations),
                             'non_table': sum(a['classification'] == 'non_table' for a in annotations),
                             'label_fragments': sum(a['classification'] == 'label_fragment' for a in annotations),
                             'predictions': len(predictions), 'matched_annotations': len(matched)},
            'metrics': {'precision': tp / (tp + fp) if tp + fp else None,
                        'recall': tp / (tp + fn) if tp + fn else None,
                        'annotation_coverage': len(matched) / len(annotations) if annotations else None},
            'matching': matches, 'details': details}
