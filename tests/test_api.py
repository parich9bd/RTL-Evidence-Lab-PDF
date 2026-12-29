from pathlib import Path

from fastapi.testclient import TestClient
from api.main import app
from src.extract import extract

client = TestClient(app)
ROOT = Path(__file__).resolve().parents[1]


def test_contract_uses_real_extractor():
    path = ROOT / 'fixtures/pdf/ledger-1.pdf'
    response = client.post('/api/inspect', content=path.read_bytes(), headers={'content-type': 'application/pdf', 'origin': 'http://localhost:3000'})
    assert response.status_code == 200
    pages = response.json()['pages']
    assert pages and pages[0]['source'] == 'digital'
    expected = extract(path, 'geometry_v2')
    actual = [cell for page in pages for cell in page['cells']]
    assert expected and len(actual) == len(expected)
    assert actual[0] == {'value': expected[0].value, 'header': expected[0].header, 'status': expected[0].status, 'bbox': list(expected[0].bbox)}


def test_scan_and_invalid_requests():
    path = ROOT / 'fixtures/phase03/pdf/orchard-1.pdf'
    page = client.post('/api/inspect', content=path.read_bytes()).json()['pages'][0]
    assert page['source'] == 'scanned' and page['cells'] == []
    assert client.post('/api/inspect', content=b'not a pdf').status_code == 400
    assert client.post('/api/inspect', content=b'%PDF-' + b'x' * (10 * 1024 * 1024)).status_code == 413
    assert client.post('/api/inspect', content=b'%PDF-', headers={'origin': 'https://example.com'}).status_code == 403
