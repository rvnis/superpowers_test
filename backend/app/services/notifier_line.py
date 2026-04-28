import json
import httpx
from app.config import settings

LINE_API_URL = "https://api.line.me/v2/bot/message/push"


def build_line_message(date_str: str, watchlist_items: list[dict], stats: dict[str, int]) -> str:
    lines = [f"📊 {date_str} 適時開示まとめ\n"]
    if watchlist_items:
        lines.append("⭐ ウォッチリスト銘柄")
        for item in watchlist_items:
            summary_text = json.dumps(item.get("summary", {}), ensure_ascii=False)[:150]
            lines.append(f"【{item['stock_code']} {item['stock_name']}】{item['title']}")
            lines.append(summary_text)
            lines.append("")
    lines.append("📋 全銘柄サマリー")
    for cat, count in stats.items():
        lines.append(f"  {cat}: {count}件")
    return "\n".join(lines)


async def send_line_notification(text: str) -> None:
    if not settings.line_channel_access_token or not settings.line_user_id:
        return
    payload = {"to": settings.line_user_id, "messages": [{"type": "text", "text": text[:5000]}]}
    async with httpx.AsyncClient() as client:
        await client.post(LINE_API_URL, json=payload, headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {settings.line_channel_access_token}",
        })


def build_twitter_line_message(
    username: str, summary_text: str, tweet_count: int, period: str, web_url: str = ""
) -> str:
    """Build LINE message for a Twitter summary notification."""
    lines = [
        f"🐦 @{username} のツイート要約",
        f"({period} / {tweet_count}件)",
        "",
        summary_text[:4500],
    ]
    if web_url:
        lines.append(f"\n🔗 {web_url}")
    return "\n".join(lines)
