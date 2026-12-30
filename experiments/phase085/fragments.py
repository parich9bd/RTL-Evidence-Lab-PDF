"""Conservative, review-only numeric proposals from externally supplied glyphs."""
import re
import unicodedata

from experiments.phase082.scoring import _box, _intersection, normalize_digits, to_pdf_region
from experiments.phase083.diagnostics import SEPARATORS


def _contains(outer, inner):
    return outer[0] <= inner[0] and outer[1] <= inner[1] and inner[2] <= outer[2] and inner[3] <= outer[3]


def _valid_run(text):
    # Python's \d and str.isdecimal both refer to Unicode decimal digits.
    return bool(re.fullmatch(r'\d+(?:[.,٫٬/\-]\d+)*', text))


def extract_fragments(glyphs, *, cells, geometry, source_hash, page_index):
    """Propose runs only from explicitly supported, geometrically plausible links.

    Glyph boxes and cells use pdfplumber top-left display coordinates. Each glyph
    supplies text, box, line_id, direction, order, provenance and join_next.
    join_next is supported, break or unknown; supported must be independently
    justified by the caller, never inferred merely from proximity. Every result
    remains a review proposal, not an accepted transcription.
    """
    if (not isinstance(source_hash, str) or not re.fullmatch(r'[0-9a-f]{64}', source_hash)
            or isinstance(page_index, bool) or not isinstance(page_index, int) or page_index < 0):
        raise ValueError('invalid source hash or page index')
    if not isinstance(glyphs, list):
        raise ValueError('glyphs must be an ordered list')
    bounds = {key: _box(value) for key, value in cells.items()}
    if not bounds or any(not isinstance(key, str) or not key for key in bounds):
        raise ValueError('cells require non-empty string identities')
    # Every authorised cell must itself be valid and inside the recorded crop.
    for box in bounds.values():
        to_pdf_region(dict(zip(('x0', 'top', 'x1', 'bottom'), box)), **geometry)
    # Validate geometry even when no glyph happens to be emitted.
    to_pdf_region({'x0': 0, 'top': 0, 'x1': 1, 'bottom': 1},
                  media_box=geometry['media_box'], crop_box=geometry['media_box'],
                  rotation=geometry['rotation'], page_size=geometry['page_size'])
    unresolved = []
    prepared = []
    seen = {}
    for i, glyph in enumerate(glyphs):
        reasons = []
        try:
            box = _box(glyph['box'])
            to_pdf_region(dict(zip(('x0', 'top', 'x1', 'bottom'), box)), **geometry)
        except (ValueError, KeyError, TypeError):
            box = None
            reasons.append('invalid_geometry')
        text = glyph.get('text')
        if not isinstance(text, str) or len(text) != 1:
            reasons.append('non_single_codepoint_glyph')
        provenance = glyph.get('provenance')
        if (not isinstance(provenance, dict) or set(provenance) != {'word_index', 'char_index'}
                or any(isinstance(v, bool) or not isinstance(v, int) or v < 0 for v in provenance.values())):
            reasons.append('invalid_provenance')
        else:
            identity = (provenance['word_index'], provenance['char_index'])
            if identity in seen:
                reasons.append('duplicate_provenance')
                previous = prepared[seen[identity]]
                if 'duplicate_provenance' not in previous['reasons']:
                    previous['reasons'].append('duplicate_provenance')
                    unresolved.append({'glyph_indices': [previous['index']], 'reasons': ['duplicate_provenance']})
            else:
                seen[identity] = i
        matches = [key for key, region in bounds.items() if box and _contains(region, box)]
        if len(matches) != 1:
            reasons.append('cell_not_unique')
        line = glyph.get('line_id')
        if not isinstance(line, str) or not line:
            reasons.append('line_unconfirmed')
        if glyph.get('direction') != 'ltr' or glyph.get('order') != 'observed':
            reasons.append('glyph_order_unresolved')
        if glyph.get('join_next') not in ('supported', 'break', 'unknown'):
            reasons.append('invalid_boundary_evidence')
        prepared.append({'glyph': glyph, 'box': box, 'cell': matches[0] if len(matches) == 1 else None,
                         'reasons': reasons, 'index': i})
        if reasons:
            unresolved.append({'glyph_indices': [i], 'reasons': reasons})

    # A strong RTL glyph or unconfirmed ordering anywhere in a physical line
    # makes the line unsafe to reinterpret as left-to-right numeric evidence.
    unsafe_lines = {(x['cell'], x['glyph'].get('line_id')) for x in prepared
                    if x['cell'] is not None and isinstance(x['glyph'].get('line_id'), str)
                    and x['glyph'].get('line_id') and (x['glyph'].get('direction') != 'ltr'
                        or x['glyph'].get('order') != 'observed'
                        or any(unicodedata.bidirectional(c) in ('R', 'AL')
                               for c in (x['glyph'].get('text') if isinstance(x['glyph'].get('text'), str) else '')))}
    for item in prepared:
        if (isinstance(item['glyph'].get('line_id'), str)
                and (item['cell'], item['glyph'].get('line_id')) in unsafe_lines):
            item['reasons'].append('mixed_or_rtl_line')
            unresolved.append({'glyph_indices': [item['index']], 'reasons': ['mixed_or_rtl_line']})

    def numeric(item):
        text = item['glyph'].get('text')
        return isinstance(text, str) and len(text) == 1 and (text.isdecimal() or text in SEPARATORS)

    def link(left, right):
        reasons = []
        if left['reasons'] or right['reasons']:
            reasons.append('glyph_evidence_unresolved')
        if left['cell'] != right['cell'] or left['cell'] is None:
            reasons.append('different_or_ambiguous_cells')
        if left['glyph'].get('line_id') != right['glyph'].get('line_id'):
            reasons.append('different_lines')
        if left['box'] and right['box']:
            a, b = left['box'], right['box']
            height = min(a[3]-a[1], b[3]-b[1])
            overlap = max(0, min(a[3], b[3])-max(a[1], b[1]))
            gap = b[0]-a[2]
            if overlap < .8*height:
                reasons.append('baseline_alignment_unresolved')
            if gap < 0:
                reasons.append('overlap_or_nonmonotonic_order')
            elif gap > .25*height:
                reasons.append('spacing_unresolved')
        if left['glyph'].get('join_next') != 'supported':
            reasons.append('continuity_unconfirmed')
        return reasons

    proposals = []
    def emit(chain):
        if not chain:
            return
        text = ''.join(item['glyph']['text'] for item in chain)
        if not _valid_run(text):
            unresolved.append({'glyph_indices': [x['index'] for x in chain], 'reasons': ['invalid_numeric_sequence']})
            # Keep each digit independently; never repair or drop it.
            for item in chain:
                if item['glyph']['text'].isdecimal():
                    emit([item])
            return
        boxes = [x['box'] for x in chain]
        union = [min(b[0] for b in boxes), min(b[1] for b in boxes),
                 max(b[2] for b in boxes), max(b[3] for b in boxes)]
        pdf_box = to_pdf_region(dict(zip(('x0', 'top', 'x1', 'bottom'), union)), **geometry)
        proposals.append({'text': text, 'source_hash': source_hash, 'page_index': page_index,
                          'cell_id': chain[0]['cell'], 'line_id': chain[0]['glyph']['line_id'],
                          'display_union': union, 'pdf_union': list(pdf_box),
                          'components': [{'index': x['index'], 'text': x['glyph']['text'],
                                          'display_box': list(x['box']), 'provenance': x['glyph']['provenance']} for x in chain],
                          'status': 'review_required', 'joined': len(chain) > 1})

    chain = []
    for i, item in enumerate(prepared):
        if not numeric(item) or item['reasons']:
            emit(chain); chain = []
            continue
        if chain:
            previous = chain[-1]
            # Only adjacent input glyphs can be linked; known breaks are not errors.
            if previous['index'] + 1 == i and previous['glyph']['join_next'] != 'break':
                why = link(previous, item)
                if not why:
                    chain.append(item)
                    continue
                unresolved.append({'glyph_indices': [previous['index'], i], 'reasons': why})
            emit(chain)
        chain = [item]
    emit(chain)
    return {'source_hash': source_hash, 'page_index': page_index,
            'raw_glyphs': list(glyphs), 'proposals': proposals, 'unresolved': unresolved}


def match_broad_reference(text, region, references):
    """Diagnostic identity + unique 50%-of-evidence containment, never a score."""
    box = _box(region)
    if not isinstance(text, str) or not _valid_run(text):
        raise ValueError('valid numeric text is required')
    eligible = []
    for identity, ref in references.items():
        reference = _box(ref['region'])
        if not isinstance(ref['text'], str) or not _valid_run(ref['text']):
            raise ValueError('valid reference numeric text is required')
        centre = ((box[0]+box[2])/2, (box[1]+box[3])/2)
        if (normalize_digits(text) == normalize_digits(ref['text'])
                and reference[0] <= centre[0] <= reference[2]
                and reference[1] <= centre[1] <= reference[3]
                and _intersection(box, reference) >= .5*(box[2]-box[0])*(box[3]-box[1])):
            eligible.append(identity)
    return {'status': 'matched' if len(eligible) == 1 else 'ambiguous' if eligible else 'unmatched',
            'identity': eligible[0] if len(eligible) == 1 else None, 'eligible': eligible}
