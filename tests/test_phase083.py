import pytest
from experiments.phase083.diagnostics import extract_numeric_tokens, match_header_cell
from experiments.phase082.scoring import _eligible


@pytest.mark.parametrize('text,expected', [
    ('۰۰۱۲', ['۰۰۱۲']), ('١٢٫٣٤', ['١٢٫٣٤']), ('1,234.50', ['1,234.50']),
    ('[001/02-03].', ['001/02-03']), ('12--34', ['12', '34']),
    ('COVID-19', ['19']), ('-123', ['123']), ('٫۱۲٬۰۰۰،', ['۱۲٬۰۰۰']),
    ('سال۱۴۰۲', ['۱۴۰۲']), ('', []),
])
def test_exact_numeric_tokens(text, expected):
    tokens = extract_numeric_tokens([{'text': text, 'x0': 2, 'x1': 40}])
    assert [t['text'] for t in tokens] == expected
    assert all(t['text'] == text[t['start']:t['end']] and t['word_index'] == 0 for t in tokens)


def test_fragmented_words_are_not_joined():
    words = [{'text': '1'}, {'text': ','}, {'text': '234'}, {'text': 'page'}, {'text': '007'}]
    tokens = extract_numeric_tokens(words)
    assert [(t['text'], t['word_index']) for t in tokens] == [('1', 0), ('234', 2), ('007', 4)]


def test_narrow_cell_header_and_wrong_column():
    cells = {'a': (0, 0, 100, 20), 'b': (100, 0, 200, 20)}
    header = (40, 5, 50, 15)
    assert match_header_cell(header, cells)['identity'] == 'a'
    assert not _eligible(header, cells['a'])
    assert match_header_cell((120, 5, 130, 15), cells)['identity'] == 'b'
    assert match_header_cell((220, 5, 230, 15), cells)['status'] == 'unmatched'


def test_shared_boundary_ambiguous_and_invalid():
    cells = {'a': (0, 0, 20, 20), 'b': (10, 0, 30, 20)}
    assert match_header_cell((12, 4, 18, 12), cells)['status'] == 'ambiguous'
    assert match_header_cell((0, 0, 10, 10), {'a': (5, 0, 15, 10)})['identity'] == 'a'
    with pytest.raises(ValueError):
        match_header_cell((0, 0, 0, 1), cells)
    with pytest.raises(ValueError):
        match_header_cell((0, 0, 1, 1), {'a': (0, 0, float('nan'), 1)})


def test_inventory_distinguishes_separator_region_and_narrow_candidate():
    from experiments.phase083.inventory import diagnose
    annotations = [dict(id=str(n), classification='table_cell', table_id='t', row_id=str(n), column_id='a',
                        text=text, region=region) for n, text, region in [
                            (1, '1.2', (0, 0, 10, 10)), (2, '42', (20, 0, 30, 10)),
                            (3, '3', (40, 0, 50, 10))]]
    words = [{'text': '1.2', 'region': (0, 0, 10, 10)}, {'text': '42', 'region': (20, 0, 23, 3)},
             {'text': '3', 'region': (40, 0, 50, 10)}]
    result = {'matching': {'pairs': [(0, 2)], 'annotation_status': {'0': 'unmatched', '1': 'unmatched', '2': 'matched'}}}
    predictions = [{'candidates': [{'text': 'Header', 'region': (40, 72, 50, 78), 'geometry_error': None}]}]
    cells = {('t', 'a'): (0, 70, 100, 90)}
    rows = diagnose(annotations, predictions, result, words, cells)
    assert [r['token_diagnosis'] for r in rows] == ['separator_word_rejected_by_isdecimal', 'decimal_word_region_mismatch', 'matched']
    assert rows[-1]['candidate_diagnosis'] == 'small_candidate_in_correct_cell'
