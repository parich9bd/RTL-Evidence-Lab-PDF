"""Experimental character-evidence numeric tokens; no model or annotation input."""
import unicodedata

from experiments.phase082.scoring import _box, to_pdf_region
from experiments.phase083.diagnostics import extract_numeric_tokens


def extract_character_tokens(words, *, geometry):
    """Return exact per-word runs and unions of their pdfplumber character boxes.

    ``words`` must come from extract_words(return_chars=True). Never join across
    word boundaries. Rectangles are unrotated bottom-left PDF coordinates.
    Ambiguous ordering or a partially used multi-codepoint glyph is flagged.
    """
    results = []
    for word_index, word in enumerate(words):
        chars = word.get('chars')
        if not isinstance(chars, list) or not chars:
            raise ValueError('each word must include non-empty character evidence')
        pieces = []
        offsets = []
        for char in chars:
            text = char.get('text')
            if not isinstance(text, str) or not text:
                raise ValueError('each character must have non-empty text')
            box = _box([char['x0'], char['top'], char['x1'], char['bottom']])
            start = sum(len(piece) for piece in pieces)
            pieces.append(text)
            offsets.append((start, start + len(text), box))
        text = ''.join(pieces)
        reasons = []
        if geometry['rotation'] != 0:
            reasons.append('rotated_page_order_unresolved')
        if word.get('text') != text:
            reasons.append('word_character_order_disagrees')
        if any(unicodedata.bidirectional(c) in ('R', 'AL') for c in text):
            reasons.append('bidirectional_context')
        centres = [(box[0] + box[2]) / 2 for _, _, box in offsets]
        if any(right < left for left, right in zip(centres, centres[1:])):
            reasons.append('non_monotonic_glyph_order')
        if any(c.get('upright') is False for c in chars):
            reasons.append('non_upright_glyphs')
        for token in extract_numeric_tokens([{'text': text}]):
            start, end = token['start'], token['end']
            selected = [(a, b, box) for a, b, box in offsets if a < end and b > start]
            local_reasons = list(reasons)
            if any(a < start or b > end for a, b, _ in selected):
                local_reasons.append('partial_multi_codepoint_glyph')
            display = {'x0': min(b[0] for _, _, b in selected), 'top': min(b[1] for _, _, b in selected),
                       'x1': max(b[2] for _, _, b in selected), 'bottom': max(b[3] for _, _, b in selected)}
            region = to_pdf_region(display, **geometry)
            results.append({'text': token['text'], 'word_index': word_index, 'start': start, 'end': end,
                            'region': list(region), 'display_region': display,
                            'ordering': 'ambiguous' if local_reasons else 'observed',
                            'ambiguity_reasons': local_reasons,
                            'glyphs': [{'text': text[a:b], 'start': a, 'end': b,
                                        'display_region': list(box)} for a, b, box in selected],
                            'touches_word_start': start == 0, 'touches_word_end': end == len(text),
                            'fragmentation': 'unresolved_word_boundary' if start == 0 or end == len(text) else 'within_word'})
    return results
