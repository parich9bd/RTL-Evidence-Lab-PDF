import json
import threading
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
import pytest
from viewer.server import Handler, inspect_pdf

ROOT = Path(__file__).resolve().parents[1]


def test_digital_pdf_evidence():
    pages = inspect_pdf((ROOT/'fixtures/pdf/ledger-1.pdf').read_bytes())
    assert len(pages) == 1 and pages[0]['source'] == 'digital'
    assert pages[0]['cells'] and pages[0]['image']
    for cell in pages[0]['cells']:
        x0,y0,x1,y1 = cell['bbox']
        assert 0 <= x0 < x1 <= pages[0]['width'] and 0 <= y0 < y1 <= pages[0]['height']


def test_scan_is_labelled_and_not_ocrd():
    pages = inspect_pdf((ROOT/'fixtures/phase03/pdf/orchard-1.pdf').read_bytes())
    assert pages[0]['source'] == 'scanned' and not pages[0]['cells']


def test_reject_foreign_origin_and_invalid_pdf():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_port
        conn = HTTPConnection('127.0.0.1', port)
        conn.request('POST','/api/inspect',b'bad',{'Origin':'https://example.com'})
        response = conn.getresponse()
        assert response.status == 403
        response.read()
        conn.request('POST','/api/inspect',b'bad',{'Origin':f'http://127.0.0.1:{port}'})
        response = conn.getresponse()
        assert response.status == 400 and 'PDF' in json.loads(response.read())['error']
        conn.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join()
