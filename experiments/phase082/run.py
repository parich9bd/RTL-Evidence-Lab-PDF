"""One-shot, two-page exploratory evaluation; see phase082-exploratory.md."""
import hashlib
import json
import platform
from collections import Counter
from pathlib import Path

import numpy as np
import pdfplumber
import sklearn
from pdfminer.pdftypes import resolve_all

from experiments.phase073 import run as frozen
from experiments.phase074.evaluate import FrozenLogistic, verify_freeze
from experiments.phase082.observer import observe_page
from experiments.phase082.scoring import _eligible, score, to_pdf_region

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
PAGES = [
    {'id': 'persian_rezaeian_2012_p7', 'pdf': 'tmp/phase081/sources/brieflands-76899.pdf', 'page_index': 6,
     'source_hash': '12cf5219473f9cf1f7425fb1f620872a826b0d62c32b599e9f28e633a02424b1',
     'annotation': 'fixtures/phase081/persian_rezaeian_2012_p7-candidate.json', 'annotation_hash': 'a53065bfa14815d10fd0f4a2e81e85b4b530b6b7fdbd143db246fc4d51223498'},
    {'id': 'english_cdc_nndss_2023_p1', 'pdf': 'tmp/phase081/sources/cdc-251097.pdf', 'page_index': 0,
     'source_hash': '12ea35fc4fe1b7c228d6b13c5ef9c9f2e689d44adf4c1f1056a072268f61dd16',
     'annotation': 'fixtures/phase081/english_cdc_nndss_2023_p1-candidate.json', 'annotation_hash': '88b1a84e0506a0525301688ca238d3301bdb836b6c02f7e0c3e77d93ddc9312f'},
]
EXTRA = {'fixtures/phase081/persian-proposed-regions.csv': '61491688c5fe4073803d49e1d0b968763788d0c3fc3ebea29edd9b2c4b4ce338',
         'output/pdf/phase081-annotation-review-pack.pdf': '52013b0a0a8a0300b6b1e64fd283460c07c546f96c5db64847a6d4d777e7e799'}
