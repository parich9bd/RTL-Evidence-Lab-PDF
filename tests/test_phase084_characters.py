import pytest
from reportlab.pdfgen import canvas
import pdfplumber

from experiments.phase084.characters import extract_character_tokens

G = {'media_box': (0, 0, 200, 200), 'crop_box': (0, 0, 200, 200), 'rotation': 0, 'page_size': (200, 200)}


def word(text, start=10):
    chars = [{'text': c, 'x0': start+i*5, 'x1': start+i*5+4, 'top': 20, 'bottom': 30, 'upright': True}
             for i, c in enumerate(text)]
    return {'text': text, 'chars': chars}


@pytest.mark.parametrize('text,expected', [('A۰۰۱۲!', '۰۰۱۲'), ('١٢٫٣٤', '١٢٫٣٤'),
                                             ('1,234.50', '1,234.50'), ('x001/02-03.', '001/02-03')])
def test_exact_text_and_character_region(text, expected):
    item = extract_character_tokens([word(text)], geometry=G)[0]
    start = text.index(expected)
    assert item['text'] == expected
    assert item['region'] == [10+5*start, 170, 10+5*(start+len(expected)-1)+4, 180]


def test_fragmentation_not_joined_and_non_table_label_digits():
    tokens = extract_character_tokens([word('1'), word('234', 30), word('COVID-19', 60)], geometry=G)
    assert [t['text'] for t in tokens] == ['1', '234', '19']
    assert all(t['fragmentation'] == 'unresolved_word_boundary' for t in tokens)


def test_bidi_and_order_ambiguity_not_reordered():
    w = word('س۱۲')
    t = extract_character_tokens([w], geometry=G)[0]
    assert t['text'] == '۱۲' and 'bidirectional_context' in t['ambiguity_reasons']
    reversed_word = word('۱۲')
    reversed_word['chars'].reverse()
    t = extract_character_tokens([reversed_word], geometry=G)[0]
    assert t['text'] == '۲۱' and t['ordering'] == 'ambiguous'
    assert 'non_monotonic_glyph_order' in t['ambiguity_reasons']
    assert 'word_character_order_disagrees' in t['ambiguity_reasons']


def test_multi_codepoint_glyph_is_reported():
    w = word('x1')
    w['chars'] = [dict(w['chars'][0], text='x1')]
    t = extract_character_tokens([w], geometry=G)[0]
    assert t['text'] == '1' and 'partial_multi_codepoint_glyph' in t['ambiguity_reasons']


def test_invalid_or_missing_character_geometry():
    with pytest.raises(ValueError):
        extract_character_tokens([{'text': '1'}], geometry=G)
    w = word('1'); w['chars'][0]['x1'] = w['chars'][0]['x0']
    with pytest.raises(ValueError):
        extract_character_tokens([w], geometry=G)


@pytest.mark.parametrize('rotation', [0, 90, 180, 270])
def test_real_synthetic_pdf_geometry_rotation_and_crop(tmp_path, rotation):
    path = tmp_path / 'fixture.pdf'
    size = (200, 100) if rotation in (90, 270) else (100, 200)
    pdf = canvas.Canvas(str(path), pagesize=size)
    pdf.setPageRotation(rotation)
    pdf.setCropBox((10, 10, 90, 190))
    pdf.drawString(20, 100, 'A123B')
    pdf.save()
    with pdfplumber.open(path) as doc:
        page = doc.pages[0]
        words = page.extract_words(return_chars=True)
        geometry = {'media_box': (0, 0, 100, 200), 'crop_box': (10, 10, 90, 190),
                    'rotation': rotation, 'page_size': (page.width, page.height)}
        tokens = extract_character_tokens(words, geometry=geometry)
        assert len(tokens) == 1 and tokens[0]['text'] in ('123', '321')
        if rotation:
            assert tokens[0]['ordering'] == 'ambiguous'
        assert 20 < tokens[0]['region'][0] < tokens[0]['region'][2] < 60
        assert 90 < tokens[0]['region'][1] < tokens[0]['region'][3] < 115


def test_unicode_digits_from_actual_synthetic_pdf(tmp_path):
    from pathlib import Path
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    font = Path(__file__).resolve().parents[1] / 'fixtures/fonts/Vazirmatn-Regular.ttf'
    pdfmetrics.registerFont(TTFont('Phase084Synthetic', str(font)))
    path = tmp_path / 'unicode.pdf'
    pdf = canvas.Canvas(str(path), pagesize=(200, 200))
    pdf.setFont('Phase084Synthetic', 12)
    pdf.drawString(20, 100, '۰۰۱۲ ١٢٫٣ 1,234')
    pdf.save()
    with pdfplumber.open(path) as document:
        words = document.pages[0].extract_words(return_chars=True)
        tokens = extract_character_tokens(words, geometry=G)
    assert [t['text'] for t in tokens] == ['۰۰۱۲', '١٢٫٣', '1,234']
    assert all(len(t['glyphs']) == len(t['text']) for t in tokens)
