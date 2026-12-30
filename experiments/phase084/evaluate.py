"""One-shot comparison of two frozen extractors on locked synthetic pages."""
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path

import pdfplumber
import pypdfium2
import reportlab
from pdfminer.pdftypes import resolve_all

from experiments.phase073.run import text_candidates
from experiments.phase082.observer import observe_page
from experiments.phase082.scoring import match_regions, normalize_digits, to_pdf_region
from experiments.phase083.diagnostics import SEPARATORS, extract_numeric_tokens, match_header_cell
from experiments.phase084.characters import extract_character_tokens
from experiments.phase084.preflight import MANIFEST, ROOT, preflight

HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_once(path, obj):
    with path.open('x', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def geometry_for(page):
    attrs = page.page_obj.attrs
    return {'media_box': list(resolve_all(attrs['MediaBox'])),
            'crop_box': list(resolve_all(attrs.get('CropBox', attrs['MediaBox']))),
            'rotation': page.rotation, 'page_size': [page.width, page.height]}


def convert(obj, geometry):
    try:
        return list(to_pdf_region(obj, **geometry)), None
    except (ValueError, KeyError, TypeError) as exc:
        return [0, 0, 0, 0], str(exc)


def eligible_candidates(number, candidates, width, height, geometry):
    options = []
    for header in candidates:
        if header['bottom'] > number['top'] + .1 or number['top'] - header['bottom'] > height * .5:
            continue
        if abs(number['x0'] - header['x0']) > width * .3:
            continue
        region, error = convert(header, geometry)
        options.append({'header': header, 'region': region, 'geometry_error': error})
    return options


def observe(path, source_hash):
    """Both pipelines consume PDF content and page metadata only."""
    legacy_page = observe_page(path, 0)
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[0]
        geometry = geometry_for(page)
        if [legacy_page['width'], legacy_page['height']] != geometry['page_size']:
            raise ValueError('legacy observer geometry mismatch')
        words = page.extract_words(x_tolerance=3, y_tolerance=3, expand_ligatures=False, return_chars=True)
    candidates = text_candidates(words)
    records = {'legacy': [], 'character': []}
    for item in legacy_page['items']:
        number = item['number']
        region, error = convert(number, geometry)
        options = []
        for option in item['options']:
            box, problem = convert(option['header'], geometry)
            options.append({'header': option['header'], 'region': box, 'geometry_error': problem,
                            'features': option['features']})
        records['legacy'].append({'source_hash': source_hash, 'page_index': 0, 'text': number['text'],
                                  'region': region, 'geometry_error': error, 'number': number, 'candidates': options})
    for index, word in enumerate(words):
        try:
            tokens = extract_character_tokens([word], geometry=geometry)
        except (ValueError, KeyError, TypeError) as exc:
            tokens = [{'text': t['text'], 'region': [0, 0, 0, 0], 'ordering': 'ambiguous',
                       'ambiguity_reasons': ['invalid_geometry'], 'geometry_error': str(exc),
                       'start': t['start'], 'end': t['end'], 'fragmentation': 'unresolved_word_boundary'}
                      for t in extract_numeric_tokens([{'text': word['text']}])]
        for token in tokens:
            token['word_index'] = index
            number = token.get('display_region')
            options = eligible_candidates(number, candidates, *geometry['page_size'], geometry) if number else []
            records['character'].append({'source_hash': source_hash, 'page_index': 0, 'text': token['text'],
                                         'region': token['region'], 'token': token, 'candidates': options})
    # Save character evidence for all words, including words with no numeric token.
    raw_words = []
    for w in words:
        raw_words.append({k: w[k] for k in ('text', 'x0', 'x1', 'top', 'bottom', 'direction') if k in w} |
                         {'chars': [{k: c[k] for k in ('text', 'x0', 'x1', 'top', 'bottom', 'upright', 'fontname', 'size') if k in c} for c in w['chars']]})
    return {'geometry': geometry, 'words': raw_words, 'predictions': records}


def evaluate_page(spec, source_hash, observed):
    """Score saved observations against source-authored regions, without models."""
    truth = [{'source_hash': source_hash, 'page_index': 0, 'text': s['text'], 'region': s['region']} for s in spec['spans']]
    headers = spec['header_cells']
    results = {}
    for name, predictions in observed['predictions'].items():
        match = match_regions(truth, predictions, observed['geometry']['crop_box'])
        pairs = []
        for i, j in match['pairs']:
            if name == 'character' and predictions[i]['token']['ordering'] == 'ambiguous':
                match['prediction_status'][i] = 'ambiguous'
                match['annotation_status'][j] = 'ambiguous'
            else:
                pairs.append((i, j))
        match['pairs'] = pairs
        by_truth = {j: i for i, j in pairs}
        details = []
        for j, span in enumerate(spec['spans']):
            i = by_truth.get(j)
            status = match['annotation_status'][j]
            exact = i is not None and predictions[i]['text'] == span['text']
            available = None
            candidate_evidence = []
            if span['classification'] == 'table_cell' and i is not None:
                for candidate in predictions[i]['candidates']:
                    if candidate['geometry_error']:
                        continue
                    m = match_header_cell(candidate['region'], headers)
                    if m['status'] == 'matched' and m['identity'] == span['column_id']:
                        candidate_evidence.append({'text': candidate['header']['text'], 'region': candidate['region']})
                available = bool(candidate_evidence)
            details.append({'id': span['id'], 'annotation_index': j, 'text': span['text'], 'region': span['region'],
                            'classification': span['classification'], 'row_id': span['row_id'], 'column_id': span['column_id'],
                            'status': status, 'prediction_index': i, 'exact_unicode': exact,
                            'correct_cell_candidate_available': available, 'correct_candidates': candidate_evidence})
        results[name] = {'matching': match, 'details': details}
    return results


def summarise(pages):
    counts = Counter(); classes = {}; preservation = {k: Counter() for k in ('leading_zero', 'unicode_digits', 'separators')}
    prediction_status = Counter(); flags = Counter()
    for page in pages:
        for status in page['matching']['prediction_status'].values(): prediction_status[status] += 1
        for detail in page['details']:
            status = detail['status']; counts['spans'] += 1; counts[status] += 1
            counts['exact_unicode'] += detail['exact_unicode']
            entry = classes.setdefault(detail['classification'], Counter())
            entry['spans'] += 1; entry[status] += 1; entry['exact_unicode'] += detail['exact_unicode']
            if detail['classification'] == 'table_cell':
                counts['table_spans'] += 1
                counts['table_matched'] += status == 'matched'
                counts['correct_candidate_available'] += detail['correct_cell_candidate_available'] is True
            text = detail['text']; normalized = normalize_digits(text)
            categories = {'leading_zero': len(normalized) > 1 and normalized.startswith('0'),
                          'unicode_digits': any(c.isdecimal() and not c.isascii() for c in text),
                          'separators': any(c in SEPARATORS for c in text)}
            for k, applies in categories.items():
                if applies:
                    preservation[k]['spans'] += 1
                    preservation[k]['exact_unicode'] += detail['exact_unicode']
        flags.update(page['flags'])
    def complete(c):
        return {key: c[key] for key in ('spans', 'matched', 'unmatched', 'ambiguous', 'exact_unicode')}
    return {'counts': complete(counts), 'classification': {k: complete(v) for k, v in classes.items()},
            'prediction_status': {k: prediction_status[k] for k in ('matched', 'unmatched', 'ambiguous', 'invalid', 'split_or_merged')},
            'prediction_flags': dict(flags),
            'preservation': {k: {'authored_spans': v['spans'], 'exact_unicode_matched': v['exact_unicode']} for k, v in preservation.items()},
            'candidate_availability': {'available': counts['correct_candidate_available'], 'matched_table_spans': counts['table_matched'],
                                       'all_table_spans': counts['table_spans']}}


def main():
    if (HERE / 'evaluation-started.json').exists() or (HERE / 'evaluation-freeze.json').exists():
        raise FileExistsError('Phase 08.4b already frozen or started; no retry')
    preflight()
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    paths = [Path(__file__), ROOT/'tests/test_phase084_evaluate.py', ROOT/'docs/phase084b-run-protocol.md',
             ROOT/'experiments/phase084/preflight.py', MANIFEST]
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in paths}
    hashes.update(manifest['files_sha256'])
    freeze = {'protocol': 'Phase 08.4b synthetic extraction only', 'base_commit': 'c408422', 'files_sha256': hashes,
              'python': platform.python_version(), 'pdfplumber': pdfplumber.__version__,
              'pypdfium2': pypdfium2.PYPDFIUM_INFO.version, 'reportlab': reportlab.Version}
    write_once(HERE / 'evaluation-freeze.json', freeze)
    write_once(HERE / 'evaluation-started.json', {'freeze_sha256': digest(HERE / 'evaluation-freeze.json')})
    # Determine source paths from manifest, never the truth layout.
    paths = sorted(ROOT / p for p in manifest['files_sha256'] if p.startswith('fixtures/phase084/pdf/') and p.endswith('.pdf'))
    observations = {p.stem: observe(p, digest(p)) for p in paths}
    # Only now open source-authored labels for scoring.
    specs = json.loads((ROOT / manifest['layout']).read_text(encoding='utf-8'))
    results = {}
    for spec in specs:
        obs = observations[spec['id']]
        source_hash = manifest['files_sha256'][f"fixtures/phase084/pdf/{spec['id']}.pdf"]
        scored = evaluate_page(spec, source_hash, obs)
        for name in scored:
            predictions = obs['predictions'][name]
            flags = Counter()
            if name == 'character':
                flags['unresolved_word_boundary'] = sum(p['token']['fragmentation'] == 'unresolved_word_boundary' for p in predictions)
                flags['ambiguous_order'] = sum(p['token']['ordering'] == 'ambiguous' for p in predictions)
            scored[name]['flags'] = dict(flags)
        results[spec['id']] = {'renderer': spec['renderer'], 'methods': scored}
    summary = {}
    for name in ('legacy', 'character'):
        summary[name] = {'overall': summarise([r['methods'][name] for r in results.values()]),
                         'by_renderer': {renderer: summarise([r['methods'][name] for r in results.values() if r['renderer'] == renderer])
                                         for renderer in manifest['renderers']}}
    write_once(HERE / 'observations.json', observations)
    write_once(HERE / 'evaluation-report.json', {'pages': results, 'summary': summary})
    print(json.dumps(summary, indent=2))


if __name__ == '__main__': main()
