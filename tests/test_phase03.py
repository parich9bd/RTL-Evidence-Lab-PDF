import json
from pathlib import Path
import pdfplumber
import pytest
from src.ocr import pixel_box, extract_document, check_engine

ROOT = Path(__file__).resolve().parents[1]


def test_pixel_conversion_and_bounds():
    assert pixel_box((100, 50, 200, 100), (1000, 500), (500, 250)) == (50, 25, 150, 75)
    with pytest.raises(ValueError):
        pixel_box((900, 0, 200, 100), (1000, 500), (500, 250))


def test_text_page_routes_to_existing_pipeline():
    result = extract_document(ROOT / 'fixtures/pdf/ledger-1.pdf')
    assert result and all(cell['source'] == 'text' for cell in result)


def test_scans_have_no_selectable_text():
    paths = sorted((ROOT / 'fixtures/phase03/pdf').glob('*.pdf'))
    assert len(paths) == 20
    for path in paths:
        with pdfplumber.open(path) as pdf:
            assert len(pdf.pages) == 1 and not pdf.pages[0].chars and pdf.pages[0].images


def test_splits_are_disjoint():
    truth = json.loads((ROOT / 'fixtures/phase03/truth.json').read_text())
    assert sum(spec['split'] == 'dev' for spec in truth.values()) == 3
    assert sum(spec['split'] == 'heldout' for spec in truth.values()) == 2


def test_ocr_engine_or_explicit_error():
    try:
        check_engine()
    except RuntimeError as error:
        assert 'Tesseract' in str(error)
        pytest.skip(str(error))
    result = extract_document(ROOT / 'fixtures/phase03/pdf/orchard-1.pdf')
    assert result and all(c['source'] == 'ocr' and c['status'] in {'review','abstain'} for c in result)
    assert all(0 <= c['bbox'][0] < c['bbox'][2] <= 540 and 0 <= c['bbox'][1] < c['bbox'][3] <= 200 for c in result)


def test_document_page_index_is_consistent():
    cells = extract_document(ROOT / 'fixtures/pdf/ledger-1.pdf')
    assert cells and all(cell['page_index'] == 0 and 'page' not in cell for cell in cells)
    assert all(cell['confidence'] is None for cell in cells)


def test_spatial_grouping_keeps_text_and_boxes():
    from src.ocr31 import spatial_lines
    words = [dict(text='۰۰۱۲', bbox=(30, 50, 60, 60)),
             dict(text='0013', bbox=(100, 52, 130, 62)),
             dict(text='0040', bbox=(30, 80, 60, 90))]
    output = spatial_lines(words)
    assert [w['text'] for w in output] == ['۰۰۱۲', '0013', '0040']
    assert output[0]['bbox'] == (30, 50, 60, 60)
    assert output[0]['line'] == output[1]['line'] != output[2]['line']


def test_fresh_fixtures_are_image_only():
    paths = sorted((ROOT / 'fixtures/phase031/pdf').glob('*.pdf'))
    assert len(paths) == 12
    for path in paths:
        with pdfplumber.open(path) as pdf:
            assert not pdf.pages[0].chars and pdf.pages[0].images
