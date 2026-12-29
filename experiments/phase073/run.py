"""Frozen train/validation-only numeric-header ranking experiment.

All candidate generation and features operate on PDF text and geometry alone.
Authored annotations are used only afterwards for supervision and scoring.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pdfplumber
import sklearn
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

ROOT = Path(__file__).resolve().parents[2]
CORPUS = ROOT / 'fixtures/phase072'
OUT = ROOT / 'experiments/phase073'
FEATURES = ['abs_left_gap_page', 'abs_center_gap_page', 'vertical_gap_page',
            'horizontal_overlap', 'header_width_page', 'header_word_count',
            'numeric_row_neighbours', 'numeric_column_neighbours',
            'header_column_support', 'closer_text_rows', 'candidate_is_below_title_band']
THRESHOLDS = [round(x/20, 2) for x in range(1, 20)]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def load_split(split):
    # This guard runs before opening even the aggregate manifest.
    if split not in ('train', 'validation'):
        raise ValueError('Phase 07.3 permits only train and validation')
    aggregate = read_json(CORPUS / 'aggregate.json')
    result = []
    for member in aggregate['splits'][split]:
        manifest_path = (CORPUS / member['manifest']).resolve()
        if digest(manifest_path) != member['sha256']:
            raise ValueError(f'manifest hash mismatch: {manifest_path}')
        manifest = read_json(manifest_path)
        references = {d['id']: d for d in member['documents']}
        if manifest['split'] != split or manifest['families'] != member['families'] or set(references) != {d['id'] for d in manifest['documents']}:
            raise ValueError('aggregate and manifest do not agree')
        renderer = 'ReportLab' if manifest_path.parent.name == 'phase071' else 'LibreOffice'
        for doc in manifest['documents']:
            path = manifest_path.parent / doc['pdf']
            ref = references[doc['id']]
            if doc['family'] not in manifest['families'] or (CORPUS / ref['pdf']).resolve() != path.resolve() or doc['sha256'] != ref['sha256'] or digest(path) != doc['sha256']:
                raise ValueError(f'PDF hash mismatch: {path}')
            result.append((doc, path, renderer))
    return result


def text_candidates(words):
    """Produce contiguous, nearby alphabetic word sequences on one visual line."""
    text = [w for w in words if any(c.isalpha() for c in w['text']) and not any(c.isdecimal() for c in w['text'])]
    lines = []
    for word in sorted(text, key=lambda w: (w['top'], w['x0'])):
        line = next((line for line in lines if abs(line[0]['top'] - word['top']) < 3), None)
        if line is None:
            lines.append([word])
        else:
            line.append(word)
    groups = []
    for line in lines:
        line.sort(key=lambda w: w['x0'])
        for start in range(len(line)):
            for end in range(start, min(start+5, len(line))):
                if end > start and line[end]['x0'] - line[end-1]['x1'] > 16:
                    break
                part = line[start:end+1]
                groups.append({'text': ' '.join(w['text'] for w in part),
                               'x0': part[0]['x0'], 'x1': part[-1]['x1'],
                               'top': min(w['top'] for w in part), 'bottom': max(w['bottom'] for w in part),
                               'word_count': len(part)})
    return groups


def overlap(a, b):
    return max(0., min(a['x1'], b['x1']) - max(a['x0'], b['x0'])) / max(1., a['x1']-a['x0'])


def features(number, header, numbers, candidates, width, height):
    dx = abs(number['x0']-header['x0'])/width
    centre = abs((number['x0']+number['x1']-header['x0']-header['x1'])/2)/width
    dy = max(0., number['top']-header['bottom'])/height
    row = sum(1 for n in numbers if n is not number and abs(n['top']-number['top']) < 3)
    col = sum(1 for n in numbers if n is not number and abs(n['x0']-number['x0']) < 12 and abs(n['top']-number['top']) < height*.4)
    support = sum(1 for n in numbers if n['top'] > header['bottom'] and n['top']-header['bottom'] < height*.4 and abs(n['x0']-header['x0']) < 12)
    between = len({round(c['top']/3) for c in candidates if header['bottom'] < c['top'] < number['top'] and abs(c['x0']-number['x0']) < 40})
    return [dx, centre, dy, overlap(number, header), (header['x1']-header['x0'])/width,
            header['word_count'], row, col, support, between, float(header['top'] > height*.08)]


def observe_pdf(path):
    """Inference interface: accepts only a PDF path, never annotations."""
    pages = []
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            words = page.extract_words(x_tolerance=3, y_tolerance=3, expand_ligatures=False)
            numbers = [dict(w) for w in words if w['text'].isdecimal()]
            candidates = text_candidates(words)
            items = []
            for number in numbers:
                options = []
                for header in candidates:
                    if header['bottom'] > number['top'] + .1 or number['top']-header['bottom'] > page.height*.5:
                        continue
                    if abs(number['x0']-header['x0']) > page.width*.3:
                        continue
                    options.append({'header': header, 'features': features(number, header, numbers, candidates, page.width, page.height)})
                items.append({'number': number, 'options': options})
            pages.append({'width': page.width, 'height': page.height, 'items': items})
    return pages


def pdf_box(obj, height):
    return [obj['x0'], height-obj['bottom'], obj['x1'], height-obj['top']]


def same_box(a, b):
    return all(abs(x-y) < .02 for x, y in zip(a, b))


def attach_truth(doc, pages, renderer):
    """Match observed objects to authored physical boxes after candidate creation."""
    annotations = doc['annotations']
    seen = set()
    records = []
    for pi, page in enumerate(pages):
        for item in page['items']:
            n = item['number']
            matches = [a for a in annotations if a['page_index'] == pi and a['value'] == n['text'] and same_box(a['bbox'], pdf_box(n, page['height']))]
            if len(matches) > 1:
                raise ValueError('ambiguous numeric annotation match')
            truth = matches[0] if matches else None
            if truth:
                if truth['id'] in seen:
                    raise ValueError('duplicate numeric annotation match')
                seen.add(truth['id'])
            options = []
            for option in item['options']:
                positive = bool(truth and truth['label'] == 'table' and same_box(truth['header_bbox'], pdf_box(option['header'], page['height'])))
                options.append({**option, 'positive': positive})
            if sum(o['positive'] for o in options) > 1:
                raise ValueError('ambiguous header candidate')
            records.append({'doc': doc['id'], 'family': doc['family'], 'renderer': renderer,
                            'page': pi, 'value': n['text'], 'truth': truth, 'options': options})
    missing = [a for a in annotations if a['id'] not in seen]
    return records, missing


def prepare(split):
    records, missing = [], []
    for doc, path, renderer in load_split(split):
        items, absent = attach_truth(doc, observe_pdf(path), renderer)
        records.extend(items)
        missing.extend({'document': doc['id'], 'family': doc['family'], 'renderer': renderer, **a} for a in absent)
    return records, missing


def matrices(records):
    x, y, groups = [], [], []
    for r in records:
        for o in r['options']:
            x.append(o['features']); y.append(int(o['positive'])); groups.append(r['family'])
    return np.asarray(x, dtype=float), np.asarray(y, dtype=int), np.asarray(groups)


def model(kind, parameter):
    if kind == 'logistic':
        return make_pipeline(StandardScaler(), LogisticRegression(C=parameter, max_iter=2000, random_state=7))
    if kind == 'tree':
        return DecisionTreeClassifier(max_leaf_nodes=parameter, min_samples_leaf=15, random_state=7, class_weight='balanced')
    raise ValueError(kind)


def baseline_score(features):
    dx, centre, dy, ov, width, words, row, col, support, between, lower = features
    return max(0., min(1., .30 + .16*min(row, 2) + .08*min(col, 3) + .10*min(support, 3) - 2*dx - 1.5*dy - .18*between))


def predict(records, estimator=None):
    all_options = [o for r in records for o in r['options']]
    if estimator is None:
        scores = [baseline_score(o['features']) for o in all_options]
    elif all_options:
        scores = estimator.predict_proba(np.asarray([o['features'] for o in all_options]))[:, 1]
    else:
        scores = []
    cursor = 0
    predictions = []
    for r in records:
        count = len(r['options'])
        local = scores[cursor:cursor+count]; cursor += count
        if count:
            index = int(np.argmax(local))
            predictions.append((float(local[index]), r['options'][index]))
        else:
            predictions.append((0., None))
    return predictions


def metrics(records, missing, predictions, threshold, include_examples=False):
    tp = fp = fn = non_table_fp = assigned = 0
    misses = []
    for r, (score, option) in zip(records, predictions):
        truth = r['truth']
        actual_pair = bool(truth and truth['label'] == 'table')
        selected = option if option is not None and score >= threshold else None
        correct = bool(selected and selected['positive'])
        assigned += bool(selected)
        tp += correct
        fp += bool(selected and not correct)
        fn += bool(actual_pair and not correct)
        non_table_fp += bool(selected and truth and truth['label'] == 'non-table')
        if include_examples and (selected and not correct or actual_pair and not correct):
            misses.append({'document':r['doc'], 'page':r['page'], 'value':r['value'], 'expected_header':truth['header_text'] if truth else None, 'predicted_header':selected['header']['text'] if selected else None, 'score':round(score, 4), 'correct_candidate_available':any(o['positive'] for o in r['options'])})
    fn += sum(a['label'] == 'table' for a in missing)
    precision = tp/(tp+fp) if tp+fp else 0.
    recall = tp/(tp+fn) if tp+fn else 0.
    f1 = 2*precision*recall/(precision+recall) if precision+recall else 0.
    total_tokens = len(records) + len(missing)
    return {'tp':tp,'fp':fp,'fn':fn,'precision':precision,'recall':recall,'f1':f1,
            'coverage': assigned/total_tokens if total_tokens else 0., 'assigned':assigned,
            'numeric_tokens':total_tokens, 'non_table_false_positives':non_table_fp,
            **({'examples':misses[:12]} if include_examples else {})}


def recall_report(records, missing):
    total = sum(bool(r['truth'] and r['truth']['label'] == 'table') for r in records) + sum(a['label'] == 'table' for a in missing)
    found = sum(any(o['positive'] for o in r['options']) for r in records)
    missing_candidates = [{'document': r['doc'], 'page': r['page'], 'value':r['value'], 'expected_header':r['truth']['header_text'], 'reason':'header_candidate_missing'} for r in records if r['truth'] and r['truth']['label'] == 'table' and not any(o['positive'] for o in r['options'])]
    missing_candidates += [{'document': a['document'], 'page':a['page_index'], 'value':a['value'], 'expected_header':a['header_text'], 'reason':'numeric_token_missing'} for a in missing if a['label'] == 'table']
    return {'found':found, 'total':total, 'recall':found/total if total else 0., 'missing':missing_candidates, 'missing_numeric_tokens':len(missing)}


def grouped_cv(records, missing, kind, params):
    # Split by family before fitting scaler and classifier. Missing tokens remain in scoring.
    families = sorted({r['family'] for r in records})
    cv = GroupKFold(n_splits=3)
    results = []
    for parameter in params:
        folds = []
        for train_i, test_i in cv.split(families, groups=families):
            train_f = {families[i] for i in train_i}; test_f = {families[i] for i in test_i}
            train = [r for r in records if r['family'] in train_f]
            test = [r for r in records if r['family'] in test_f]
            absent = [a for a in missing if a['family'] in test_f]
            x, y, _ = matrices(train)
            est = model(kind, parameter).fit(x, y)
            folds.append({'families':sorted(test_f), 'f1':metrics(test, absent, predict(test, est), .5)['f1']})
        results.append({'parameter':parameter, 'folds':folds, 'mean_f1':float(np.mean([f['f1'] for f in folds]))})
    best = max(results, key=lambda r: (r['mean_f1'], -r['parameter']))
    return best['parameter'], results


def by_group(records, missing, predictions, threshold, key):
    names = sorted({r[key] for r in records} | {a[key] for a in missing})
    result = {}
    for name in names:
        indices = [i for i, r in enumerate(records) if r[key] == name]
        rs = [records[i] for i in indices]
        ms = [a for a in missing if a[key] == name]
        result[name] = {'metrics':metrics(rs, ms, [predictions[i] for i in indices], threshold), 'candidate_recall':recall_report(rs, ms)}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', type=Path, default=OUT)
    args = parser.parse_args()
    if sklearn.__version__ != '1.7.2':
        raise RuntimeError(f'scikit-learn 1.7.2 required, found {sklearn.__version__}')
    train, train_missing = prepare('train')
    valid, valid_missing = prepare('validation')
    assert len({r['doc'] for r in train}) == 27 and len({r['doc'] for r in valid}) == 12
    assert len(train)+len(train_missing) == 303 and len(valid)+len(valid_missing) == 132
    assert not {r['family'] for r in train} & {r['family'] for r in valid}
    x, y, _ = matrices(train)
    comparisons = {}
    configurations = {'baseline': {'method':'fixed_geometry'}}
    for kind in ('baseline', 'logistic', 'tree'):
        if kind == 'baseline':
            est = None; cv = None
        else:
            parameter, cv = grouped_cv(train, train_missing, kind, [0.1, 1, 10] if kind == 'logistic' else [4, 8, 16])
            est = model(kind, parameter).fit(x, y)
            configurations[kind] = {'parameter':parameter, 'cv':cv, 'random_state':7, **({'min_samples_leaf':15, 'class_weight':'balanced'} if kind == 'tree' else {'scaling':'StandardScaler', 'max_iter':2000})}
            if kind == 'logistic':
                scaler, classifier = est.steps[0][1], est.steps[1][1]
                configurations[kind]['fitted'] = {'scaler_mean':scaler.mean_.tolist(), 'scaler_scale':scaler.scale_.tolist(), 'coefficients':classifier.coef_[0].tolist(), 'intercept':float(classifier.intercept_[0]), 'classes':classifier.classes_.tolist()}
            else:
                tree = est.tree_
                configurations[kind]['fitted'] = {'children_left':tree.children_left.tolist(), 'children_right':tree.children_right.tolist(), 'feature':tree.feature.tolist(), 'threshold':tree.threshold.tolist(), 'class_proportions':tree.value[:, 0, :].tolist(), 'classes':est.classes_.tolist()}
        pred = predict(valid, est)
        options = [(metrics(valid, valid_missing, pred, t), t) for t in THRESHOLDS]
        _, threshold = max(options, key=lambda pair: (pair[0]['f1'], pair[0]['precision'], -pair[1]))
        configurations[kind]['threshold'] = threshold
        comparisons[kind] = {'validation':metrics(valid, valid_missing, pred, threshold, True), 'by_family':by_group(valid, valid_missing, pred, threshold, 'family'), 'by_renderer':by_group(valid, valid_missing, pred, threshold, 'renderer')}
    selected = max(comparisons, key=lambda k: (comparisons[k]['validation']['f1'], comparisons[k]['validation']['precision'], -('baseline','logistic','tree').index(k)))
    input_manifests = {s: [{'path':m['manifest'], 'sha256':m['sha256']} for m in read_json(CORPUS / 'aggregate.json')['splits'][s]] for s in ('train', 'validation')}
    provenance = {'aggregate_sha256':digest(CORPUS / 'aggregate.json'), 'script_sha256':digest(Path(__file__)), 'input_manifests':input_manifests, 'numpy_version':np.__version__, 'sklearn_version':sklearn.__version__}
    report = {'provenance':provenance, 'protocol':'train and validation only; held-out manifests, PDFs and labels not read', 'train':{'documents':27,'families':9,'numeric_annotations':303,'candidate_recall':recall_report(train,train_missing)}, 'validation':{'documents':12,'families':4,'numeric_annotations':132,'candidate_recall':recall_report(valid,valid_missing)}, 'comparisons':comparisons, 'selected':selected, 'selection_rule':'validation F1, then precision, then baseline/logistic/tree order', 'threshold_grid':THRESHOLDS}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for filename, value in [('report.json', report), ('config.json', {'sklearn_version':sklearn.__version__, 'feature_names':FEATURES, 'models':configurations, 'selected':selected, 'threshold_grid':THRESHOLDS}), ('feature-schema.json', {'features':FEATURES, 'definitions': {
            'abs_left_gap_page':'absolute difference of left edges divided by page width',
            'abs_center_gap_page':'absolute horizontal centre distance divided by page width',
            'vertical_gap_page':'vertical distance from header bottom to token top divided by page height',
            'horizontal_overlap':'horizontal intersection divided by numeric token width',
            'header_width_page':'candidate width divided by page width',
            'header_word_count':'number of words in candidate',
            'numeric_row_neighbours':'other numeric words at approximately the same vertical position',
            'numeric_column_neighbours':'nearby numeric words with approximately aligned left edges',
            'header_column_support':'numeric words below and horizontally aligned with candidate',
            'closer_text_rows':'count of intervening text rows close to numeric left edge',
            'candidate_is_below_title_band':'candidate top exceeds 8% of page height'}, 'excluded':['document ID','family ID','renderer identity','annotation boxes','header labels or text identity','target-derived features'], 'candidate_source':'PDF text and geometry only', 'null_option':'abstain when no candidate score reaches threshold'})]:
        (args.output_dir / filename).write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(json.dumps({'selected':selected, 'candidate_recall': report['validation']['candidate_recall']['recall'], 'validation':{k:v['validation'] for k,v in comparisons.items()}}, ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
