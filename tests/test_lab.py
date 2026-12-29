from dataclasses import replace

import pdfplumber
import pytest

from evaluation.run import FIXTURES, cases, score
from src.extract import Cell, extract, label


def test_corpus():
    corpus = list(cases())
    assert len(corpus) == 20
    assert {path for path, _, _ in corpus} == set((FIXTURES / "pdf").glob("*.pdf"))
    dev, held = [
        {path.stem.split("-")[0] for path, spec, _ in corpus if spec["split"] == split}
        for split in ("dev", "heldout")
    ]
    assert len(dev) == 3 and len(held) == 2 and dev.isdisjoint(held)


@pytest.mark.parametrize("path,spec,rows", list(cases()), ids=lambda v: getattr(v, "stem", None))
def test_visible_values_and_evidence(path, spec, rows):
    with pdfplumber.open(path) as pdf:
        assert len(pdf.pages) == 1
        page = pdf.pages[0]
        assert page.chars and not page.images
        assert all("(cid:" not in c["text"] for c in page.chars)
        for method in ("baseline", "geometry"):
            cells = extract(path, method)
            counts, _ = score(cells, spec, rows)
            assert counts["numbers"] == counts["expected"]
            assert counts["missing"] == counts["extra"] == 0
            for cell in cells:
                assert cell.page == 1
                assert page.crop(cell.bbox).extract_text() == cell.value
                assert (cell.header is None) == (cell.status == "abstain")


def test_sparse_row_preserves_column():
    path = FIXTURES / "pdf/dispatch-1.pdf"
    assert extract(path)[7].header == "Count"
    assert extract(path, "baseline")[6].status == "review"


def test_multiword_header():
    assert extract(FIXTURES / "pdf/stock-1.pdf")[0].header == "Item ID"


def test_unsupported_header():
    assert label([{"text": "ABC۱۲"}]) is None


def test_scoring_detects_duplicates_missing_and_script_changes():
    spec = {"widths": [100, 100], "headers": ["A", "B"]}
    cell = Cell(1, (21, 65, 50, 90), "۰۱", "A", "assigned")
    rows = [["۰۱", "01"]]
    counts, failures = score([cell, cell], spec, rows)
    assert counts["missing"] == counts["extra"] == counts["pairs"] == 1
    assert len(failures) == 2
    for wrong in ("01", "۱"):
        counts, _ = score([replace(cell, value=wrong)], spec, rows)
        assert counts["numbers"] == counts["pairs"] == 0
    counts, _ = score([replace(cell, page=2)], spec, rows)
    assert counts["extra"] == 1 and counts["missing"] == 2
