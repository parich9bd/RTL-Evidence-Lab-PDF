import json
from pathlib import Path

from evaluation.phase06 import CORPUS, ROOT, digest, score
from src.extract import Cell


def test_frozen_corpus_and_extractor_hashes():
    manifest = json.loads((CORPUS / 'manifest.json').read_text())
    assert digest(ROOT / 'src/extract.py') == manifest['extractor_sha256']
    eligible = [doc for doc in manifest['documents'] if doc['eligible']]
    assert len(eligible) == 6 and sum(len(doc['regions']) for doc in eligible) == 72
    assert len([doc for doc in manifest['documents'] if not doc['eligible']]) == 1
    assert all(digest(CORPUS / 'pdf' / doc['file']) == doc['sha256'] for doc in manifest['documents'])
    assert all(len({region['id'] for region in doc['regions']}) == 12 for doc in eligible)


def test_region_matching_does_not_conflate_equal_values():
    truth = [{'id': 'a', 'bbox': [0, 0, 10, 10], 'header': 'Qty', 'value': '001'},
             {'id': 'b', 'bbox': [10, 0, 20, 10], 'header': 'Count', 'value': '001'}]
    cells = [Cell(1, (11, 1, 19, 9), '001', 'Qty', 'assigned'),
             Cell(1, (1, 1, 9, 9), '001', 'Qty', 'assigned')]
    counts, _ = score(cells, truth)
    assert counts['numeric_exact'] == 2 and counts['pairs'] == 1
    assert counts['missing'] == counts['extra'] == 0
