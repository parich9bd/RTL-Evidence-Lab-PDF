"""Loopback-only API for the local document workspace."""
import io

import pdfplumber
import pypdfium2 as pdfium
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from src.extract import extract_page

MAX_FILE = 10 * 1024 * 1024
MAX_PAGES = 30
app = FastAPI()
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"], allow_methods=["POST"], allow_headers=["Content-Type"])


@app.post('/api/inspect')
async def inspect(request: Request):
    if request.headers.get('origin') not in (None, 'http://localhost:3000', 'http://127.0.0.1:3000'):
        return JSONResponse({'error': 'Invalid origin'}, status_code=403)
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > MAX_FILE:
            return JSONResponse({'error': 'PDF must be at most 10 MiB'}, status_code=413)
    if not data.startswith(b'%PDF-'):
        return JSONResponse({'error': 'Choose a PDF file'}, status_code=400)
    try:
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
                    digital = bool(page.chars)
                    cells = [{'value': c.value, 'header': c.header, 'status': c.status, 'bbox': c.bbox} for c in extract_page(page, 'geometry_v2')] if digital else []
                    pages.append({'index': i, 'width': page.width, 'height': page.height, 'source': 'digital' if digital else 'scanned', 'cells': cells})
            return {'pages': pages}
        finally:
            pdf.close()
    except Exception as exc:
        return JSONResponse({'error': str(exc) if isinstance(exc, ValueError) else 'Unable to open this PDF'}, status_code=400)
