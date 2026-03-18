from pathlib import Path
from app.services.scraper import parse_disclosure_list, TdnetDisclosure


def test_parse_disclosure_list():
    html = (Path(__file__).parent / "fixtures" / "tdnet_sample.html").read_text(encoding="utf-8")
    results = parse_disclosure_list(html)

    assert len(results) == 3
    first = results[0]
    assert isinstance(first, TdnetDisclosure)
    assert first.stock_code == "99010"
    assert first.stock_name.strip() == "テスト株式会社"
    assert first.title == "業績予想の修正に関するお知らせ"
    assert first.pdf_url == "https://www.release.tdnet.info/inbs/140120260318500001.pdf"
    assert first.doc_id == "140120260318500001"

    second = results[1]
    assert second.stock_code == "12340"
    assert second.doc_id == "140120260318500002"

    third = results[2]
    assert third.stock_code == "56780"
    assert third.doc_id == "140120260318500003"


def test_parse_disclosure_list_empty_html():
    results = parse_disclosure_list("<html><body></body></html>")
    assert results == []


def test_parse_disclosure_list_no_table():
    results = parse_disclosure_list("<html><body><div>no data</div></body></html>")
    assert results == []


def test_disclosure_time_parsing():
    html = (Path(__file__).parent / "fixtures" / "tdnet_sample.html").read_text(encoding="utf-8")
    results = parse_disclosure_list(html)
    first = results[0]
    assert first.disclosed_at is not None
    assert first.disclosed_at.hour == 15
    assert first.disclosed_at.minute == 30
