"""Experimental text-token and physical-header diagnostics, not model inference."""
from experiments.phase082.scoring import _box, _intersection

SEPARATORS = frozenset('.,٫٬/-')


def extract_numeric_tokens(words):
    """Extract exact digit runs per word; returned geometry belongs to the word."""
    result = []
    for index, word in enumerate(words):
        text = word['text']
        if not isinstance(text, str):
            raise ValueError('word text must be a string')
        start = 0
        while start < len(text):
            if not text[start].isdecimal():
                start += 1
                continue
            end = start + 1
            while end < len(text):
                if text[end].isdecimal():
                    end += 1
                elif (text[end] in SEPARATORS and end + 1 < len(text)
                      and text[end - 1].isdecimal() and text[end + 1].isdecimal()):
                    end += 1
                else:
                    break
            result.append({'text': text[start:end], 'word_index': index,
                           'start': start, 'end': end, 'word': dict(word)})
            start = end
    return result


def match_header_cell(candidate, cells):
    """Find a unique physical cell containing the candidate centre and >=50% area."""
    candidate = _box(candidate)
    centre = ((candidate[0] + candidate[2]) / 2, (candidate[1] + candidate[3]) / 2)
    area = (candidate[2] - candidate[0]) * (candidate[3] - candidate[1])
    eligible = []
    for identity, region in cells.items():
        cell = _box(region)
        if (cell[0] <= centre[0] <= cell[2] and cell[1] <= centre[1] <= cell[3]
                and _intersection(candidate, cell) >= .5 * area):
            eligible.append(identity)
    return {'status': 'matched' if len(eligible) == 1 else 'ambiguous' if eligible else 'unmatched',
            'identity': eligible[0] if len(eligible) == 1 else None, 'eligible': eligible}
