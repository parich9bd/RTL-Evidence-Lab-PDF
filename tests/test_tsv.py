from pathlib import Path
import pytest
from src.tsv import HEADER, TSVError, parse_tsv


def row(text='۰۰۱۲', *, level=5, x=10, width=20, conf='90.5'):
    return f'{level}\t1\t1\t1\t1\t1\t{x}\t20\t{width}\t10\t{conf}\t{text}'


def test_literal_quote_followed_by_records():
    sample = (Path(__file__).parent / 'data/quartz-tsv.txt').read_text()
    words = parse_tsv(sample, (1500, 556), (540, 200))
    assert words[0]['text'] == '"٩۱۲'
    assert len(words) == 2
    assert words[1]['text'] == '009101'
    assert '\n' not in words[0]['text']


def test_digit_strings_quotes_and_coordinates():
    words = parse_tsv(HEADER+'\n'+row('"۰۰۱۲')+'\n'+row('00042')+'\n', (200,100), (100,50))
    assert [w['text'] for w in words] == ['"۰۰۱۲', '00042']
    assert words[0]['bbox'] == (5,10,15,15)
    assert words[0]['confidence'] == 90.5


@pytest.mark.parametrize('bad', [
    '5\t1\t2', row(x=-1), row(width=0), row(conf='nan'), row(conf='101'),
    row(level=6), row(conf='-1'), row('text', level=4, conf='-1'),
    row('a\tb'),
])
def test_malformed_records_are_reported(bad):
    with pytest.raises(TSVError, match='line 2'):
        parse_tsv(HEADER+'\n'+bad+'\n', (200,100), (100,50))


def test_schema_checked():
    with pytest.raises(TSVError, match='line 1'):
        parse_tsv('bad header\n', (1,1), (1,1))
