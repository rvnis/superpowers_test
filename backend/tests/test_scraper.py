import pytest
import httpx
from pathlib import Path
from unittest.mock import AsyncMock, patch, MagicMock

from app.services.scraper import parse_disclosure_list, fetch_disclosure_list, TdnetDisclosure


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


@pytest.mark.asyncio
async def test_fetch_disclosure_list_pagination_stops_on_empty_page():
    """Pagination stops when a page returns no data rows (empty page)."""
    sample_html = (Path(__file__).parent / "fixtures" / "tdnet_sample.html").read_text(encoding="utf-8")
    empty_html = "<html><body><table id='main-list-table'></table></body></html>"

    def make_response(html: str, status_code: int = 200) -> MagicMock:
        resp = MagicMock()
        resp.status_code = status_code
        resp.text = html
        resp.raise_for_status = MagicMock()
        return resp

    responses = [make_response(sample_html), make_response(empty_html)]
    response_iter = iter(responses)

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=lambda url, headers: next(response_iter))

    mock_client_ctx = MagicMock()
    mock_client_ctx.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client_ctx.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.scraper.httpx.AsyncClient", return_value=mock_client_ctx), \
         patch("app.services.scraper.asyncio.sleep", new_callable=AsyncMock):
        results = await fetch_disclosure_list("20260318")

    # Only the first page had data rows; the second (empty) page stops iteration
    assert len(results) == 3
    assert results[0].stock_code == "99010"
    assert results[2].stock_code == "56780"


@pytest.mark.asyncio
async def test_fetch_disclosure_list_pagination_404_stops_iteration():
    """Pagination stops immediately when a 404 response is received."""
    sample_html = (Path(__file__).parent / "fixtures" / "tdnet_sample.html").read_text(encoding="utf-8")

    def make_response(html: str, status_code: int = 200) -> MagicMock:
        resp = MagicMock()
        resp.status_code = status_code
        resp.text = html
        resp.raise_for_status = MagicMock()
        return resp

    responses = [make_response(sample_html), make_response("", status_code=404)]
    response_iter = iter(responses)

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=lambda url, headers: next(response_iter))

    mock_client_ctx = MagicMock()
    mock_client_ctx.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client_ctx.__aexit__ = AsyncMock(return_value=False)

    with patch("app.services.scraper.httpx.AsyncClient", return_value=mock_client_ctx), \
         patch("app.services.scraper.asyncio.sleep", new_callable=AsyncMock):
        results = await fetch_disclosure_list("20260318")

    # First page returned 3 disclosures; 404 on page 2 returns accumulated results
    assert len(results) == 3
