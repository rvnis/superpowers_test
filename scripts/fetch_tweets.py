#!/usr/bin/env python3
"""Fetch tweets from monitored accounts and save to JSON.

Usage:
    python scripts/fetch_tweets.py                    # Fetch only
    python scripts/fetch_tweets.py --summarize        # Fetch + summarize with Claude API

Requires:
    TWITTER_API_KEY env var (TwitterAPI.io key)
    ANTHROPIC_API_KEY env var (only if --summarize)

Reads accounts from data/accounts.json, writes results to data/tweets.json and data/summaries.json.
"""

import argparse
import asyncio
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

# Add backend to path for imports
sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

DATA_DIR = Path(__file__).parent.parent / "data"
ACCOUNTS_FILE = DATA_DIR / "accounts.json"
TWEETS_FILE = DATA_DIR / "tweets.json"
SUMMARIES_FILE = DATA_DIR / "summaries.json"


def load_json(path: Path) -> list | dict:
    """Load JSON file, return empty list if not found."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return []


def save_json(path: Path, data: list | dict) -> None:
    """Save data to JSON file with pretty formatting."""
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, default=str),
        encoding="utf-8",
    )


async def fetch_tweets_for_account(username: str, api_key: str) -> list[dict]:
    """Fetch tweets from TwitterAPI.io for a single account."""
    import httpx

    headers = {"X-API-Key": api_key}
    tweets: list[dict] = []
    cursor = ""

    async with httpx.AsyncClient(timeout=30.0) as client:
        for _ in range(2):  # Max 2 pages
            params = {
                "userName": username,
                "cursor": cursor,
                "includeReplies": "false",
            }
            resp = await client.get(
                "https://api.twitterapi.io/twitter/user/last_tweets",
                headers=headers,
                params=params,
            )
            resp.raise_for_status()
            body = resp.json()
            data = body.get("data", body)

            for t in data.get("tweets", []):
                tweets.append({
                    "tweet_id": t["id"],
                    "text": t["text"],
                    "created_at": t.get("createdAt", ""),
                    "like_count": t.get("likeCount", 0),
                    "retweet_count": t.get("retweetCount", 0),
                    "reply_count": t.get("replyCount", 0),
                    "view_count": t.get("viewCount", 0),
                    "url": t.get("url", ""),
                    "author_name": t.get("author", {}).get("name", ""),
                    "author_username": t.get("author", {}).get("userName", username),
                })

            if not data.get("has_next_page"):
                break
            cursor = data.get("next_cursor", "")

    return tweets


def summarize_with_claude(username: str, tweets: list[dict]) -> str:
    """Summarize tweets using Claude API."""
    import anthropic

    tweet_text = "\n\n".join(
        f"[{t['created_at']}] (♥{t['like_count']} RT{t['retweet_count']})\n{t['text']}"
        for t in tweets
    )

    prompt = (
        f"以下は@{username}の最近のツイート一覧です。\n"
        "主なトピックと要点を日本語で簡潔にまとめてください。\n"
        "箇条書きで、重要度の高い順に並べてください。\n\n"
        f"{tweet_text[:12000]}"
    )

    client = anthropic.Anthropic()
    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )
    return response.content[0].text


async def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch tweets and optionally summarize")
    parser.add_argument("--summarize", action="store_true", help="Also summarize with Claude API")
    args = parser.parse_args()

    api_key = os.environ.get("TWITTER_API_KEY")
    if not api_key:
        print("ERROR: TWITTER_API_KEY env var is required")
        sys.exit(1)

    if args.summarize and not os.environ.get("ANTHROPIC_API_KEY"):
        print("ERROR: ANTHROPIC_API_KEY env var is required for --summarize")
        sys.exit(1)

    # Load accounts
    accounts = load_json(ACCOUNTS_FILE)
    if not accounts:
        print("No accounts in data/accounts.json. Add accounts first.")
        sys.exit(1)

    # Load existing data
    all_tweets: dict[str, list[dict]] = load_json(TWEETS_FILE) if TWEETS_FILE.exists() else {}
    all_summaries: dict[str, list[dict]] = load_json(SUMMARIES_FILE) if SUMMARIES_FILE.exists() else {}

    now = datetime.now(timezone.utc).isoformat()

    for account in accounts:
        username = account["username"]
        print(f"Fetching @{username}...")

        try:
            tweets = await fetch_tweets_for_account(username, api_key)
        except Exception as e:
            print(f"  ERROR: {e}")
            continue

        # Merge with existing tweets (deduplicate by tweet_id)
        existing_ids = {t["tweet_id"] for t in all_tweets.get(username, [])}
        new_tweets = [t for t in tweets if t["tweet_id"] not in existing_ids]

        if username not in all_tweets:
            all_tweets[username] = []
        all_tweets[username] = tweets + [
            t for t in all_tweets[username] if t["tweet_id"] not in {tw["tweet_id"] for tw in tweets}
        ]

        # Sort by created_at descending
        all_tweets[username].sort(key=lambda t: t["created_at"], reverse=True)

        # Keep max 200 tweets per account
        all_tweets[username] = all_tweets[username][:200]

        print(f"  {len(new_tweets)} new tweets ({len(tweets)} fetched total)")

        # Summarize if requested and there are new tweets
        if args.summarize and new_tweets:
            print(f"  Summarizing...")
            try:
                summary_text = summarize_with_claude(username, tweets[:40])
                if username not in all_summaries:
                    all_summaries[username] = []
                all_summaries[username].insert(0, {
                    "created_at": now,
                    "tweet_count": len(tweets),
                    "summary_text": summary_text,
                    "period_start": tweets[-1]["created_at"] if tweets else "",
                    "period_end": tweets[0]["created_at"] if tweets else "",
                })
                # Keep max 50 summaries per account
                all_summaries[username] = all_summaries[username][:50]
                print(f"  Summary created")
            except Exception as e:
                print(f"  Summary ERROR: {e}")

    # Save
    save_json(TWEETS_FILE, all_tweets)
    save_json(SUMMARIES_FILE, all_summaries)
    print(f"\nSaved to {TWEETS_FILE} and {SUMMARIES_FILE}")


if __name__ == "__main__":
    asyncio.run(main())
