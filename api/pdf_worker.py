"""PDF parser subprocess. This process is not a security sandbox."""
import sys
import os
import resource

# Apply limits before loading PDF libraries. Address-space limits are reliable here
# only on Linux; macOS does not enforce RLIMIT_AS consistently.
resource.setrlimit(resource.RLIMIT_CPU, (15, 16))
resource.setrlimit(resource.RLIMIT_FSIZE, (12 * 1024 * 1024, 12 * 1024 * 1024))
resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
if sys.platform.startswith('linux'):
    resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024, 1024 * 1024 * 1024))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import io
import hashlib
import json
import math
import pdfplumber
import pypdfium2 as pdfium
from src.extract import extract_page

MAX_PAGES = 30

def inspect(data):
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

def evidence(data, page_number):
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

def count(data):
    pdf = pdfium.PdfDocument(data)
    try:
        pages = len(pdf)
        if not 1 <= pages <= MAX_PAGES:
            raise ValueError('Invalid PDF or page count')
        return {'page_count': pages}
    finally:
        pdf.close()

def main():
    try:
        pipe_mode = sys.argv[1:] == ['--pipe']
        if sys.argv[1:] and not pipe_mode:
            raise ValueError('Invalid worker arguments')
        if pipe_mode:
            header = sys.stdin.buffer.readline(4097)
            if len(header) > 4096 or not header.endswith(b'\n'):
                raise ValueError('Invalid worker request')
            request = json.loads(header)
        else:
            request = json.loads(sys.stdin.buffer.read(4097))
        if (not isinstance(request, dict) or set(request) != {'operation', 'page'}
                or request['operation'] not in ('inspect', 'evidence', 'count')
                or type(request['page']) is not int):
            raise ValueError('Invalid worker request')
        if pipe_mode:
            data = sys.stdin.buffer.read(10 * 1024 * 1024 + 1)
        else:
            with open('input.pdf', 'rb') as source:
                data = source.read(10 * 1024 * 1024 + 1)
        if len(data) > 10 * 1024 * 1024 or not data.startswith(b'%PDF-'):
            raise ValueError('Invalid PDF')
        result = (inspect(data) if request['operation'] == 'inspect' else
                  evidence(data, request['page']) if request['operation'] == 'evidence' else count(data))
        response = {'ok': True, 'result': result}
    except Exception as exc:
        response = {'ok': False, 'error': str(exc) if isinstance(exc, ValueError) else 'Unable to open this PDF'}
    encoded = json.dumps(response, allow_nan=False, separators=(',', ':')).encode()
    if len(encoded) > 8 * 1024 * 1024:
        encoded = b'{"ok":false,"error":"PDF output exceeds limit"}'
    sys.stdout.buffer.write(encoded)

if __name__ == '__main__':
    main()
