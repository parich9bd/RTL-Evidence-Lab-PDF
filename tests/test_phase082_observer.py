"""Synthetic page-scoping regressions against the frozen observer."""
import pytest
from pdfplumber.page import Page
from reportlab.pdfgen import canvas

from experiments.phase073.run import observe_pdf
from experiments.phase082.observer import observe_page


@pytest.fixture
def multipage_pdf(tmp_path):
    path = tmp_path / 'pages.pdf'
    pdf = canvas.Canvas(str(path), pagesize=(300, 400), pageCompression=0)
    for index in range(3):
        if index == 1:
            pdf.setCropBox((20, 30, 260, 360))
        if index == 2:
            pdf.setPageRotation(90)
        pdf.drawString(70, 300, 'Total')
        pdf.drawString(70, 270, str(100 + index))
        pdf.showPage()
    pdf.save()
    return path


@pytest.mark.parametrize('index', [0, 1, 2])
def test_selected_page_matches_legacy_and_only_extracts_that_page(multipage_pdf, monkeypatch, index):
    expected = observe_pdf(multipage_pdf)[index]
    assert expected['items']
    if index != 2:
        assert expected['items'][0]['options']
    extracted = []
    original = Page.extract_words

    def tracked(page, *args, **kwargs):
        extracted.append(page.page_number)
        return original(page, *args, **kwargs)

    monkeypatch.setattr(Page, 'extract_words', tracked)
    assert observe_page(multipage_pdf, index) == expected
    assert extracted == [index + 1]


def test_rotated_and_cropped_fixture_has_distinct_page_geometry(multipage_pdf):
    import pdfplumber

    with pdfplumber.open(multipage_pdf) as pdf:
        assert pdf.pages[1].cropbox != pdf.pages[1].mediabox
        assert pdf.pages[2].rotation == 90


@pytest.mark.parametrize('index', [-1, 3, 100])
def test_page_index_out_of_range(multipage_pdf, index):
    with pytest.raises(IndexError, match='page_index'):
        observe_page(multipage_pdf, index)


@pytest.mark.parametrize('index', [True, False, 1.0, '1', None])
def test_page_index_requires_integer(multipage_pdf, index):
    with pytest.raises(TypeError, match='page_index'):
        observe_page(multipage_pdf, index)
