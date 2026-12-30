"""Post-hoc inventory from saved results and words on two authorised pages only."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import pdfplumber

from experiments.phase082.scoring import _eligible, _intersection, normalize_digits, to_pdf_region
from experiments.phase083.diagnostics import extract_numeric_tokens, match_header_cell

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def diagnose(annotations, predictions, result, raw_words, headers):
    """Classify table-cell evidence without model execution or rescoring."""
    paired = {j: i for i, j in result['matching']['pairs']}
    inventory = []
    for j, a in enumerate(annotations):
        if a['classification'] != 'table_cell':
            continue
        relevant = []
        for word in raw_words:
            if _intersection(a['region'], word['region']) <= 0:
                continue
            target, text = normalize_digits(a['text']), normalize_digits(word['text'])
            if target == text or target in text or text in target:
                relevant.append(word)
        exact = [w for w in relevant if normalize_digits(w['text']) == normalize_digits(a['text'])]
        i = paired.get(j)
        if i is not None:
            token_issue = 'matched'
        elif any(not w['text'].isdecimal() and any(c in '.,٫٬/-' for c in w['text']) for w in exact):
            token_issue = 'separator_word_rejected_by_isdecimal'
        elif any(w['text'].isdecimal() for w in exact):
            token_issue = ('decimal_word_ambiguous' if result['matching']['annotation_status'][str(j)] == 'ambiguous'
                           else 'decimal_word_region_mismatch')
        elif exact or relevant:
            token_issue = 'embedded_or_fragmented_word'
        else:
            token_issue = 'no_overlapping_matching_word'
        candidate_issue = 'not_observed'
        candidate_evidence = []
        if i is not None:
            expected = (a['table_id'], a['column_id'])
            for c in predictions[i]['candidates']:
                if c['geometry_error']:
                    continue
                match = match_header_cell(c['region'], headers)
                if expected in match['eligible']:
                    candidate_evidence.append({'text': c['text'], 'region': c['region'],
                                               'diagnostic_status': match['status'],
                                               'eligible_cells': [list(k) for k in match['eligible']],
                                               'symmetric_match_expected': _eligible(c['region'], headers[expected])})
            unique = [c for c in candidate_evidence if c['diagnostic_status'] == 'matched']
            if any(c['symmetric_match_expected'] for c in unique):
                candidate_issue = 'symmetric_candidate_present'
            elif unique:
                candidate_issue = 'small_candidate_in_correct_cell'
            elif candidate_evidence:
                candidate_issue = 'ambiguous_overlapping_header_cells'
            else:
                candidate_issue = 'no_candidate_in_correct_cell'
        inventory.append({'annotation_id': a['id'], 'annotation_index': j, 'row_id': a['row_id'],
                          'column_id': a['column_id'], 'text': a['text'], 'region': a['region'],
                          'legacy_annotation_status': result['matching']['annotation_status'][str(j)],
                          'legacy_prediction_index': i, 'token_diagnosis': token_issue,
                          'candidate_diagnosis': candidate_issue, 'matching_raw_words': relevant,
                          'header_region': headers[(a['table_id'], a['column_id'])],
                          'correct_cell_candidates': candidate_evidence})
    return inventory


def main():
    rawpath = ROOT / 'experiments/phase082/predictions.json'
    reportpath = ROOT / 'experiments/phase082/report.json'
    manifestpath = ROOT / 'experiments/phase082/freeze.json'
    raw, report, manifest = (json.loads(p.read_text(encoding='utf-8')) for p in (rawpath, reportpath, manifestpath))
    pages = {}
    for config in manifest['pages']:
        pdfpath = ROOT / config['pdf']
        annotationpath = ROOT / config['annotation']
        if digest(pdfpath) != config['source_hash'] or digest(annotationpath) != config['annotation_hash']:
            raise ValueError('frozen input mismatch')
        page = raw[config['id']]
        with pdfplumber.open(pdfpath) as pdf:
            words = pdf.pages[config['page_index']].extract_words(x_tolerance=3, y_tolerance=3, expand_ligatures=False)
        raw_words = []
        for word in words:
            try:
                region = to_pdf_region(word, **page['geometry'])
            except ValueError:
                continue
            raw_words.append({'text': word['text'], 'region': list(region)})
        doc = json.loads(annotationpath.read_text(encoding='utf-8'))
        headers = {(doc['table_id'], key): col['header_region'] for key, col in doc['columns'].items()}
        # Candidate geometry is identical across saved methods; neither method is invoked.
        records = diagnose(page['annotations'], page['predictions']['logistic'],
                           report['pages'][config['id']]['logistic'], raw_words, headers)
        pages[config['id']] = {'inventory': records, 'raw_word_count': len(raw_words),
                               'experimental_token_count': len(extract_numeric_tokens(raw_words)),
                               'token_counts': dict(Counter(r['token_diagnosis'] for r in records)),
                               'candidate_counts': dict(Counter(r['candidate_diagnosis'] for r in records))}
    if sum(len(page['inventory']) for page in pages.values()) != 82:
        raise ValueError('unexpected inventory size')
    files = [rawpath, reportpath, manifestpath, ROOT/'docs/phase083-protocol.md',
             ROOT/'experiments/phase083/diagnostics.py', Path(__file__)]
    data = {'status': 'POST-HOC EXPLORATORY DIAGNOSIS, NOT MODEL EVALUATION',
            'inputs_sha256': {str(p.relative_to(ROOT)): digest(p) for p in files}, 'pages': pages}
    with (HERE / 'inventory.json').open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')
    print(json.dumps({key: {k: v for k, v in page.items() if k != 'inventory'} for key, page in pages.items()}, indent=2))


if __name__ == '__main__':
    main()
