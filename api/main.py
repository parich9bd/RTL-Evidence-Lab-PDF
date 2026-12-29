"""Loopback-only API for the local document workspace."""
import io
import hashlib
import json

import pdfplumber
import pypdfium2 as pdfium
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from src.extract import extract_page

MAX_FILE = 10 * 1024 * 1024
MAX_PAGES = 30
ORIGINS = ["http://localhost:3000", "http://127.0.0.1:3000", "http://127.0.0.1:13000"]
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["POST"], allow_headers=["Content-Type"])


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
