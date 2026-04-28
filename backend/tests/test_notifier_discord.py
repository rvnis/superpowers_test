from unittest.mock import patch, AsyncMock
import pytest
from app.services.notifier_discord import build_discord_payload, send_discord_notification


def test_build_discord_payload():
    watchlist_items = [
        {"stock_code": "72030", "stock_name": "トヨタ自動車", "title": "決算短信", "summary": {"revenue": "45兆円"}},
    ]
    stats = {"決算短信": 42, "業績予想": 15, "配当": 8, "その他": 23}
    payload = build_discord_payload("2026-03-18", watchlist_items, stats)
    assert "embeds" in payload
    assert len(payload["embeds"]) > 0


def test_build_discord_payload_no_watchlist():
    payload = build_discord_payload("2026-03-18", [], {"決算短信": 5})
    assert "embeds" in payload


@pytest.mark.asyncio
async def test_send_discord_notification():
    with patch("app.services.notifier_discord.httpx.AsyncClient") as mock_cls, \
         patch("app.services.notifier_discord.settings") as mock_settings:
        mock_settings.discord_webhook_url = "https://discord.com/api/webhooks/test"
        mock_client = AsyncMock()
        mock_client.post.return_value = AsyncMock(status_code=204)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_cls.return_value = mock_client
        await send_discord_notification({"embeds": []})
        mock_client.post.assert_called_once()