INVALID = [0, 0, 0, 0]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_once(path, data):
    with path.open('x', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
        f.write('\n')


def page_geometry(path, index):
    # Metadata only; no page content or annotation is used for prediction.
    with pdfplumber.open(path) as pdf:
        page = pdf.pages[index]
        attrs = page.page_obj.attrs
        media = list(resolve_all(attrs['MediaBox']))
        crop = list(resolve_all(attrs.get('CropBox', attrs['MediaBox'])))
        return {'media_box': media, 'crop_box': crop, 'rotation': page.rotation,
                'page_size': [page.width, page.height]}


def converted(obj, geometry):
    try:
        return list(to_pdf_region(obj, **geometry)), None
    except (ValueError, KeyError, TypeError) as exc:
        return INVALID[:], str(exc)


def predict_page(observation, geometry, source_hash, page_index, freeze):
    """Produce both models' predictions from observer output alone."""
    if list(observation[k] for k in ('width', 'height')) != geometry['page_size']:
        raise ValueError('observer and PDF geometry disagree')
    records = [{'options': item['options']} for item in observation['items']]
    result = {}
    for name, estimator in [('logistic', FrozenLogistic(freeze['logistic'])), ('baseline', None)]:
        ranked = frozen.predict(records, estimator)
        predictions = []
        for item, (value, selected) in zip(observation['items'], ranked):
            number, error = converted(item['number'], geometry)
            options = []
            for option in item['options']:
                region, problem = converted(option['header'], geometry)
                options.append({'text': option['header']['text'], 'region': region,
                                'geometry_error': problem, 'features': option['features']})
            index = next((i for i, option in enumerate(item['options']) if option is selected), None)
            assigned = index is not None and value >= freeze[name]['threshold']
            predictions.append({'source_hash': source_hash, 'page_index': page_index,
                                'text': item['number']['text'], 'region': number, 'geometry_error': error,
                                'header_region': options[index]['region'] if assigned else None,
                                'selected_index': index if assigned else None, 'best_index': index,
                                'best_score': value, 'candidates': options})
        result[name] = predictions
    return result


def annotations_for(doc, config, geometry):
    if (doc['sha256'] != config['source_hash'] or doc['page_index'] != config['page_index']
            or doc['rotation'] != geometry['rotation'] or doc['crop_box'] != geometry['crop_box']
            or doc['page_size'] != geometry['page_size']):
        raise ValueError('annotation metadata differs from verified source geometry')
    annotations = []
    for a in doc['annotations']:
        classification = {'non_table': 'non_table', 'table_cell': 'table_cell',
                          'table_row_label': 'label_fragment'}[a['classification']]
        annotations.append({'id': a['id'], 'source_hash': config['source_hash'], 'page_index': config['page_index'],
                            'text': a['encoded_text'], 'region': a['region'], 'classification': classification,
                            'table_id': a['table_id'], 'row_id': a['row_id'], 'column_id': a['column_id']})
    headers = {(doc['table_id'], key): col['header_region'] for key, col in doc['columns'].items()}
    return annotations, headers


def evaluate(annotations, headers, predictions, bounds):
    result = score(annotations, predictions, headers, bounds)
    paired = {j: i for i, j in result['matching']['pairs']}
    counts = Counter()
    evidence = []
    for j, a in enumerate(annotations):
        if a['classification'] != 'table_cell':
            continue
        i = paired.get(j)
        if i is None:
            category = 'missing_observation'
        else:
            p = predictions[i]
            # Same unique physical-header rule as the scorer, for every option.
            correct = (a['table_id'], a['column_id'])
            def identity(candidate):
                b = candidate['region']
                if candidate['geometry_error']:
                    return None
                found = [key for key, region in headers.items() if _eligible(b, region)]
                return found[0] if len(found) == 1 else None
            available = any(identity(c) == correct for c in p['candidates'])
            if not available:
                category = 'missing_correct_candidate'
            elif result['details'][i]['outcome'] == 'correct':
                category = 'correct'
            elif p['header_region'] is None:
                category = 'abstention_with_candidate'
            else:
                category = 'ranking_error'
        counts[category] += 1
        evidence.append({'annotation_index': j, 'annotation_id': a['id'], 'row_id': a['row_id'],
                         'column_id': a['column_id'], 'token': a['text'], 'region': a['region'],
                         'expected_header_region': headers[(a['table_id'], a['column_id'])],
                         'prediction_index': i, 'candidate_outcome': category})
    tp, fp, fn = (result['counts'][x] for x in ('tp', 'fp', 'fn'))
    result['metrics']['f1'] = 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None
    result['denominators']['assignments'] = sum(p['header_region'] is not None for p in predictions)
    result['non_table_fp'] = sum(d['outcome'] == 'non_table_assignment' for d in result['details'])
    result['candidate_recall'] = {'counts': dict(counts), 'denominator': len(evidence),
                                  'available': sum(counts[x] for x in ('correct', 'ranking_error', 'abstention_with_candidate')),
                                  'evidence': evidence}
    return result


def aggregate(results):
    counts = Counter(); denoms = Counter(); candidates = Counter()
    for r in results:
        counts.update(r['counts']); denoms.update(r['denominators']); candidates.update(r['candidate_recall']['counts'])
    tp, fp, fn = (counts[x] for x in ('tp', 'fp', 'fn'))
    return {'counts': dict(counts), 'denominators': dict(denoms), 'candidate_outcomes': dict(candidates),
            'non_table_fp': sum(r['non_table_fp'] for r in results),
            'metrics': {'precision': tp/(tp+fp) if tp+fp else None, 'recall': tp/(tp+fn) if tp+fn else None,
                        'f1': 2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None,
                        'annotation_coverage': denoms['matched_annotations']/denoms['annotations'] if denoms['annotations'] else None}}


def main():
    if (HERE / 'evaluation-started.json').exists() or (HERE / 'freeze.json').exists():
        raise FileExistsError('Phase 08.2c already started or frozen; do not retry')
    freeze = verify_freeze()
    if frozen.FEATURES != freeze['feature_names']:
        raise ValueError('frozen feature schema mismatch')
    files = {str(Path(__file__).relative_to(ROOT)): digest(Path(__file__))}
    for path in ['experiments/phase082/observer.py', 'experiments/phase082/scoring.py', 'experiments/phase074/evaluate.py',
                 'experiments/phase074/freeze.json', 'docs/phase082-scoring.md', 'docs/phase081-freeze.md',
                 'docs/phase081-region-protocol.md', 'tests/test_phase082_runner.py']:
        files[path] = digest(ROOT / path)
    files.update(freeze['files_sha256'])
    for path, expected in EXTRA.items():
        if digest(ROOT / path) != expected: raise ValueError('frozen artefact mismatch: ' + path)
        files[path] = expected
    for config in PAGES:
        for path, expected in ((config['pdf'], config['source_hash']), (config['annotation'], config['annotation_hash'])):
            if digest(ROOT / path) != expected: raise ValueError('input hash mismatch: ' + path)
            files[path] = expected
    manifest = {'status': 'TWO-PAGE AI-REVIEWED EXPLORATORY PILOT', 'base_commit': '574ea1b',
                'files_sha256': files, 'pages': PAGES, 'python': platform.python_version(),
                'numpy': np.__version__, 'pdfplumber': pdfplumber.__version__, 'sklearn': sklearn.__version__,
                'thresholds': {name: freeze[name]['threshold'] for name in ('logistic', 'baseline')}}
    write_once(HERE / 'freeze.json', manifest)
    write_once(HERE / 'evaluation-started.json', {'freeze_sha256': digest(HERE / 'freeze.json')})
    raw, page_results = {}, {}
    for config in PAGES:
        path = ROOT / config['pdf']
        geometry = page_geometry(path, config['page_index'])
        observation = observe_page(path, config['page_index'])
        predictions = predict_page(observation, geometry, config['source_hash'], config['page_index'], freeze)
        raw[config['id']] = {'geometry': geometry, 'predictions': predictions}
    # Both pages' predictions are fixed before any annotation is parsed.
    for config in PAGES:
        page = raw[config['id']]
        doc = json.loads((ROOT / config['annotation']).read_text(encoding='utf-8'))
        annotations, headers = annotations_for(doc, config, page['geometry'])
        page['annotations'] = annotations
        page_results[config['id']] = {name: evaluate(annotations, headers, pred, page['geometry']['crop_box']) for name, pred in page['predictions'].items()}
    report = {'pages': page_results, 'aggregate': {name: aggregate([r[name] for r in page_results.values()]) for name in ('logistic', 'baseline')}}
    write_once(HERE / 'predictions.json', raw)
    write_once(HERE / 'report.json', report)
    print(json.dumps(report['aggregate'], indent=2))


if __name__ == '__main__':
    main()
