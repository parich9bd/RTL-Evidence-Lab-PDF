"""Local, single-user research viewer. Never expose this server to the network."""
import argparse
import base64
import io
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import pdfplumber
import pypdfium2 as pdfium
from src.extract import extract_page

STATIC = Path(__file__).parent / 'static'
MAX_FILE = 10 * 1024 * 1024
MAX_PAGES = 30


def inspect_pdf(data):
    pdf = pdfium.PdfDocument(data)
    pages = []
    try:
        if len(pdf) > MAX_PAGES:
            raise ValueError(f'PDF exceeds {MAX_PAGES} pages')
        with pdfplumber.open(io.BytesIO(data)) as source:
            for i, page in enumerate(source.pages):
                rendered = pdf[i]
                if rendered.get_rotation() != 0 or rendered.get_cropbox() != (0, 0, *rendered.get_size()):
                    raise ValueError('Rotated or cropped pages are not yet supported')
                if page.width * page.height > 2_000_000:
                    raise ValueError('Page dimensions exceed the viewer limit')
                image = rendered.render(scale=1.5).to_pil()
                buffer = io.BytesIO()
                image.save(buffer, 'PNG')
                digital = bool(page.chars)
                cells = [dict(value=cell.value, header=cell.header, status=cell.status,
                              bbox=cell.bbox) for cell in extract_page(page, 'geometry_v2')] if digital else []
                pages.append(dict(index=i, width=page.width, height=page.height,
                                  image=base64.b64encode(buffer.getvalue()).decode('ascii'),
                                  source='digital' if digital else 'scanned', cells=cells))
    finally:
        pdf.close()
    return pages


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, content, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Security-Policy', "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(content)

    def do_GET(self):
        files = {'/': ('index.html', 'text/html; charset=utf-8'),
                 '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
                 '/style.css': ('style.css', 'text/css; charset=utf-8')}
        if self.path not in files:
            self.respond(404, b'Not found', 'text/plain')
            return
        name, kind = files[self.path]
        self.respond(200, (STATIC / name).read_bytes(), kind)

    def do_POST(self):
        if self.path != '/api/inspect':
            self.respond(404, b'Not found', 'text/plain')
            return
        origin = self.headers.get('Origin', '')
        host = self.headers.get('Host', '')
        parsed = urlparse(origin)
        if parsed.scheme != 'http' or parsed.netloc != host or parsed.hostname not in ('127.0.0.1', 'localhost'):
            self.respond(403, b'Invalid origin', 'text/plain')
            return
        try:
            length = int(self.headers.get('Content-Length', '0'))
            if not 0 < length <= MAX_FILE:
                raise ValueError('PDF must be at most 10 MiB')
            data = self.rfile.read(length)
            if not data.startswith(b'%PDF-'):
                raise ValueError('Choose a PDF file')
            response = json.dumps({'pages': inspect_pdf(data)}, ensure_ascii=False).encode()
            self.respond(200, response, 'application/json; charset=utf-8')
        except Exception as exc:
            # PDF parser errors are intentionally not exposed to the browser.
            message = str(exc) if isinstance(exc, ValueError) else 'Unable to open this PDF'
            self.respond(400, json.dumps({'error': message}).encode(), 'application/json; charset=utf-8')


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', args.port), Handler)
    print(f'Open http://127.0.0.1:{server.server_port}', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == '__main__':
    main()
