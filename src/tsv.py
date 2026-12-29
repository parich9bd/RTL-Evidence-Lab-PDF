"""Strict parser for Tesseract TSV. Quotes are literal, never CSV delimiters."""
import math
from src.ocr import pixel_box

HEADER = 'level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext'


class TSVError(ValueError):
    """An invalid record, with its one-based physical line number."""


def parse_tsv(text, image_size, page_size):
    lines = text.splitlines()
    if not lines or lines[0].lstrip('\ufeff') != HEADER:
        raise TSVError('line 1: invalid TSV schema')
    words = []
    for number, line in enumerate(lines[1:], 2):
        fields = line.split('\t')
        if len(fields) != 12:
            raise TSVError(f'line {number}: expected 12 fields, got {len(fields)}')
        try:
            level, page, block, para, line_no, word_no, left, top, width, height = map(int, fields[:10])
            confidence = float(fields[10])
            if level not in range(1, 6) or page < 1 or min(block, para, line_no, word_no) < 0:
                raise ValueError('invalid level or identifier')
            if not math.isfinite(confidence) or not -1 <= confidence <= 100:
                raise ValueError('invalid confidence')
            bbox = pixel_box((left, top, width, height), image_size, page_size)
            if level == 5:
                if min(block, para, line_no, word_no, width, height) <= 0 or confidence < 0 or not fields[11]:
                    raise ValueError('invalid word record')
                words.append(dict(text=fields[11], confidence=confidence, bbox=bbox,
                                  line=(str(block), str(para), str(line_no))))
            elif confidence != -1 or fields[11]:
                raise ValueError('invalid non-word record')
        except ValueError as exc:
            raise TSVError(f'line {number}: {exc}') from exc
    return words
