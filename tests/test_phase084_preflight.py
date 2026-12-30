import pytest
from experiments.phase084 import preflight


def test_frozen_corpus_preflight_without_text_extraction():
    assert preflight.preflight() == {'pages': 8, 'numeric_spans': 48,
                                     'class_counts': {'table_cell': 32, 'non_table': 8, 'label_fragment': 8}}


def test_frozen_file_tampering_is_rejected(monkeypatch):
    original = preflight.digest
    def modified(path):
        return '0' * 64 if path.name == 'stress01.pdf' else original(path)
    monkeypatch.setattr(preflight, 'digest', modified)
    with pytest.raises(ValueError, match='locked file hash mismatch'):
        preflight.preflight()
