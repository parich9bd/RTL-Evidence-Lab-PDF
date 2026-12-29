"""One-shot evaluation of the pre-registered Phase 07.3 protocol."""
import hashlib
import importlib.util
import json
import math
import platform
from pathlib import Path

import numpy as np
import pdfplumber
import sklearn

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
FREEZE_HASH = 'bc37eb5f7e9e30ec66a92b7054584938a95188b3d102fff18d027cdf33ed03c3'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def verify_freeze():
    path = HERE / 'freeze.json'
    if digest(path) != FREEZE_HASH:
        raise ValueError('freeze hash mismatch')
    freeze = read(path)
    for name, expected in freeze['files_sha256'].items():
        if digest(ROOT / name) != expected:
            raise ValueError(f'frozen input hash mismatch: {name}')
    if sklearn.__version__ != '1.7.2':
        raise ValueError('scikit-learn 1.7.2 required')
    return freeze


def load_experiment():
    spec = importlib.util.spec_from_file_location('phase073_frozen', ROOT / 'experiments/phase073/run.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_documents(exp):
    corpus = ROOT / 'fixtures/phase072'
    aggregate = read(corpus / 'aggregate.json')
    docs, manifests = [], []
    for member in aggregate['splits']['heldout']:
        path = (corpus / member['manifest']).resolve()
        if digest(path) != member['sha256']:
            raise ValueError(f'manifest hash mismatch: {path}')
        manifest = read(path)
        references = {d['id']: d for d in member['documents']}
        if manifest['split'] != 'heldout' or manifest['families'] != member['families'] or len(references) != len(member['documents']) or set(references) != {d['id'] for d in manifest['documents']}:
            raise ValueError('aggregate and manifest do not agree')
        renderer = 'ReportLab' if path.parent.name == 'phase071' else 'LibreOffice'
        manifests.append({'path': str(path.relative_to(ROOT)), 'sha256': digest(path)})
        for doc in manifest['documents']:
            pdf = path.parent / doc['pdf']
            ref = references[doc['id']]
            if doc['family'] not in manifest['families'] or (corpus / ref['pdf']).resolve() != pdf.resolve() or doc['sha256'] != ref['sha256'] or digest(pdf) != doc['sha256']:
                raise ValueError(f'PDF hash mismatch: {pdf}')
            docs.append((doc, pdf, renderer))
    assert len(docs) == 15 and len({d['id'] for d, _, _ in docs}) == 15
    assert len({d['family'] for d, _, _ in docs}) == 5
    assert sum(len(d['annotations']) for d, _, _ in docs) == 183
    other = {family for split in ('train', 'validation') for member in aggregate['splits'][split] for family in member['families']}
    assert not other & {d['family'] for d, _, _ in docs}
    return docs, manifests


class FrozenLogistic:
    def __init__(self, parameters):
        self.p = parameters

    def predict_proba(self, x):
        p = self.p
        z = ((x - np.array(p['scaler_mean'])) / np.array(p['scaler_scale'])) @ np.array(p['coefficients']) + p['intercept']
        probability = np.exp(-np.logaddexp(0., -z))
        return np.column_stack((1 - probability, probability))


def rows_for(records, missing, predictions, threshold):
    rows = []
    for r, (score, option) in zip(records, predictions):
        truth = r['truth']
        selected = option if option is not None and score >= threshold else None
        available = any(o['positive'] for o in r['options'])
        if truth and truth['label'] == 'table':
            outcome = 'correct' if selected and selected['positive'] else ('missing_candidate' if not available else ('wrong_assignment' if selected else 'abstention'))
        else:
            outcome = 'false_positive' if selected else 'correct_abstention'
        rows.append({'document':r['doc'], 'family':r['family'], 'renderer':r['renderer'], 'page':r['page'], 'value':r['value'], 'annotation_id':truth['id'] if truth else None, 'truth':truth, 'candidate_count':len(r['options']), 'correct_candidate_available':available, 'best_score':score, 'selected_header':selected['header'] if selected else None, 'correct_assignment':bool(selected and selected['positive']), 'outcome':outcome})
    for a in missing:
        rows.append({'document':a['document'], 'family':a['family'], 'renderer':a['renderer'], 'page':a['page_index'], 'value':a['value'], 'annotation_id':a['id'], 'truth':a, 'candidate_count':0, 'correct_candidate_available':False, 'best_score':None, 'selected_header':None, 'correct_assignment':False, 'outcome':'missing_token'})
    return rows


def main():
    freeze = verify_freeze()
    exp = load_experiment()
    if exp.FEATURES != freeze['feature_names']:
        raise ValueError('feature schema mismatch')
    # Exclusive marker makes accidental repeat evaluation impossible, including after failure.
    marker = HERE / 'evaluation-started.json'
    with marker.open('x', encoding='utf-8') as f:
        json.dump({'freeze_sha256':FREEZE_HASH, 'evaluator_sha256':digest(Path(__file__))}, f, indent=2)
        f.write('\n')
    docs, manifests = load_documents(exp)
    records, missing = [], []
    for doc, path, renderer in docs:
        observed, absent = exp.attach_truth(doc, exp.observe_pdf(path), renderer)
        records.extend(observed)
        missing.extend({'document':doc['id'], 'family':doc['family'], 'renderer':renderer, **a} for a in absent)
    results, predictions = {}, {}
    for name, estimator in [('logistic', FrozenLogistic(freeze['logistic'])), ('baseline', None)]:
        threshold = freeze[name]['threshold']
        pred = exp.predict(records, estimator)
        predictions[name] = rows_for(records, missing, pred, threshold)
        results[name] = {'threshold':threshold, 'overall':exp.metrics(records, missing, pred, threshold), 'by_family':exp.by_group(records, missing, pred, threshold, 'family'), 'by_renderer':exp.by_group(records, missing, pred, threshold, 'renderer')}
    provenance = {'freeze_sha256':FREEZE_HASH, 'evaluator_sha256':digest(Path(__file__)), 'source_commit':freeze['source_commit'], 'manifests':manifests, 'pdfs':[{'path':str(path.relative_to(ROOT)), 'sha256':digest(path)} for _, path, _ in docs], 'python':platform.python_version(), 'numpy':np.__version__, 'pdfplumber':pdfplumber.__version__, 'sklearn':sklearn.__version__}
    report = {'provenance':provenance, 'documents':len(docs), 'families':len({d['family'] for d, _, _ in docs}), 'annotations':sum(len(d['annotations']) for d, _, _ in docs), 'observed_numeric_tokens':len(records), 'candidate_recall':exp.recall_report(records, missing), 'models':results}
    for name, data in [('predictions.json', predictions), ('report.json', report)]:
        with (HERE / name).open('x', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            f.write('\n')
    print(json.dumps({k:v['overall'] for k,v in results.items()}, indent=2))


if __name__ == '__main__':
    main()
