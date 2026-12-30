from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api.main import app
from src.extract import extract

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('fixture', [
    'fixtures/phase093/demo.pdf',
    'fixtures/pdf/ledger-1.pdf',
    'fixtures/phase02/pdf/harbour-1.pdf',
])
def test_inspect_preserves_extractor_headers(fixture):
    path = ROOT / fixture
    response = client.post('/api/inspect', content=path.read_bytes())
    assert response.status_code == 200
    cells = [cell for page in response.json()['pages'] for cell in page['cells']]
    expected = extract(path, 'geometry_v2')
    assert cells and len(cells) == len(expected)
    assert [(c['value'], c['header'], c['status']) for c in cells] == [
        (c.value, c.header, c.status) for c in expected
    ]
    if fixture == 'fixtures/phase093/demo.pdf':
        assert any(c['header'] is None and c['status'] == 'abstain' for c in cells)


def test_contract_uses_real_extractor():
    path = ROOT / 'fixtures/pdf/ledger-1.pdf'
    response = client.post('/api/inspect', content=path.read_bytes(), headers={'content-type': 'application/pdf', 'origin': 'http://localhost:3000'})
    assert response.status_code == 200
    pages = response.json()['pages']
    assert pages and pages[0]['source'] == 'digital'
    expected = extract(path, 'geometry_v2')
    actual = [cell for page in pages for cell in page['cells']]
    assert expected and len(actual) == len(expected)
    assert {k: actual[0][k] for k in ('value', 'header', 'status', 'bbox')} == {'value': expected[0].value, 'header': expected[0].header, 'status': expected[0].status, 'bbox': list(expected[0].bbox)}
    again = client.post('/api/inspect', content=path.read_bytes()).json()
    assert response.json()['document_id'] == again['document_id']
    assert [c['id'] for p in pages for c in p['cells']] == [c['id'] for p in again['pages'] for c in p['cells']]
    assert len({c['id'] for c in actual}) == len(actual)


def test_scan_and_invalid_requests():
    path = ROOT / 'fixtures/phase03/pdf/orchard-1.pdf'
    page = client.post('/api/inspect', content=path.read_bytes()).json()['pages'][0]
    assert page['source'] == 'scanned' and page['cells'] == []
    assert client.post('/api/inspect', content=b'not a pdf').status_code == 400
    assert client.post('/api/inspect', content=b'%PDF-' + b'x' * (10 * 1024 * 1024)).status_code == 413
    assert client.post('/api/inspect', content=b'%PDF-', headers={'origin': 'https://example.com'}).status_code == 403


def test_invalid_and_rotated_pdf_are_rejected():
    import io
    import pypdfium2 as pdfium

    assert client.post('/api/inspect', content=b'%PDF-garbage').status_code == 400
    source = pdfium.PdfDocument(ROOT / 'fixtures/pdf/ledger-1.pdf')
    page = source[0]
    page.set_rotation(90)
    data = io.BytesIO()
    source.save(data)
    source.close()
    response = client.post('/api/inspect', content=data.getvalue())
    assert response.status_code == 400
    assert 'Rotated or cropped' in response.json()['error']


def test_mixed_page_is_never_extracted_as_digital():
    path = ROOT / 'fixtures/phase06/pdf/mixed-scan.pdf'
    response = client.post('/api/inspect', content=path.read_bytes())
    assert response.status_code == 200
    assert response.json()['pages'][0]['source'] == 'mixed'
    assert response.json()['pages'][0]['cells'] == []


def test_page_scoped_glyph_evidence_is_stable_and_bounded():
    data = (ROOT / 'frontend/tests/fixtures/review-multipage.pdf').read_bytes()
    first = client.post('/api/evidence/1', content=data)
    assert first.status_code == 200
    result = first.json()
    assert result == client.post('/api/evidence/1', content=data).json()
    assert result['page_id'] == f"{result['document_id']}:1"
    assert result['coordinate_system'] == 'points from top-left'
    assert result['glyphs'] and len({g['id'] for g in result['glyphs']}) == len(result['glyphs'])
    assert all(g['text'] and len(g['bbox']) == 4 and g['provenance']['engine'] == 'pdfplumber' for g in result['glyphs'])
    second = client.post('/api/evidence/2', content=data).json()
    assert second['page'] == 2 and second['glyphs'][0]['id'] != result['glyphs'][0]['id']
    assert client.post('/api/evidence/3', content=data).status_code == 400
    assert client.post('/api/evidence/1', content=data, headers={'origin': 'https://example.com'}).status_code == 403
    assert client.post('/api/evidence/1', content=b'%PDF-' + b'x' * (10 * 1024 * 1024)).status_code == 413


def test_glyph_evidence_rejects_unsupported_pages():
    for path in ('fixtures/phase03/pdf/orchard-1.pdf', 'fixtures/phase06/pdf/mixed-scan.pdf', 'frontend/tests/fixtures/rotated.pdf'):
        assert client.post('/api/evidence/1', content=(ROOT / path).read_bytes()).status_code == 400


def test_fresh_evidence_is_tied_to_exact_pdf_bytes():
    data = (ROOT / 'frontend/tests/fixtures/review-multipage.pdf').read_bytes()
    original = client.post('/api/evidence/1', content=data).json()
    # A trailing PDF comment changes the source identity without changing visible content.
    modified = client.post('/api/evidence/1', content=data + b'\n% synthetic revision\n').json()
    assert original['document_id'] != modified['document_id']
    assert original['glyphs'][0]['text'] == modified['glyphs'][0]['text']
    assert original['glyphs'][0]['id'] != modified['glyphs'][0]['id']
    assert original['page_id'] != modified['page_id']
