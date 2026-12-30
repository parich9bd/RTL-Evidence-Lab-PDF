import pytest
from experiments.phase082.scoring import match_regions, normalize_digits, score, to_pdf_region

B = (0, 0, 100, 100)
HEADERS = {('t', 'a'): (10, 70, 30, 80), ('t', 'b'): (40, 70, 60, 80)}


def annotation(**kw):
    return dict({'source_hash': 'hash', 'page_index': 0, 'text': '12', 'region': (10, 10, 20, 20),
                 'classification': 'table_cell', 'table_id': 't', 'row_id': 'r1', 'column_id': 'a'}, **kw)


def prediction(**kw):
    return dict({'source_hash': 'hash', 'page_index': 0, 'text': '12', 'region': (10, 10, 20, 20),
                 'header_region': HEADERS[('t', 'a')]}, **kw)


def test_correct_wrong_abstention_missing_and_non_table():
    for p, expected in [(prediction(), (1, 0, 0)), (prediction(header_region=HEADERS[('t', 'b')]), (0, 1, 1)),
                        (prediction(header_region=None), (0, 0, 1))]:
        c = score([annotation()], [p], HEADERS, B)['counts']
        assert (c['tp'], c['fp'], c['fn']) == expected
    assert score([annotation()], [], HEADERS, B)['counts']['fn'] == 1
    c = score([annotation(classification='non_table')], [prediction()], HEADERS, B)['counts']
    assert (c['tp'], c['fp'], c['fn']) == (0, 1, 0)


def test_fragments_and_coverage():
    s = score([annotation(classification='label_fragment')], [prediction()], HEADERS, B)
    assert s['counts']['fragment_assigned'] == 1 and s['counts']['fp'] == 0
    assert s['denominators']['label_fragments'] == 1 and s['metrics']['annotation_coverage'] == 1
    assert score([annotation(classification='label_fragment')], [], HEADERS, B)['counts']['fragment_missing'] == 1


def test_unicode_and_separators_exact():
    assert normalize_digits('١۲,३.4/5-6') == '12,3.4/5-6'
    assert match_regions([annotation(text='١۲,٣')], [prediction(text='12,3')], B)['pairs'] == [(0, 0)]
    assert match_regions([annotation(text='12,3')], [prediction(text='123')], B)['pairs'] == []


def test_source_page_and_mutual_uniqueness():
    for p in (prediction(source_hash='other'), prediction(page_index=1)):
        assert match_regions([annotation()], [p], B)['prediction_status'][0] == 'unmatched'
    m = match_regions([annotation()], [prediction(), prediction()], B)
    assert m['pairs'] == [] and list(m['prediction_status'].values()) == ['ambiguous', 'ambiguous']
    m = match_regions([annotation(), annotation(row_id='r2')], [prediction()], B)
    assert m['prediction_status'][0] == 'ambiguous'
    m = match_regions([annotation()], [prediction(), prediction(text='1')], B)
    assert m['pairs'] == [] and m['prediction_status'][0] == 'ambiguous'
    s = score([annotation()], [prediction(), prediction()], HEADERS, B)
    assert (s['counts']['fp'], s['counts']['fn']) == (2, 1)


def test_boundary_half_overlap_and_header_uniqueness():
    # Predicted centre lies on boundary; intersection is exactly half of each box.
    a = annotation(region=(10, 10, 20, 20))
    p = prediction(region=(15, 10, 25, 20))
    assert match_regions([a], [p], B)['pairs'] == [(0, 0)]
    assert not match_regions([a], [prediction(region=(15.01, 10, 25.01, 20))], B)['pairs']
    s = score([a], [prediction()], {**HEADERS, ('t', 'c'): HEADERS[('t', 'a')]}, B)
    assert s['details'][0]['header_status'] == 'ambiguous' and s['counts']['fp'] == s['counts']['fn'] == 1


def test_split_merged_invalid_and_unmatched_assignments():
    ps = [prediction(text='1'), prediction(text='123'), prediction(region=(0, 0, 0, 1)), prediction(region=(80, 80, 90, 90))]
    s = score([annotation()], ps, HEADERS, B)
    assert s['matching']['prediction_status'] == {0: 'split_or_merged', 1: 'split_or_merged', 2: 'invalid', 3: 'unmatched'}
    assert (s['counts']['fp'], s['counts']['fn']) == (4, 1)
    with pytest.raises(ValueError):
        score([annotation(region=(-1, 1, 4, 5))], [], HEADERS, B)
    assert score([annotation()], [prediction(header_region=(0, 0, 0, 1))], HEADERS, B)['details'][0]['header_status'] == 'invalid'


@pytest.mark.parametrize('rotation,box,expected', [
    (0, (10, 20, 30, 40), (10, 160, 30, 180)),
    (90, (160, 10, 180, 30), (10, 160, 30, 180)),
    (180, (70, 160, 90, 180), (10, 160, 30, 180)),
    (270, (20, 70, 40, 90), (10, 160, 30, 180)),
])
def test_coordinate_transform(rotation, box, expected):
    word = dict(zip(('x0', 'top', 'x1', 'bottom'), box))
    size = (100, 200) if rotation in (0, 180) else (200, 100)
    assert to_pdf_region(word, media_box=(0, 0, 100, 200), crop_box=(5, 5, 95, 195), rotation=rotation, page_size=size) == expected


def test_invalid_geometry():
    word = {'x0': 10, 'top': 20, 'x1': 30, 'bottom': 40}
    kwargs = dict(media_box=(0, 0, 100, 200), crop_box=(0, 0, 100, 200), rotation=0, page_size=(100, 200))
    for patch in ({'rotation': 45}, {'page_size': (200, 100)}, {'media_box': (1, 0, 100, 200)}, {'crop_box': (50, 0, 100, 200)}):
        with pytest.raises(ValueError):
            to_pdf_region(word, **(kwargs | patch))
    with pytest.raises(ValueError):
        to_pdf_region(word | {'x0': float('nan')}, **kwargs)


def test_transform_matches_pdfplumber_on_synthetic_rotated_pages(tmp_path):
    import pdfplumber
    from reportlab.pdfgen import canvas

    regions = []
    for rotation in (0, 90, 180, 270):
        path = tmp_path / f'{rotation}.pdf'
        size = (200, 100) if rotation in (90, 270) else (100, 200)
        pdf = canvas.Canvas(str(path), pagesize=size)
        pdf.setPageRotation(rotation)
        pdf.drawString(20, 100, '123')
        pdf.save()
        with pdfplumber.open(path) as document:
            page = document.pages[0]
            word = page.extract_words()[0]
            regions.append(to_pdf_region(word, media_box=(0, 0, 100, 200), crop_box=(0, 0, 100, 200),
                                         rotation=rotation, page_size=(page.width, page.height)))
    for region in regions[1:]:
        assert region == pytest.approx(regions[0])
