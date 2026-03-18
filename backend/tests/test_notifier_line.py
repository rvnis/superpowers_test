from unittest.mock import patch, AsyncMock
import pytest
from app.services.notifier_line import build_line_message, send_line_notification


def test_build_line_message():
    watchlist_items = [
        {"stock_code": "72030", "stock_name": "トヨタ自動車", "title": "決算短信", "summary": {"revenue": "45兆円"}},
    ]
    stats = {"決算短信": 42}
    message = build_line_message("2026-03-18", watchlist_items, stats)
    assert "トヨタ自動車" in message
    assert "決算短信" in message


def test_build_line_message_no_watchlist():
    message = build_line_message("2026-03-18", [], {"決算短信": 5})
    assert "5件" in message


@pytest.mark.asyncio
async def test_send_line_notification():
    with patch("app.services.notifier_line.httpx.AsyncClient") as mock_cls, \
         patch("app.services.notifier_line.settings") as mock_settings:
        mock_settings.line_channel_access_token = "test_token"
        mock_settings.line_user_id = "test_user_id"
        mock_client = AsyncMock()
        mock_client.post.return_value = AsyncMock(status_code=200)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_cls.return_value = mock_client
        await send_line_notification("テスト通知")
        mock_client.post.assert_called_once()
