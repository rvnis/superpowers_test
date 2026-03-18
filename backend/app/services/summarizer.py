import json

import anthropic

from app.config import settings


def get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


CATEGORY_PROMPTS = {
    "決算短信": (
        "以下の決算短信から、次の項目をJSON形式で抽出してください:\n"
        "- revenue (売上高), operating_profit (営業利益), ordinary_profit (経常利益), "
        "net_profit (純利益) — それぞれ金額と前年比\n"
        "- progress_rate (進捗率、わかれば)\n"
        "- key_points (会社コメントの要点、2-3文)\n"
    ),
    "業績予想": (
        "以下の業績予想修正から、次の項目をJSON形式で抽出してください:\n"
        "- before (修正前の数値), after (修正後の数値)\n"
        "- reason (修正理由の要約、1-2文)\n"
    ),
    "配当": (
        "以下の配当関連開示から、次の項目をJSON形式で抽出してください:\n"
        "- before (修正前配当額), after (修正後配当額)\n"
        "- payout_ratio (配当性向、わかれば)\n"
        "- reason (修正理由、1文)\n"
    ),
    "説明資料": (
        "以下の説明資料から、要点を3-5行の箇条書きでJSON形式にまとめてください:\n"
        "- key_points (箇条書きのリスト)\n"
    ),
}


def build_prompt(category: str, title: str, text: str) -> str:
    system = CATEGORY_PROMPTS.get(category, "以下の開示資料を簡潔に要約してJSON形式で返してください。")
    return f"{system}\n\n# {title}\n\n{text[:8000]}"


def summarize_disclosure(category: str, title: str, text: str) -> dict | None:
    client = get_client()
    prompt = build_prompt(category, title, text)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw_summary": raw}
