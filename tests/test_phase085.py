import hashlib

import pdfplumber
import pytest
from reportlab.pdfgen import canvas

from experiments.phase082.scoring import _eligible
from experiments.phase085.fragments import extract_fragments, match_broad_reference

G = {'media_box': (0, 0, 200, 200), 'crop_box': (0, 0, 200, 200), 'rotation': 0, 'page_size': (200, 200)}
H = 'a' * 64
CELLS = {'left': (0, 0, 80, 50), 'right': (80, 0, 160, 50), 'second_row': (0, 50, 80, 100)}


def glyphs(text, *, x=10, gap=1, direction='ltr', link='supported', line='r1'):
    return [{'text': c, 'box': (x + i*(5+gap), 10, x+i*(5+gap)+5, 20), 'line_id': line,
             'direction': direction, 'order': 'observed', 'join_next': link,
             'provenance': {'word_index': i, 'char_index': 0}} for i, c in enumerate(text)]


def run(items, cells=CELLS):
    return extract_fragments(items, cells=cells, geometry=G, source_hash=H, page_index=0)


@pytest.mark.parametrize('text', ['۰۰۱۲', '١٢٫٣', '001.25', '1,234', '09/4', '12-34'])
def test_exact_join_and_component_evidence(text):
    result = run(glyphs(text))
    proposal = result['proposals'][0]
    assert proposal['text'] == text and proposal['status'] == 'review_required'
    assert [g['text'] for g in proposal['components']] == list(text)
    assert proposal['source_hash'] == H and proposal['page_index'] == 0
    assert proposal['pdf_union'][1:4:2] == [180, 190]
    assert not result['unresolved']


def test_adjacent_unrelated_and_unknown_spacing_never_silently_join():
    items = glyphs('1234')
    items[1]['join_next'] = 'break'
    assert [p['text'] for p in run(items)['proposals']] == ['12', '34']
    items[1]['join_next'] = 'unknown'
    result = run(items)
    assert [p['text'] for p in result['proposals']] == ['12', '34']
    assert 'continuity_unconfirmed' in result['unresolved'][0]['reasons']
    items = glyphs('12', gap=3)
    result = run(items)
    assert [p['text'] for p in result['proposals']] == ['1', '2']
    assert 'spacing_unresolved' in result['unresolved'][0]['reasons']


def test_never_join_across_columns_or_rows_even_if_link_is_supported():
    items = glyphs('12', x=74, gap=1)
    result = run(items)
    assert [p['text'] for p in result['proposals']] == ['1', '2']
    assert 'different_or_ambiguous_cells' in result['unresolved'][0]['reasons']
    items = glyphs('12')
    items[1]['line_id'] = 'r2'
    result = run(items)
    assert [p['text'] for p in result['proposals']] == ['1', '2']
    assert 'different_lines' in result['unresolved'][0]['reasons']


def test_bidi_and_duplicate_cell_evidence_are_unresolved():
    items = glyphs('۱۲', direction='rtl')
    result = run(items)
    assert not result['proposals'] and any('glyph_order_unresolved' in x['reasons'] for x in result['unresolved'])
    items = glyphs('12')
    items[1]['order'] = 'ambiguous'
    assert not run(items)['proposals']
    assert not run(glyphs('12'), {'a': (0,0,50,50), 'b': (0,0,50,50)})['proposals']
    mixed = glyphs('س12')
    result = run(mixed)
    assert not result['proposals']
    assert any('mixed_or_rtl_line' in item['reasons'] for item in result['unresolved'])


def test_invalid_bounds_and_no_separator_repair():
    items = glyphs('1..2')
    result = run(items)
    assert [p['text'] for p in result['proposals']] == ['1', '2']
    assert 'invalid_numeric_sequence' in result['unresolved'][0]['reasons']
    items = glyphs('12'); items[0]['box'] = (1, 1, 1, 2)
    result = run(items)
    assert result['raw_glyphs'][0]['text'] == '1'
    assert 'invalid_geometry' in result['unresolved'][0]['reasons']
    with pytest.raises(ValueError):
        run(glyphs('1'), {'bad': (-1, 0, 20, 20)})


def test_broad_reference_rule_keeps_identity_and_unique_containment():
    candidate = (20, 10, 30, 20)
    refs = {'r1': {'text': '۰۰۱', 'region': (0, 0, 100, 100)}}
    assert match_broad_reference('001', candidate, refs)['identity'] == 'r1'
    assert not _eligible(candidate, refs['r1']['region'])
    assert match_broad_reference('01', candidate, refs)['status'] == 'unmatched'
    assert match_broad_reference('001', candidate, refs | {'r2': refs['r1']})['status'] == 'ambiguous'


def test_separate_character_frames_use_real_synthetic_pdf_glyph_boxes(tmp_path):
    path = tmp_path / 'fragments.pdf'
    pdf = canvas.Canvas(str(path), pagesize=(200, 200))
    x = 10
    for char in '12.3':
        pdf.drawString(x, 185, char)
        x += pdf.stringWidth(char, 'Helvetica', 12) + .5
    pdf.save()
    with pdfplumber.open(path) as doc:
        chars = doc.pages[0].chars
        items = [{'text': c['text'], 'box': (c['x0'], c['top'], c['x1'], c['bottom']),
                  'line_id': 'r1', 'direction': 'ltr', 'order': 'observed', 'join_next': 'supported',
                  'provenance': {'word_index': i, 'char_index': 0}} for i, c in enumerate(chars)]
    result = extract_fragments(items, cells=CELLS, geometry=G, source_hash=hashlib.sha256(path.read_bytes()).hexdigest(), page_index=0)
    assert [p['text'] for p in result['proposals']] == ['12.3']
    assert len(result['proposals'][0]['components']) == 4


def test_duplicate_provenance_and_invalid_fields_fail_closed():
    items = glyphs('12')
    items[1]['provenance'] = dict(items[0]['provenance'])
    result = run(items)
    assert result['proposals'] == []
    assert {r['glyph_indices'][0] for r in result['unresolved'] if 'duplicate_provenance' in r['reasons']} == {0, 1}
    items = glyphs('12')
    items[0]['text'] = None
    items[0]['line_id'] = []
    result = run(items)
    assert any('non_single_codepoint_glyph' in r['reasons'] for r in result['unresolved'])
    assert all(p['text'] != '12' for p in result['proposals'])
