import json
import httpx
from app.config import settings

CATEGORY_COLORS = {
    "決算短信": 0x3498DB,
    "業績予想": 0xE67E22,
    "配当": 0x2ECC71,
    "説明資料": 0x9B59B6,
    "その他": 0x95A5A6,
}


def build_discord_payload(date_str: str, watchlist_items: list[dict], stats: dict[str, int]) -> dict:
    embeds = []
    if watchlist_items:
        watchlist_text = ""
        for item in watchlist_items:
            summary_text = json.dumps(item.get("summary", {}), ensure_ascii=False)[:200]
            watchlist_text += f"**【{item['stock_code']} {item['stock_name']}】{item['title']}**\n{summary_text}\n\n"
        embeds.append({"title": "⭐ ウォッチリスト銘柄", "description": watchlist_text[:4096], "color": 0xF1C40F})

    stats_text = " / ".join(f"{cat}: {count}件" for cat, count in stats.items())
    embeds.append({"title": f"📋 {date_str} 全銘柄サマリー", "description": stats_text or "本日の開示はありません", "color": 0x3498DB})
    return {"embeds": embeds}


async def send_discord_notification(payload: dict) -> None:
    if not settings.discord_webhook_url:
        return
    async with httpx.AsyncClient() as client:
        await client.post(settings.discord_webhook_url, json=payload, headers={"Content-Type": "application/json"})


def build_twitter_discord_payload(
    username: str, summary_text: str, tweet_count: int, period: str, web_url: str = ""
) -> dict:
    """Build Discord embed for a Twitter summary notification."""
    description = summary_text[:4096]
    embed = {
        "title": f"@{username} のツイート要約",
        "description": description,
        "color": 0x1DA1F2,
        "footer": {"text": f"{period} | {tweet_count}件のツイート"},
    }
    if web_url:
        embed["url"] = web_url
    return {"embeds": [embed]}
