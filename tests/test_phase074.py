"""Frozen inference and one-shot evaluation safeguards; never reopens held-out PDFs."""
import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / 'experiments/phase074/evaluate.py'
spec = importlib.util.spec_from_file_location('phase074', PATH)
eval074 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(eval074)


def test_frozen_inference_matches_sklearn_without_fit(monkeypatch):
    p = eval074.verify_freeze()['logistic']
    monkeypatch.setattr(LogisticRegression, 'fit', lambda *args, **kwargs: pytest.fail('must not fit'))
    monkeypatch.setattr(StandardScaler, 'fit', lambda *args, **kwargs: pytest.fail('must not fit'))
    scaler = StandardScaler()
    scaler.mean_ = np.array(p['scaler_mean'])
    scaler.scale_ = np.array(p['scaler_scale'])
    scaler.n_features_in_ = len(scaler.mean_)
    classifier = LogisticRegression()
    classifier.coef_ = np.array([p['coefficients']])
    classifier.intercept_ = np.array([p['intercept']])
    classifier.classes_ = np.array(p['classes'])
    classifier.n_features_in_ = len(scaler.mean_)
    x = np.array([p['scaler_mean'], np.array(p['scaler_mean']) + np.array(p['scaler_scale'])])
    np.testing.assert_allclose(eval074.FrozenLogistic(p).predict_proba(x), classifier.predict_proba(scaler.transform(x)), rtol=1e-14)


def test_frozen_data_and_artifacts_unchanged_and_no_second_run(monkeypatch):
    freeze = eval074.verify_freeze()
    outputs = [PATH.parent / name for name in ('freeze.json', 'evaluation-started.json', 'report.json', 'predictions.json')]
    before = {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in outputs}
    monkeypatch.setattr(eval074, 'load_documents', lambda *_: pytest.fail('held-out data must not be reopened'))
    with pytest.raises(FileExistsError):
        eval074.main()
    assert before == {p: hashlib.sha256(p.read_bytes()).hexdigest() for p in outputs}
    assert freeze['source_commit'].startswith('c93feb1')
    marker = json.loads(outputs[1].read_text())
    assert marker['evaluator_sha256'] == hashlib.sha256(PATH.read_bytes()).hexdigest()


def test_saved_predictions_reconcile_with_metrics():
    report = json.loads((PATH.parent / 'report.json').read_text())
    predictions = json.loads((PATH.parent / 'predictions.json').read_text())
    for name, rows in predictions.items():
        metrics = report['models'][name]['overall']
        tp = sum(row['correct_assignment'] for row in rows)
        fp = sum(bool(row['selected_header']) and not row['correct_assignment'] for row in rows)
        fn = sum(bool(row['truth'] and row['truth']['label'] == 'table') and not row['correct_assignment'] for row in rows)
        assert (tp, fp, fn) == (metrics['tp'], metrics['fp'], metrics['fn'])
        assert len(rows) == 183
