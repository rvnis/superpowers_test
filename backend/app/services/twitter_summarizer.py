"""Summarize tweets using Claude API."""

from app.services.summarizer import get_client

TWEET_SUMMARY_PROMPT = (
    "以下は@{username}の最近のツイート一覧です。\n"
    "主なトピックと要点を日本語で簡潔にまとめてください。\n"
    "箇条書きで、重要度の高い順に並べてください。\n\n"
)

MAX_TWEET_TEXT_LENGTH = 12000


def build_tweet_summary_prompt(username: str, tweets: list[dict[str, str]]) -> str:
    """Build the prompt for tweet summarization."""
    header = TWEET_SUMMARY_PROMPT.format(username=username)
    body = "\n\n".join(
        f"[{t['timestamp']}] ({t['metrics']})\n{t['text']}"
        for t in tweets
    )
    return header + body[:MAX_TWEET_TEXT_LENGTH]


def summarize_tweets(username: str, tweets: list[dict[str, str]]) -> str:
    """Generate a summary of tweets using Claude API."""
    if not tweets:
        return ""

    prompt = build_tweet_summary_prompt(username, tweets)
    client = get_client()
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text
