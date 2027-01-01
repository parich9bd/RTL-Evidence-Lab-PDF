"""Phase 07.3 regression and held-out isolation checks."""
import builtins
import importlib.util
import io
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / 'experiments/phase073/run.py'
spec = importlib.util.spec_from_file_location('phase073', PATH)
exp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(exp)


def assert_reproduced(actual, expected, path=()):
    """Allow numerical solver round-off only in the fitted logistic parameters."""
    assert type(actual) is type(expected)
    if isinstance(expected, dict):
        assert actual.keys() == expected.keys()
        for key in expected:
            assert_reproduced(actual[key], expected[key], path + (key,))
    elif isinstance(expected, list):
        assert len(actual) == len(expected)
        for item, reference in zip(actual, expected):
            assert_reproduced(item, reference, path)
    elif isinstance(expected, float) and path in {
        ('models', 'logistic', 'fitted', 'coefficients'),
        ('models', 'logistic', 'fitted', 'intercept'),
    }:
        assert actual == pytest.approx(expected, rel=1e-10, abs=1e-12)
    else:
        assert actual == expected


def test_reproduction_comparison_is_strict():
    path = ('models', 'logistic', 'fitted', 'coefficients')
    assert_reproduced([1.0], [1.0 + 1e-12], path)
    with pytest.raises(AssertionError):
        assert_reproduced([1.0], [1.0 + 1e-12])
    for actual, expected in [({'value': 1.001}, {'value': 1.0}),
                             ({'value': 1}, {'value': 1.0}),
                             ({'other': 1}, {'value': 1}),
                             ([1, 2], [1])]:
        with pytest.raises(AssertionError):
            assert_reproduced(actual, expected)


def test_heldout_guard_runs_before_any_io(monkeypatch):
    monkeypatch.setattr(exp, 'read_json', lambda _: pytest.fail('guard must precede all manifest access'))
    for name in ('heldout', 'test', '../heldout', ''):
        with pytest.raises(ValueError, match='only train and validation'):
            exp.load_split(name)


def test_inference_has_no_annotation_input_and_frozen_candidate_recall():
    train, train_missing = exp.prepare('train')
    validation, validation_missing = exp.prepare('validation')
    assert len({r['family'] for r in train}) == 9
    assert len({r['family'] for r in validation}) == 4
    assert not {r['family'] for r in train} & {r['family'] for r in validation}
    report = json.loads((PATH.parent / 'report.json').read_text())
    assert exp.recall_report(train, train_missing) == report['train']['candidate_recall']
    assert exp.recall_report(validation, validation_missing) == report['validation']['candidate_recall']
    assert all(len(o['features']) == len(exp.FEATURES) for r in train+validation for o in r['options'])
    assert all(isinstance(v, (int, float)) for r in train+validation for o in r['options'] for v in o['features'])
    # No labels or manifests enter the observation API; changing annotations cannot
    # affect the observed candidates or features for this PDF.
    doc, pdf, renderer = exp.load_split('train')[0]
    observation = exp.observe_pdf(pdf)
    altered = dict(doc, annotations=[])
    exp.attach_truth(altered, observation, renderer)
    assert observation == exp.observe_pdf(pdf)
    assert set(exp.FEATURES).isdisjoint({'family', 'document', 'renderer', 'label', 'header_text', 'truth'})


def test_reproduce_without_opening_heldout(tmp_path, monkeypatch):
    aggregate = json.loads((exp.CORPUS / 'aggregate.json').read_text())
    heldout = set()
    for member in aggregate['splits']['heldout']:
        heldout.add((exp.CORPUS / member['manifest']).resolve())
        heldout.update((exp.CORPUS / doc['pdf']).resolve() for doc in member['documents'])
    normal_open, normal_io_open = builtins.open, io.open

    def checked(open_fn, file, *args, **kwargs):
        if isinstance(file, (str, bytes, Path)) and Path(file).resolve() in heldout:
            pytest.fail(f'held-out file accessed: {file}')
        return open_fn(file, *args, **kwargs)

    monkeypatch.setattr(builtins, 'open', lambda f, *a, **k: checked(normal_open, f, *a, **k))
    monkeypatch.setattr(io, 'open', lambda f, *a, **k: checked(normal_io_open, f, *a, **k))
    monkeypatch.setattr(sys, 'argv', [str(PATH), '--output-dir', str(tmp_path)])
    exp.main()
    for name in ('config.json', 'feature-schema.json', 'report.json'):
        assert_reproduced(json.loads((tmp_path / name).read_text()),
                          json.loads((PATH.parent / name).read_text()))
    report = json.loads((tmp_path / 'report.json').read_text())
    config = json.loads((tmp_path / 'config.json').read_text())
    assert config['selected'] == report['selected']
    assert config['sklearn_version'] == '1.7.2'
    assert exp.digest(PATH) == report['provenance']['script_sha256']
    for kind in ('logistic', 'tree'):
        for trial in config['models'][kind]['cv']:
            folds = [set(fold['families']) for fold in trial['folds']]
            assert len(folds) == 3 and all(not folds[i] & folds[j] for i in range(3) for j in range(i))
            assert len(set.union(*folds)) == 9
