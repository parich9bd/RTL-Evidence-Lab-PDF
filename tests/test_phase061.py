import json
from pathlib import Path

from evaluation.phase06 import ROOT, digest


def test_fresh_manifest_locks_candidate_and_inputs():
    corpus = ROOT / 'fixtures/phase061'
    manifest = json.loads((corpus / 'manifest.json').read_text())
    assert manifest['v3_sha256'] == digest(ROOT / 'src/geometry_v3.py')
    assert manifest['extractor_sha256'] == digest(ROOT / 'src/extract.py')
    assert len(manifest['documents']) == 4
    assert sum(len(doc['regions']) for doc in manifest['documents']) == 47
    for doc in manifest['documents']:
        assert doc['eligible'] and doc['sha256'] == digest(corpus / 'pdf' / doc['file'])
