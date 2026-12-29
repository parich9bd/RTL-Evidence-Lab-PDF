from types import SimpleNamespace

import pdfplumber
import pytest
from evaluation.phase02 import new_cases
from evaluation.run import score
from src.extract import extract, geometry_v2


def test_frozen_split():
    corpus = list(new_cases())
    assert len(corpus) == 20
    dev = {p.stem.rsplit('-', 1)[0] for p, s, _ in corpus if s['split'] == 'dev'}
    held = {p.stem.rsplit('-', 1)[0] for p, s, _ in corpus if s['split'] == 'heldout'}
    assert len(dev) == 3 and len(held) == 2 and not dev & held


@pytest.mark.parametrize('path,spec,rows', list(new_cases()), ids=lambda v: getattr(v, 'stem', None))
def test_numeric_values_and_source(path, spec, rows):
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        cells = extract(path, 'geometry_v2')
        counts, _ = score(cells, spec, rows)
        assert counts['numbers'] == counts['expected']
        assert counts['missing'] == counts['extra'] == 0
        for cell in cells:
            assert cell.page == 1
            assert page.crop(cell.bbox).extract_text() == cell.value
            assert (cell.header is None) == (cell.status == 'abstain')


def test_borderless_missing_cells_and_zeros():
    path, spec, rows = next(new_cases())
    cells = extract(path, 'geometry_v2')
    counts, _ = score(cells, spec, rows)
    assert counts['pairs'] == counts['expected']
    assert any(c.value.startswith(('0', '۰')) for c in cells)
    assert any(value is None for row in rows for value in row)


def test_ambiguous_header_abstains():
    def word(text, left, right):
        return {'text': text, 'x0': left, 'x1': right, 'top': 20, 'bottom': 30}
    headers = [word('A', 45, 55)]
    rows = [[word('001', 10, 30), word('002', 70, 90)],
            [word('003', 10, 30), word('004', 70, 90)]]
    assert all(header is None for _, header, _ in geometry_v2(SimpleNamespace(lines=[]), headers, rows))


def test_ambiguous_pdf_abstains():
    from evaluation.phase02 import NEW
    cells = extract(NEW / 'ambiguous.pdf', 'geometry_v2')
    assert [cell.value for cell in cells] == ['0012', '0034', '0056', '0078', '0090', '0011']
    assert all(cell.status == 'abstain' and cell.header is None for cell in cells)
