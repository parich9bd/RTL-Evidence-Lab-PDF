"""Runner wiring uses synthetic records only."""
import pytest
from experiments.phase082 import run

GEOMETRY = {'media_box': [0, 0, 100, 100], 'crop_box': [0, 0, 100, 100], 'rotation': 0, 'page_size': [100, 100]}
FREEZE = {'logistic': {'threshold': .05}, 'baseline': {'threshold': .75}}


def word(text, x0, top, x1, bottom):
    return {'text': text, 'x0': x0, 'top': top, 'x1': x1, 'bottom': bottom}


def test_prediction_wiring_threshold_and_geometry(monkeypatch):
    option = {'header': word('A', 10, 20, 30, 30), 'features': [0] * 11}
    observation = {'width': 100, 'height': 100, 'items': [{'number': word('12', 10, 80, 20, 90), 'options': [option]}]}
    monkeypatch.setattr(run, 'FrozenLogistic', lambda _: object())
    monkeypatch.setattr(run.frozen, 'predict', lambda records, estimator: [(0.5, records[0]['options'][0])])
    result = run.predict_page(observation, GEOMETRY, 'abc', 2, FREEZE)
    assert result['logistic'][0]['region'] == [10, 10, 20, 20]
    assert result['logistic'][0]['header_region'] == [10, 70, 30, 80]
    assert result['baseline'][0]['header_region'] is None
    assert result['baseline'][0]['best_score'] == .5
    assert result['logistic'][0]['source_hash'] == 'abc'


def test_evaluation_missing_candidate_missing_observation_and_ranking():
    header_a, header_b = (10, 70, 30, 80), (40, 70, 60, 80)
    headers = {('t', 'a'): header_a, ('t', 'b'): header_b}
    def ann(i, region):
        return {'id': str(i), 'source_hash': 'hash', 'page_index': 0, 'text': str(i), 'region': region,
                'classification': 'table_cell', 'table_id': 't', 'row_id': str(i), 'column_id': 'a'}
    annotations = [ann(1, (10,10,20,20)), ann(2, (30,10,40,20)), ann(3, (50,10,60,20))]
    def p(i, region, options, chosen):
        return {'source_hash': 'hash', 'page_index': 0, 'text': str(i), 'region': region, 'header_region': chosen,
                'candidates': [{'region': box, 'geometry_error': None} for box in options]}
    predictions = [p(1, (10,10,20,20), [header_b], header_b), p(2, (30,10,40,20), [header_a, header_b], header_b)]
    result = run.evaluate(annotations, headers, predictions, (0,0,100,100))
    assert result['candidate_recall']['counts'] == {'missing_correct_candidate': 1, 'ranking_error': 1, 'missing_observation': 1}
    assert result['counts']['fp'] == 2 and result['counts']['fn'] == 3
    assert result['denominators']['assignments'] == 2
    assert run.aggregate([result, result])['counts']['fn'] == 6


def test_one_shot_write(tmp_path):
    p = tmp_path / 'marker.json'
    run.write_once(p, {'started': True})
    with pytest.raises(FileExistsError):
        run.write_once(p, {'started': False})
    assert 'true' in p.read_text()
