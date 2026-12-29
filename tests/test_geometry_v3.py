from pathlib import Path

from src.geometry_v3 import extract, extract_page, header_text, numeric

ROOT = Path(__file__).resolve().parents[1]


def test_exact_digits_and_persian_encodings():
    assert numeric('۰۰۰۱۲') and numeric('00012')
    assert not numeric('A001')
    assert header_text({'text': 'کد'}) == 'کد'
    assert header_text({'text': 'دک', 'chars': [{'text': 'د', 'x0': 0}, {'text': 'ک', 'x0': 5}]}) == 'کد'
    assert header_text({'text': 'ﺩﮐ', 'chars': [{'text': 'ﺩ', 'x0': 0}, {'text': 'ﮐ', 'x0': 5}]}) == 'کد'
    values = extract(ROOT / 'fixtures/phase06/pdf/invoice-north.pdf')
    assert any(c.value == '00012' for c in values)
    assert any(c.header == 'تعداد' and c.value == '۱۲' for c in values)


def test_ambiguous_header_abstains_and_mixed_is_skipped():
    def word(text, x, y):
        return {'text': text, 'x0': x, 'x1': x + 5, 'top': y, 'bottom': y + 8}
    class Page:
        page_number = 1
        images = []
        def extract_words(self, **kwargs):
            return [word('Qty', 20, 10), word('Code', 100, 10), word('10', 10, 30), word('20', 30, 30), word('30', 100, 30), word('11', 10, 50), word('21', 30, 50), word('31', 100, 50)]
    cells = extract_page(Page())
    assert len(cells) == 6
    assert all(c.status == 'abstain' for c in cells if c.value in ('10', '11', '20', '21'))
    Page.images = [{}]
    assert extract_page(Page()) == []
    assert extract(ROOT / 'fixtures/phase06/pdf/mixed-scan.pdf') == []
