"""Loopback-only API for the local document workspace."""
from api import accounts, documents, pdf_backend, release_preflight

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from api.pdf_backend import run_pdf
from api.pdf_process import PDFError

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
    if request.url.path.startswith(('/api/documents', '/api/account')):
        response.headers['Cache-Control'] = 'no-store'
    return response

app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"], allow_headers=["Content-Type", "X-Filename", "X-Filename-Encoded"], allow_credentials=True)


@app.on_event('startup')
def startup():
    if release_preflight.hosted_requested():
        gates = release_preflight.report()
        raise RuntimeError('Hosted mode is disabled; release preflight blocked: ' + ', '.join(
            name for name, result in gates.items() if result != 'valid'))
    try:
        pdf_backend.configuration()
    except PDFError as exc:
        raise RuntimeError(str(exc)) from exc
    documents.quota_configuration()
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
        return await run_pdf(bytes(data), 'inspect')
    except PDFError as exc:
        return JSONResponse({'error': str(exc)}, status_code=400)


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
        return await run_pdf(bytes(data), 'evidence', page_number)
    except PDFError as exc:
        return JSONResponse({'error': str(exc)}, status_code=400)
