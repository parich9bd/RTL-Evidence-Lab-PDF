"""Loopback-only API for the local document workspace."""
import io
import hashlib
import json
import math
import os

from api import accounts, documents

import pdfplumber
import pypdfium2 as pdfium
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from src.extract import extract_page

MAX_FILE = 10 * 1024 * 1024
MAX_PAGES = 30
ORIGINS = list(accounts.ORIGINS)
app = FastAPI()


@app.middleware('http')
async def local_only(request: Request, call_next):
    host = request.headers.get('host', '').split(':')[0].lower()
    if host not in ('127.0.0.1', 'localhost', 'testserver') or (request.client and request.client.host not in ('127.0.0.1', '::1', 'testclient')):
        return JSONResponse({'error': 'Local access only'}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith('/api/documents'):
        response.headers['Cache-Control'] = 'no-store'
    return response

app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-Filename", "X-Filename-Encoded"], allow_credentials=True)


@app.on_event('startup')
def startup():
    if os.environ.get('RTL_HOSTED_MODE', '').lower() not in ('', '0', 'false'):
        raise RuntimeError('Hosted mode is disabled pending security hardening')
    accounts.migrate()


@app.get('/api/health')
def health():
    return {'ok': True}


app.include_router(accounts.router)
app.include_router(documents.router)


@app.post('/api/inspect')
async def inspect(request: Request):
    if request.headers.get('origin') not in (None, *ORIGINS):
        return JSONResponse({'error': 'Invalid origin'}, status_code=403)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_FILE:
            return JSONResponse({'error': 'PDF must be at most 10 MiB'}, status_code=413)
    if not data.startswith(b'%PDF-'):
        return JSONResponse({'error': 'Choose a PDF file'}, status_code=400)
    try:
        document_id = hashlib.sha256(data).hexdigest()
        pdf = pdfium.PdfDocument(bytes(data))
        try:
            if not 0 < len(pdf) <= MAX_PAGES:
                raise ValueError(f'PDF must have 1–{MAX_PAGES} pages')
            pages = []
            with pdfplumber.open(io.BytesIO(data)) as source:
                for i, page in enumerate(source.pages):
                    rendered = pdf[i]
                    if rendered.get_rotation() != 0 or rendered.get_cropbox() != (0, 0, *rendered.get_size()):
                        raise ValueError('Rotated or cropped pages are not yet supported')
                    if page.width * page.height > 2_000_000:
                        raise ValueError('Page dimensions exceed the viewer limit')
                    page_source = 'mixed' if page.chars and page.images else 'digital' if page.chars else 'scanned'
                    digital = page_source == 'digital'
                    cells = []
                    occurrences = {}
                    if digital:
                        for cell in extract_page(page, 'geometry_v2'):
                            region = json.dumps(cell.bbox, separators=(',', ':'))
                            occurrence = occurrences.get(region, 0)
                            occurrences[region] = occurrence + 1
                            region_id = hashlib.sha256(f'{region}:{occurrence}'.encode()).hexdigest()
                            cells.append({'id': f'{document_id}:{i + 1}:{region_id}', 'value': cell.value,
                                          'header': cell.header, 'status': cell.status, 'bbox': cell.bbox})
                    pages.append({'index': i, 'width': page.width, 'height': page.height, 'source': page_source, 'cells': cells})
            return {'document_id': document_id, 'pages': pages}
        finally:
            pdf.close()
    except Exception as exc:
        return JSONResponse({'error': str(exc) if isinstance(exc, ValueError) else 'Unable to open this PDF'}, status_code=400)


@app.post('/api/evidence/{page_number}')
async def evidence(page_number: int, request: Request):
    """Return bounded, ungrouped PDF text objects for one supported page (1-based)."""
    if request.headers.get('origin') not in (None, *ORIGINS):
        return JSONResponse({'error': 'Invalid origin'}, status_code=403)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_FILE:
            return JSONResponse({'error': 'PDF must be at most 10 MiB'}, status_code=413)
    if not data.startswith(b'%PDF-'):
        return JSONResponse({'error': 'Choose a PDF file'}, status_code=400)
    try:
        document_id = hashlib.sha256(data).hexdigest()
        pdf = pdfium.PdfDocument(bytes(data))
        try:
            if not 0 < len(pdf) <= MAX_PAGES:
                raise ValueError(f'PDF must have 1–{MAX_PAGES} pages')
            if not 1 <= page_number <= len(pdf):
                raise ValueError('Page number out of range')
            rendered = pdf[page_number - 1]
            if rendered.get_rotation() != 0 or rendered.get_cropbox() != (0, 0, *rendered.get_size()):
                raise ValueError('Rotated or cropped pages are not yet supported')
            with pdfplumber.open(io.BytesIO(data)) as source:
                page = source.pages[page_number - 1]
                if page.width * page.height > 2_000_000:
                    raise ValueError('Page dimensions exceed the viewer limit')
                if not page.chars or page.images:
                    raise ValueError('Evidence review supports digital text-only pages')
                if len(page.chars) > 10000:
                    raise ValueError('Page exceeds the 10,000 glyph evidence limit')
                glyphs = []
                for index, char in enumerate(page.chars):
                    box = [char['x0'], char['top'], char['x1'], char['bottom']]
                    matrix = char.get('matrix')
                    if (not matrix or len(matrix) != 6 or not all(math.isfinite(v) for v in matrix)
                            or abs(matrix[1]) > 1e-8 or abs(matrix[2]) > 1e-8
                            or matrix[0] <= 0 or matrix[3] <= 0 or not char.get('upright') or not all(math.isfinite(v) for v in box)
                            or box[0] < 0 or box[1] < 0 or box[2] > page.width or box[3] > page.height
                            or box[0] >= box[2] or box[1] >= box[3]):
                        raise ValueError('Unsupported glyph coordinates or orientation on this page')
                    glyphs.append({'id': f'{document_id}:{page_number}:glyph:{index}', 'text': char['text'],
                                   'bbox': box, 'provenance': {'engine': 'pdfplumber', 'object_index': index}})
                return {'document_id': document_id, 'page': page_number, 'width': page.width,
                        'height': page.height, 'page_id': f'{document_id}:{page_number}', 'coordinate_system': 'points from top-left', 'glyphs': glyphs}
        finally:
            pdf.close()
    except Exception as exc:
        return JSONResponse({'error': str(exc) if isinstance(exc, ValueError) else 'Unable to open this PDF'}, status_code=400)
