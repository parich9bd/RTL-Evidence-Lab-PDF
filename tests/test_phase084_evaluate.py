"""Exercise runner on independent synthetic records and temporary PDFs only."""
import pytest
from reportlab.pdfgen import canvas

from experiments.phase084.evaluate import evaluate_page, observe, summarise, write_once


def test_wiring_real_temporary_pdf_and_methods(tmp_path):
    pdf = tmp_path / 'independent.pdf'
    c = canvas.Canvas(str(pdf), pagesize=(200, 200))
    c.drawString(30, 140, 'Count')
    c.drawString(30, 100, '123')
    c.save()
    observed = observe(pdf, 'hash')
    assert [p['text'] for p in observed['predictions']['legacy']] == ['123']
    assert [p['text'] for p in observed['predictions']['character']] == ['123']
    assert observed['predictions']['character'][0]['candidates']
    assert observed['words'] and observed['words'][0]['chars']


def sample(ordering='observed'):
    header = {'header': {'text': 'Small'}, 'region': (20, 70, 30, 80), 'geometry_error': None}
    common = {'source_hash': 'hash', 'page_index': 0, 'text': '001', 'region': (10, 10, 20, 20), 'candidates': [header]}
    observed = {'geometry': {'crop_box': (0, 0, 100, 100)}, 'predictions': {
        'legacy': [common], 'character': [common | {'token': {'ordering': ordering}}]}}
    spec = {'header_cells': {'a': (0, 60, 100, 90)}, 'spans': [
        {'id': 'n1', 'text': '001', 'region': (10, 10, 20, 20), 'classification': 'table_cell', 'row_id': 'r1', 'column_id': 'a'}]}
    return spec, observed


def test_scoring_uniqueness_ambiguity_and_candidate_containment():
    spec, observed = sample()
    evaluated = evaluate_page(spec, 'hash', observed)
    for result in evaluated.values():
        assert result['details'][0]['status'] == 'matched'
        assert result['details'][0]['exact_unicode']
        assert result['details'][0]['correct_cell_candidate_available']
        result['flags'] = {}
        summary = summarise([result])
        assert summary['preservation']['leading_zero'] == {'authored_spans': 1, 'exact_unicode_matched': 1}
        assert summary['candidate_availability'] == {'available': 1, 'matched_table_spans': 1, 'all_table_spans': 1}
    spec, observed = sample('ambiguous')
    evaluated = evaluate_page(spec, 'hash', observed)
    assert evaluated['character']['details'][0]['status'] == 'ambiguous'
    assert evaluated['character']['details'][0]['correct_cell_candidate_available'] is None


def test_exclusive_marker(tmp_path):
    marker = tmp_path / 'marker.json'
    write_once(marker, {'first': True})
    with pytest.raises(FileExistsError):
        write_once(marker, {'first': False})
    assert 'true' in marker.read_text()
