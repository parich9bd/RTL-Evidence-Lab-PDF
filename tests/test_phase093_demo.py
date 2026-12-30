"""Checks against authored synthetic labels, not a document accuracy benchmark."""
import json
from pathlib import Path

from fastapi.testclient import TestClient
from api.main import app

ROOT = Path(__file__).resolve().parents[1]


def test_demo_contains_authored_glyphs_in_authored_regions():
    pdf = (ROOT / 'fixtures/phase093/demo.pdf').read_bytes()
    truth = json.loads((ROOT / 'fixtures/phase093/truth.json').read_text())
    client = TestClient(app)
    for expected in truth['pages']:
        response = client.post(f"/api/evidence/{expected['page']}", content=pdf)
        assert response.status_code == 200
        for label in ('value', 'header'):
            x0, y0, x1, y1 = expected[f'{label}_region']
            selected = [g for g in response.json()['glyphs'] if g['bbox'][0] >= x0 and g['bbox'][1] >= y0 and g['bbox'][2] <= x1 and g['bbox'][3] <= y1]
            assert ''.join(g['text'] for g in selected) == expected[label]
