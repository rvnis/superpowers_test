# Twitter Summarizer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add periodic tweet fetching and AI summarization for monitored X (Twitter) accounts, with a public web UI, admin management, and Discord/LINE notifications.

**Architecture:** Extend the existing FastAPI + Next.js TDNET app. Add three DB tables (TwitterAccount, TwitterTweet, TwitterSummary + join table), a new router for Twitter endpoints, a scheduled job using APScheduler, and new Next.js pages. Reuse existing twitter_fetcher.py, summarizer.py, and notification services.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy, APScheduler, TwitterAPI.io, Claude API (anthropic SDK), Next.js 14, TypeScript, Tailwind CSS

**Spec:** `docs/superpowers/specs/2026-03-28-twitter-summarizer-design.md`

---

## File Structure

```
backend/
  app/
    models.py                          # Modify: add TwitterAccount, TwitterTweet, TwitterSummary, TwitterSummaryTweet
    schemas.py                         # Modify: add Twitter-related Pydantic schemas
    config.py                          # Modify: add twitter_admin_token, twitter_fetch_interval_hours
    main.py                            # Modify: no changes needed (twitter router already registered)
    scheduler.py                       # Modify: add twitter_fetch_summarize_job, register in configure_scheduler
    routers/
      twitter.py                       # Rewrite: replace ad-hoc endpoints with DB-backed CRUD + summaries
    services/
      twitter_fetcher.py               # No changes (reuse as-is)
      twitter_summarizer.py            # Create: tweet summarization logic using Claude API
      notifier_discord.py              # Modify: add build_twitter_discord_payload function
      notifier_line.py                 # Modify: add build_twitter_line_message function
  tests/
    test_twitter_models.py             # Create: model relationship tests
    test_twitter_summarizer.py         # Create: summarization service tests
    test_twitter_router.py             # Create: API endpoint tests
frontend/
  src/
    app/
      layout.tsx                       # Modify: add Twitter nav link
      twitter/
        page.tsx                       # Create: main Twitter summary page
        [username]/
          page.tsx                     # Create: per-account summary history
    components/
      twitter-summary-card.tsx         # Create: summary display card
      twitter-account-manager.tsx      # Create: admin add/delete UI
    lib/
      api.ts                           # Modify: add Twitter API functions
```

---

## Task 1: Configuration & Data Models

**Files:**
- Modify: `backend/app/config.py`
- Modify: `backend/app/models.py`
- Create: `backend/tests/test_twitter_models.py`

- [ ] **Step 1: Write failing tests for Twitter models**

```python
# backend/tests/test_twitter_models.py
from datetime import datetime, timezone

from app.models import TwitterAccount, TwitterTweet, TwitterSummary, TwitterSummaryTweet


def test_twitter_account_creation(db_session):
    account = TwitterAccount(username="paurooteri", display_name="パウロ")
    db_session.add(account)
    db_session.commit()

    assert account.id is not None
    assert account.username == "paurooteri"
    assert account.is_active is True
    assert account.created_at is not None


def test_twitter_tweet_belongs_to_account(db_session):
    account = TwitterAccount(username="jukan05", display_name="jukan")
    db_session.add(account)
    db_session.flush()

    tweet = TwitterTweet(
        account_id=account.id,
        tweet_id="123456789",
        text="Test tweet",
        like_count=10,
        retweet_count=2,
        reply_count=1,
        view_count=100,
        tweeted_at=datetime.now(timezone.utc),
    )
    db_session.add(tweet)
    db_session.commit()

    assert tweet.account.username == "jukan05"
    assert len(account.tweets) == 1


def test_twitter_summary_with_tweets(db_session):
    account = TwitterAccount(username="test", display_name="Test")
    db_session.add(account)
    db_session.flush()

    tweet1 = TwitterTweet(
        account_id=account.id, tweet_id="111", text="Tweet 1",
        like_count=0, retweet_count=0, reply_count=0, view_count=0,
        tweeted_at=datetime.now(timezone.utc),
    )
    tweet2 = TwitterTweet(
        account_id=account.id, tweet_id="222", text="Tweet 2",
        like_count=0, retweet_count=0, reply_count=0, view_count=0,
        tweeted_at=datetime.now(timezone.utc),
    )
    db_session.add_all([tweet1, tweet2])
    db_session.flush()

    now = datetime.now(timezone.utc)
    summary = TwitterSummary(
        account_id=account.id,
        period_start=now,
        period_end=now,
        tweet_count=2,
        summary_text="Test summary",
    )
    db_session.add(summary)
    db_session.flush()

    db_session.add_all([
        TwitterSummaryTweet(summary_id=summary.id, tweet_id=tweet1.id),
        TwitterSummaryTweet(summary_id=summary.id, tweet_id=tweet2.id),
    ])
    db_session.commit()

    assert len(summary.summary_tweets) == 2
    assert len(account.summaries) == 1


def test_twitter_account_unique_username(db_session):
    import pytest
    from sqlalchemy.exc import IntegrityError

    db_session.add(TwitterAccount(username="dup", display_name="A"))
    db_session.commit()
    db_session.add(TwitterAccount(username="dup", display_name="B"))
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_twitter_tweet_unique_tweet_id(db_session):
    import pytest
    from sqlalchemy.exc import IntegrityError

    account = TwitterAccount(username="uniq", display_name="U")
    db_session.add(account)
    db_session.flush()

    db_session.add(TwitterTweet(
        account_id=account.id, tweet_id="same", text="A",
        like_count=0, retweet_count=0, reply_count=0, view_count=0,
        tweeted_at=datetime.now(timezone.utc),
    ))
    db_session.commit()
    db_session.add(TwitterTweet(
        account_id=account.id, tweet_id="same", text="B",
        like_count=0, retweet_count=0, reply_count=0, view_count=0,
        tweeted_at=datetime.now(timezone.utc),
    ))
    with pytest.raises(IntegrityError):
        db_session.commit()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_twitter_models.py -v`
Expected: ImportError — TwitterAccount, TwitterTweet, TwitterSummary not found

- [ ] **Step 3: Add config settings**

In `backend/app/config.py`, add these fields to the `Settings` class:

```python
    twitter_admin_token: str = ""
    twitter_fetch_interval_hours: int = 6
```

- [ ] **Step 4: Implement models**

In `backend/app/models.py`, add after the existing `NotificationDisclosure` class:

```python
class TwitterAccount(Base):
    __tablename__ = "twitter_accounts"

    id = Column(Integer, primary_key=True)
    username = Column(String(50), nullable=False, unique=True)
    display_name = Column(String(255), nullable=False, default="")
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    tweets = relationship("TwitterTweet", back_populates="account")
    summaries = relationship("TwitterSummary", back_populates="account")


class TwitterTweet(Base):
    __tablename__ = "twitter_tweets"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, ForeignKey("twitter_accounts.id"), nullable=False)
    tweet_id = Column(String(30), nullable=False, unique=True)
    text = Column(Text, nullable=False)
    like_count = Column(Integer, default=0)
    retweet_count = Column(Integer, default=0)
    reply_count = Column(Integer, default=0)
    view_count = Column(Integer, default=0)
    tweeted_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    account = relationship("TwitterAccount", back_populates="tweets")
    summary_links = relationship("TwitterSummaryTweet", back_populates="tweet")

    __table_args__ = (
        Index("idx_twitter_tweets_account_tweeted", "account_id", "tweeted_at"),
    )


class TwitterSummary(Base):
    __tablename__ = "twitter_summaries"

    id = Column(Integer, primary_key=True)
    account_id = Column(Integer, ForeignKey("twitter_accounts.id"), nullable=False)
    period_start = Column(DateTime(timezone=True), nullable=False)
    period_end = Column(DateTime(timezone=True), nullable=False)
    tweet_count = Column(Integer, nullable=False)
    summary_text = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    notified_at = Column(DateTime(timezone=True), nullable=True)

    account = relationship("TwitterAccount", back_populates="summaries")
    summary_tweets = relationship("TwitterSummaryTweet", back_populates="summary")

    __table_args__ = (
        Index("idx_twitter_summaries_account_period", "account_id", "period_end"),
    )


class TwitterSummaryTweet(Base):
    __tablename__ = "twitter_summary_tweets"

    summary_id = Column(Integer, ForeignKey("twitter_summaries.id"), primary_key=True)
    tweet_id = Column(Integer, ForeignKey("twitter_tweets.id"), primary_key=True)

    summary = relationship("TwitterSummary", back_populates="summary_tweets")
    tweet = relationship("TwitterTweet", back_populates="summary_links")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_twitter_models.py -v`
Expected: All 5 tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/config.py backend/app/models.py backend/tests/test_twitter_models.py
git commit -m "feat: add Twitter account, tweet, and summary models"
```

---

## Task 2: Pydantic Schemas

**Files:**
- Modify: `backend/app/schemas.py`

- [ ] **Step 1: Add Twitter schemas**

Append to `backend/app/schemas.py`:

```python
class TwitterAccountResponse(BaseModel):
    id: int
    username: str
    display_name: str
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}


class TwitterAccountCreateRequest(BaseModel):
    username: str


class TwitterTweetResponse(BaseModel):
    id: int
    tweet_id: str
    text: str
    like_count: int
    retweet_count: int
    reply_count: int
    view_count: int
    tweeted_at: datetime
    model_config = {"from_attributes": True}


class TwitterSummaryResponse(BaseModel):
    id: int
    account: TwitterAccountResponse
    period_start: datetime
    period_end: datetime
    tweet_count: int
    summary_text: str
    created_at: datetime
    model_config = {"from_attributes": True}


class TwitterSummaryDetailResponse(TwitterSummaryResponse):
    tweets: list[TwitterTweetResponse]


class TwitterSummaryListResponse(BaseModel):
    items: list[TwitterSummaryResponse]
    total: int
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/schemas.py
git commit -m "feat: add Pydantic schemas for Twitter endpoints"
```

---

## Task 3: Tweet Summarization Service

**Files:**
- Create: `backend/app/services/twitter_summarizer.py`
- Create: `backend/tests/test_twitter_summarizer.py`

- [ ] **Step 1: Write failing tests**

```python
# backend/tests/test_twitter_summarizer.py
from unittest.mock import MagicMock, patch

from app.services.twitter_summarizer import build_tweet_summary_prompt, summarize_tweets


def test_build_prompt_includes_username_and_tweets():
    tweets_text = [
        {"timestamp": "Sat Mar 28 11:00:00 +0000 2026", "metrics": "♥10 RT2", "text": "Test tweet about semiconductors"},
        {"timestamp": "Sat Mar 28 10:00:00 +0000 2026", "metrics": "♥5 RT1", "text": "Another tweet about AI"},
    ]
    prompt = build_tweet_summary_prompt("paurooteri", tweets_text)
    assert "@paurooteri" in prompt
    assert "semiconductors" in prompt
    assert "AI" in prompt


def test_summarize_tweets_calls_claude_api():
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text="- Semiconductor trends\n- AI developments")]

    with patch("app.services.twitter_summarizer.get_client") as mock_client:
        mock_client.return_value.messages.create.return_value = mock_response
        result = summarize_tweets("testuser", [
            {"timestamp": "Sat Mar 28", "metrics": "♥10", "text": "Test tweet"},
        ])
        assert "Semiconductor" in result or "Test" in result or len(result) > 0
        mock_client.return_value.messages.create.assert_called_once()


def test_summarize_tweets_empty_list():
    result = summarize_tweets("testuser", [])
    assert result == ""
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_twitter_summarizer.py -v`
Expected: ImportError

- [ ] **Step 3: Implement tweet summarization service**

```python
# backend/app/services/twitter_summarizer.py
"""Summarize tweets using Claude API."""

from app.services.summarizer import get_client

TWEET_SUMMARY_PROMPT = (
    "以下は@{username}の最近のツイート一覧です。\n"
    "主なトピックと要点を日本語で簡潔にまとめてください。\n"
    "箇条書きで、重要度の高い順に並べてください。\n\n"
)

MAX_TWEET_TEXT_LENGTH = 12000


def build_tweet_summary_prompt(
    username: str, tweets: list[dict[str, str]]
) -> str:
    """Build the prompt for tweet summarization.

    Args:
        username: X screen name.
        tweets: List of dicts with keys: timestamp, metrics, text.
    """
    header = TWEET_SUMMARY_PROMPT.format(username=username)
    body = "\n\n".join(
        f"[{t['timestamp']}] ({t['metrics']})\n{t['text']}"
        for t in tweets
    )
    return header + body[:MAX_TWEET_TEXT_LENGTH]


def summarize_tweets(username: str, tweets: list[dict[str, str]]) -> str:
    """Generate a summary of tweets using Claude API.

    Returns:
        Summary text string, or empty string if no tweets.
    """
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_twitter_summarizer.py -v`
Expected: All 3 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/twitter_summarizer.py backend/tests/test_twitter_summarizer.py
git commit -m "feat: add tweet summarization service"
```

---

## Task 4: Twitter Router (API Endpoints)

**Files:**
- Rewrite: `backend/app/routers/twitter.py`
- Create: `backend/tests/test_twitter_router.py`

- [ ] **Step 1: Write failing tests for router**

```python
# backend/tests/test_twitter_router.py
import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import TwitterAccount, TwitterSummary, TwitterTweet, TwitterSummaryTweet
from datetime import datetime, timezone

ADMIN_TOKEN = "test-admin-token"


@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(test_db):
    def override_get_db():
        yield test_db

    app.dependency_overrides[get_db] = override_get_db
    with patch("app.routers.twitter.ADMIN_TOKEN", ADMIN_TOKEN):
        yield TestClient(app)
    app.dependency_overrides.clear()


def test_list_accounts_empty(client):
    resp = client.get("/api/twitter/accounts")
    assert resp.status_code == 200
    assert resp.json() == []


def test_add_account_requires_auth(client):
    resp = client.post("/api/twitter/accounts", json={"username": "test"})
    assert resp.status_code == 401


def test_add_account_with_auth(client):
    resp = client.post(
        "/api/twitter/accounts",
        json={"username": "paurooteri"},
        headers={"Authorization": f"Bearer {ADMIN_TOKEN}"},
    )
    assert resp.status_code == 200
    assert resp.json()["username"] == "paurooteri"


def test_delete_account_soft_deletes(client, test_db):
    account = TwitterAccount(username="todelete", display_name="Del")
    test_db.add(account)
    test_db.commit()

    resp = client.delete(
        f"/api/twitter/accounts/{account.id}",
        headers={"Authorization": f"Bearer {ADMIN_TOKEN}"},
    )
    assert resp.status_code == 200
    test_db.refresh(account)
    assert account.is_active is False


def test_list_summaries(client, test_db):
    account = TwitterAccount(username="sumtest", display_name="S")
    test_db.add(account)
    test_db.flush()

    now = datetime.now(timezone.utc)
    summary = TwitterSummary(
        account_id=account.id, period_start=now, period_end=now,
        tweet_count=5, summary_text="Test summary",
    )
    test_db.add(summary)
    test_db.commit()

    resp = client.get("/api/twitter/summaries")
    assert resp.status_code == 200
    data = resp.json()
    assert data["total"] == 1
    assert data["items"][0]["summary_text"] == "Test summary"


def test_get_summary_detail_with_tweets(client, test_db):
    account = TwitterAccount(username="detail", display_name="D")
    test_db.add(account)
    test_db.flush()

    now = datetime.now(timezone.utc)
    tweet = TwitterTweet(
        account_id=account.id, tweet_id="999", text="Detail tweet",
        like_count=1, retweet_count=0, reply_count=0, view_count=10,
        tweeted_at=now,
    )
    test_db.add(tweet)
    test_db.flush()

    summary = TwitterSummary(
        account_id=account.id, period_start=now, period_end=now,
        tweet_count=1, summary_text="Detail summary",
    )
    test_db.add(summary)
    test_db.flush()

    test_db.add(TwitterSummaryTweet(summary_id=summary.id, tweet_id=tweet.id))
    test_db.commit()

    resp = client.get(f"/api/twitter/summaries/{summary.id}")
    assert resp.status_code == 200
    data = resp.json()
    assert data["summary_text"] == "Detail summary"
    assert len(data["tweets"]) == 1
    assert data["tweets"][0]["text"] == "Detail tweet"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_twitter_router.py -v`
Expected: FAIL — endpoints don't exist yet

- [ ] **Step 3: Rewrite Twitter router**

Replace the entire content of `backend/app/routers/twitter.py`:

```python
"""Twitter account monitoring and summary endpoints."""

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import TwitterAccount, TwitterSummary, TwitterSummaryTweet
from app.schemas import (
    TwitterAccountCreateRequest,
    TwitterAccountResponse,
    TwitterSummaryDetailResponse,
    TwitterSummaryListResponse,
    TwitterSummaryResponse,
    TwitterTweetResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/twitter", tags=["twitter"])

ADMIN_TOKEN = settings.twitter_admin_token


def require_admin(authorization: str = Header(None)):
    """Dependency that checks Bearer token for admin endpoints."""
    if not ADMIN_TOKEN:
        raise HTTPException(status_code=500, detail="TWITTER_ADMIN_TOKENが設定されていません")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="認証が必要です")
    token = authorization.removeprefix("Bearer ").strip()
    if token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="トークンが無効です")


# --- Account endpoints ---

@router.get("/accounts", response_model=list[TwitterAccountResponse])
def list_accounts(db: Session = Depends(get_db)):
    """List all active monitored accounts."""
    return db.query(TwitterAccount).filter(TwitterAccount.is_active == True).all()


@router.post("/accounts", response_model=TwitterAccountResponse)
def add_account(
    body: TwitterAccountCreateRequest,
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    """Add a new account to monitor."""
    existing = db.query(TwitterAccount).filter(
        TwitterAccount.username == body.username
    ).first()
    if existing:
        if not existing.is_active:
            existing.is_active = True
            db.commit()
            db.refresh(existing)
            return existing
        raise HTTPException(status_code=409, detail="このアカウントは既に登録されています")

    account = TwitterAccount(username=body.username, display_name=body.username)
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@router.delete("/accounts/{account_id}")
def delete_account(
    account_id: int,
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    """Soft-delete an account (set is_active=False)."""
    account = db.get(TwitterAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="アカウントが見つかりません")
    account.is_active = False
    db.commit()
    return {"ok": True}


# --- Summary endpoints ---

@router.get("/summaries", response_model=TwitterSummaryListResponse)
def list_summaries(
    account_id: int | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List summaries with optional account filter and pagination."""
    base_query = db.query(TwitterSummary)
    if account_id:
        base_query = base_query.filter(TwitterSummary.account_id == account_id)

    total = base_query.count()
    items = (
        base_query.options(joinedload(TwitterSummary.account))
        .order_by(TwitterSummary.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return TwitterSummaryListResponse(items=items, total=total)


@router.get("/summaries/{summary_id}", response_model=TwitterSummaryDetailResponse)
def get_summary(summary_id: int, db: Session = Depends(get_db)):
    """Get a summary with its source tweets."""
    summary = (
        db.query(TwitterSummary)
        .options(
            joinedload(TwitterSummary.account),
            joinedload(TwitterSummary.summary_tweets).joinedload(TwitterSummaryTweet.tweet),
        )
        .filter(TwitterSummary.id == summary_id)
        .first()
    )
    if not summary:
        raise HTTPException(status_code=404, detail="要約が見つかりません")

    tweets = [link.tweet for link in summary.summary_tweets]
    return TwitterSummaryDetailResponse(
        id=summary.id,
        account=summary.account,
        period_start=summary.period_start,
        period_end=summary.period_end,
        tweet_count=summary.tweet_count,
        summary_text=summary.summary_text,
        created_at=summary.created_at,
        tweets=tweets,
    )


@router.post("/summaries/refresh")
async def refresh_summaries(
    account_id: int | None = Query(None),
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    """Manually trigger fetch & summarize for one or all accounts."""
    from app.scheduler import twitter_fetch_summarize_job

    result = await twitter_fetch_summarize_job(
        db=db, account_id=account_id, notify=False
    )
    return result
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_twitter_router.py -v`
Expected: All 7 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/routers/twitter.py backend/tests/test_twitter_router.py
git commit -m "feat: rewrite Twitter router with DB-backed CRUD and summaries"
```

---

## Task 5: Notification Extensions

**Files:**
- Modify: `backend/app/services/notifier_discord.py`
- Modify: `backend/app/services/notifier_line.py`

- [ ] **Step 1: Add Twitter notification builders to Discord notifier**

Append to `backend/app/services/notifier_discord.py`:

```python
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
```

- [ ] **Step 2: Add Twitter notification builders to LINE notifier**

Append to `backend/app/services/notifier_line.py`:

```python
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
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/services/notifier_discord.py backend/app/services/notifier_line.py
git commit -m "feat: add Twitter summary notification builders for Discord and LINE"
```

---

## Task 6: Scheduled Job

**Files:**
- Modify: `backend/app/scheduler.py`

- [ ] **Step 1: Add twitter_fetch_summarize_job function**

Add to `backend/app/scheduler.py` (new imports at top and function after existing jobs):

Add imports at top (note: `asyncio`, `send_discord_notification`, and `send_line_notification` are already imported):

```python
from app.models import TwitterAccount, TwitterTweet, TwitterSummary, TwitterSummaryTweet
from app.services.twitter_fetcher import fetch_user_tweets
from app.services.twitter_summarizer import summarize_tweets
from app.services.notifier_discord import build_twitter_discord_payload
from app.services.notifier_line import build_twitter_line_message
```

Add function:

```python
async def twitter_fetch_summarize_job(
    db: Session | None = None,
    account_id: int | None = None,
    notify: bool = True,
) -> dict:
    """Fetch tweets and generate summaries for monitored accounts.

    Args:
        db: Optional DB session (creates own if None).
        account_id: If set, only process this account.
        notify: Whether to send Discord/LINE notifications.

    Returns:
        Dict with processing results.
    """
    own_session = db is None
    if own_session:
        db = SessionLocal()

    results = {"accounts_processed": 0, "new_tweets": 0, "summaries_created": 0, "errors": []}

    try:
        query = db.query(TwitterAccount).filter(TwitterAccount.is_active == True)
        if account_id:
            query = query.filter(TwitterAccount.id == account_id)
        accounts = query.all()

        for account in accounts:
            try:
                # Fetch tweets with retry (up to 2 retries with exponential backoff)
                fetched = []
                for attempt in range(3):
                    try:
                        fetched = await fetch_user_tweets(account.username, max_pages=2)
                        break
                    except Exception:
                        if attempt == 2:
                            raise
                        await asyncio.sleep(2 ** attempt)

                new_tweets = []

                for t in fetched:
                    existing = db.query(TwitterTweet).filter(
                        TwitterTweet.tweet_id == t.id
                    ).first()
                    if existing:
                        continue

                    # Parse tweeted_at from Twitter format
                    try:
                        tweeted_at = datetime.strptime(
                            t.created_at, "%a %b %d %H:%M:%S %z %Y"
                        )
                    except (ValueError, TypeError):
                        tweeted_at = datetime.now(timezone.utc)

                    tweet = TwitterTweet(
                        account_id=account.id,
                        tweet_id=t.id,
                        text=t.text,
                        like_count=t.like_count,
                        retweet_count=t.retweet_count,
                        reply_count=t.reply_count,
                        view_count=t.view_count,
                        tweeted_at=tweeted_at,
                    )
                    db.add(tweet)
                    new_tweets.append(tweet)

                    # Update display_name from first fetched tweet
                    if t.author_name and account.display_name == account.username:
                        account.display_name = t.author_name

                db.flush()
                results["new_tweets"] += len(new_tweets)

                # Always check for un-summarized tweets (handles retry after failed summarization)
                summarized_tweet_ids = {
                    st.tweet_id for st in db.query(TwitterSummaryTweet.tweet_id)
                    .join(TwitterTweet)
                    .filter(TwitterTweet.account_id == account.id)
                    .all()
                }
                unsummarized = [
                    tw for tw in db.query(TwitterTweet)
                    .filter(
                        TwitterTweet.account_id == account.id,
                        ~TwitterTweet.id.in_(summarized_tweet_ids) if summarized_tweet_ids else True,
                    )
                    .order_by(TwitterTweet.tweeted_at.asc())
                    .all()
                ]

                if not unsummarized:
                    results["accounts_processed"] += 1
                    continue

                # Summarize
                tweets_for_prompt = [
                    {
                        "timestamp": tw.tweeted_at.strftime("%Y-%m-%d %H:%M"),
                        "metrics": f"♥{tw.like_count} RT{tw.retweet_count}",
                        "text": tw.text,
                    }
                    for tw in unsummarized
                ]

                try:
                    summary_text = summarize_tweets(account.username, tweets_for_prompt)
                except Exception:
                    logger.exception(f"Summarization failed for @{account.username}")
                    results["errors"].append(f"@{account.username}: summarization failed")
                    results["accounts_processed"] += 1
                    continue

                period_start = unsummarized[0].tweeted_at
                period_end = unsummarized[-1].tweeted_at

                summary = TwitterSummary(
                    account_id=account.id,
                    period_start=period_start,
                    period_end=period_end,
                    tweet_count=len(unsummarized),
                    summary_text=summary_text,
                )
                db.add(summary)
                db.flush()

                for tw in unsummarized:
                    db.add(TwitterSummaryTweet(summary_id=summary.id, tweet_id=tw.id))

                results["summaries_created"] += 1

                # Notify
                if notify and summary_text:
                    period_str = f"{period_start:%m/%d %H:%M} - {period_end:%m/%d %H:%M}"
                    try:
                        payload = build_twitter_discord_payload(
                            account.username, summary_text, len(unsummarized), period_str
                        )
                        await send_discord_notification(payload)
                    except Exception:
                        logger.exception(f"Discord notification failed for @{account.username}")

                    try:
                        message = build_twitter_line_message(
                            account.username, summary_text, len(unsummarized), period_str
                        )
                        await send_line_notification(message)
                    except Exception:
                        logger.exception(f"LINE notification failed for @{account.username}")

                    summary.notified_at = datetime.now(timezone.utc)

                results["accounts_processed"] += 1

            except Exception:
                logger.exception(f"Failed processing @{account.username}")
                results["errors"].append(f"@{account.username}: fetch failed")

        db.commit()

    except Exception:
        logger.exception("Twitter fetch/summarize job failed")
        db.rollback()
    finally:
        if own_session:
            db.close()

    return results
```

- [ ] **Step 2: Register job in configure_scheduler**

Add to `configure_scheduler()` function in `backend/app/scheduler.py`:

```python
    from apscheduler.triggers.interval import IntervalTrigger

    scheduler.add_job(
        twitter_fetch_summarize_job,
        IntervalTrigger(hours=settings.twitter_fetch_interval_hours),
        id="twitter_fetch_summarize_job",
        replace_existing=True,
    )
```

- [ ] **Step 3: Commit**

```bash
git add backend/app/scheduler.py
git commit -m "feat: add Twitter fetch/summarize scheduled job"
```

---

## Task 7: Frontend — API Client & Types

**Files:**
- Modify: `frontend/src/lib/api.ts`

- [ ] **Step 1: Add Twitter types and API functions**

Append to `frontend/src/lib/api.ts`:

```typescript
// --- Twitter types ---

export interface TwitterAccount {
  id: number;
  username: string;
  display_name: string;
  is_active: boolean;
  created_at: string;
}

export interface TwitterTweet {
  id: number;
  tweet_id: string;
  text: string;
  like_count: number;
  retweet_count: number;
  reply_count: number;
  view_count: number;
  tweeted_at: string;
}

export interface TwitterSummary {
  id: number;
  account: TwitterAccount;
  period_start: string;
  period_end: string;
  tweet_count: number;
  summary_text: string;
  created_at: string;
}

export interface TwitterSummaryDetail extends TwitterSummary {
  tweets: TwitterTweet[];
}

export interface TwitterSummaryList {
  items: TwitterSummary[];
  total: number;
}

// --- Twitter API functions ---

function adminHeaders(token: string): Record<string, string> {
  return { Authorization: `Bearer ${token}` };
}

export const twitterApi = {
  getAccounts: () => fetchApi<TwitterAccount[]>("/api/twitter/accounts"),

  addAccount: (username: string, token: string) =>
    fetchApi<TwitterAccount>("/api/twitter/accounts", {
      method: "POST",
      body: JSON.stringify({ username }),
      headers: adminHeaders(token),
    }),

  deleteAccount: (id: number, token: string) =>
    fetchApi<{ ok: boolean }>(`/api/twitter/accounts/${id}`, {
      method: "DELETE",
      headers: adminHeaders(token),
    }),

  getSummaries: (params: { account_id?: number; page?: number; per_page?: number } = {}) => {
    const qs = new URLSearchParams();
    if (params.account_id) qs.set("account_id", String(params.account_id));
    if (params.page) qs.set("page", String(params.page));
    if (params.per_page) qs.set("per_page", String(params.per_page));
    return fetchApi<TwitterSummaryList>(`/api/twitter/summaries?${qs}`);
  },

  getSummary: (id: number) =>
    fetchApi<TwitterSummaryDetail>(`/api/twitter/summaries/${id}`),

  refresh: (token: string, accountId?: number) => {
    const qs = accountId ? `?account_id=${accountId}` : "";
    return fetchApi<{ accounts_processed: number; new_tweets: number; summaries_created: number }>(
      `/api/twitter/summaries/refresh${qs}`,
      { method: "POST", headers: adminHeaders(token) },
    );
  },
};
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/lib/api.ts
git commit -m "feat: add Twitter API client types and functions"
```

---

## Task 8: Frontend — Summary Card Component

**Files:**
- Create: `frontend/src/components/twitter-summary-card.tsx`

- [ ] **Step 1: Create summary card component**

```tsx
// frontend/src/components/twitter-summary-card.tsx
"use client";

import { useState } from "react";
import type { TwitterSummary, TwitterSummaryDetail } from "@/lib/api";
import { twitterApi } from "@/lib/api";

function formatDate(dateStr: string): string {
  const d = new Date(dateStr);
  return d.toLocaleDateString("ja-JP", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export function TwitterSummaryCard({ summary }: { summary: TwitterSummary }) {
  const [expanded, setExpanded] = useState(false);
  const [detail, setDetail] = useState<TwitterSummaryDetail | null>(null);
  const [loading, setLoading] = useState(false);

  const handleExpand = async () => {
    if (expanded) {
      setExpanded(false);
      return;
    }
    if (!detail) {
      setLoading(true);
      try {
        const data = await twitterApi.getSummary(summary.id);
        setDetail(data);
      } catch {}
      setLoading(false);
    }
    setExpanded(true);
  };

  return (
    <div className="border rounded-lg p-4 mb-3">
      <div className="flex items-center justify-between mb-2">
        <span className="text-xs text-muted-foreground">
          {formatDate(summary.period_start)} 〜 {formatDate(summary.period_end)} / {summary.tweet_count}件
        </span>
      </div>
      <div className="text-sm whitespace-pre-wrap mb-2">{summary.summary_text}</div>
      <button
        onClick={handleExpand}
        className="text-xs text-muted-foreground hover:text-foreground transition-colors"
      >
        {loading ? "読み込み中..." : expanded ? "ツイートを閉じる ▲" : "元ツイートを見る ▼"}
      </button>
      {expanded && detail && (
        <div className="mt-3 space-y-2 border-t pt-3">
          {detail.tweets.map((tweet) => (
            <div key={tweet.tweet_id} className="text-xs p-2 bg-muted/50 rounded">
              <div className="text-muted-foreground mb-1">
                {formatDate(tweet.tweeted_at)} | ♥{tweet.like_count} RT{tweet.retweet_count}
              </div>
              <div className="whitespace-pre-wrap">{tweet.text}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/twitter-summary-card.tsx
git commit -m "feat: add Twitter summary card component"
```

---

## Task 9: Frontend — Account Manager Component

**Files:**
- Create: `frontend/src/components/twitter-account-manager.tsx`

- [ ] **Step 1: Create account manager component**

```tsx
// frontend/src/components/twitter-account-manager.tsx
"use client";

import { useState } from "react";
import type { TwitterAccount } from "@/lib/api";
import { twitterApi } from "@/lib/api";

interface Props {
  accounts: TwitterAccount[];
  adminToken: string | null;
  onUpdate: () => void;
}

export function TwitterAccountManager({ accounts, adminToken, onUpdate }: Props) {
  const [username, setUsername] = useState("");
  const [adding, setAdding] = useState(false);

  const handleAdd = async () => {
    if (!username.trim() || !adminToken) return;
    setAdding(true);
    try {
      await twitterApi.addAccount(username.trim().replace(/^@/, ""), adminToken);
      setUsername("");
      onUpdate();
    } catch (e) {
      alert("アカウントの追加に失敗しました");
    }
    setAdding(false);
  };

  const handleDelete = async (id: number) => {
    if (!adminToken || !confirm("このアカウントの監視を停止しますか？")) return;
    try {
      await twitterApi.deleteAccount(id, adminToken);
      onUpdate();
    } catch {
      alert("削除に失敗しました");
    }
  };

  return (
    <div className="mb-6">
      <div className="flex flex-wrap gap-2 mb-3">
        {accounts.map((a) => (
          <div key={a.id} className="flex items-center gap-1 border rounded-full px-3 py-1 text-sm">
            <span>@{a.username}</span>
            {adminToken && (
              <button
                onClick={() => handleDelete(a.id)}
                className="text-muted-foreground hover:text-red-500 ml-1"
                title="監視停止"
              >
                ×
              </button>
            )}
          </div>
        ))}
      </div>
      {adminToken && (
        <div className="flex gap-2">
          <input
            type="text"
            value={username}
            onChange={(e) => setUsername(e.target.value)}
            placeholder="ユーザー名を入力 (例: paurooteri)"
            className="border rounded px-3 py-1.5 text-sm bg-background text-foreground flex-1"
            onKeyDown={(e) => e.key === "Enter" && handleAdd()}
          />
          <button
            onClick={handleAdd}
            disabled={adding || !username.trim()}
            className="border rounded px-3 py-1.5 text-sm bg-background text-foreground hover:bg-muted transition-colors disabled:opacity-50"
          >
            追加
          </button>
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/twitter-account-manager.tsx
git commit -m "feat: add Twitter account manager component"
```

---

## Task 10: Frontend — Main Twitter Page

**Files:**
- Create: `frontend/src/app/twitter/page.tsx`
- Modify: `frontend/src/app/layout.tsx`

- [ ] **Step 1: Create main Twitter page**

```tsx
// frontend/src/app/twitter/page.tsx
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { TwitterAccount, TwitterSummary } from "@/lib/api";
import { twitterApi } from "@/lib/api";
import { TwitterSummaryCard } from "@/components/twitter-summary-card";
import { TwitterAccountManager } from "@/components/twitter-account-manager";

export default function TwitterPage() {
  const [accounts, setAccounts] = useState<TwitterAccount[]>([]);
  const [summaries, setSummaries] = useState<TwitterSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [adminToken, setAdminToken] = useState<string | null>(null);
  const [showTokenInput, setShowTokenInput] = useState(false);
  const [tokenInput, setTokenInput] = useState("");
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    const saved = localStorage.getItem("twitter_admin_token");
    if (saved) setAdminToken(saved);
  }, []);

  const fetchData = async () => {
    setLoading(true);
    setError(null);
    try {
      const [accs, sums] = await Promise.all([
        twitterApi.getAccounts(),
        twitterApi.getSummaries({ per_page: 50 }),
      ]);
      setAccounts(accs);
      setSummaries(sums.items);
    } catch {
      setError("データの取得に失敗しました。");
    }
    setLoading(false);
  };

  useEffect(() => { fetchData(); }, []);

  const handleLogin = () => {
    if (tokenInput.trim()) {
      localStorage.setItem("twitter_admin_token", tokenInput.trim());
      setAdminToken(tokenInput.trim());
      setShowTokenInput(false);
      setTokenInput("");
    }
  };

  const handleLogout = () => {
    localStorage.removeItem("twitter_admin_token");
    setAdminToken(null);
  };

  const handleRefresh = async () => {
    if (!adminToken) return;
    setRefreshing(true);
    try {
      const result = await twitterApi.refresh(adminToken);
      alert(`${result.summaries_created}件の新しい要約を生成しました`);
      await fetchData();
    } catch {
      alert("更新に失敗しました");
    }
    setRefreshing(false);
  };

  // Group summaries by account
  const summariesByAccount = new Map<string, TwitterSummary[]>();
  for (const s of summaries) {
    const key = s.account.username;
    if (!summariesByAccount.has(key)) summariesByAccount.set(key, []);
    summariesByAccount.get(key)!.push(s);
  }

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <div className="flex items-center justify-between mb-4">
        <h1 className="text-2xl font-bold">Twitter 要約</h1>
        <div className="flex items-center gap-2">
          {adminToken ? (
            <>
              <button
                onClick={handleRefresh}
                disabled={refreshing}
                className="border rounded px-3 py-1.5 text-sm bg-background text-foreground hover:bg-muted transition-colors disabled:opacity-50"
              >
                {refreshing ? "更新中..." : "今すぐ更新"}
              </button>
              <button
                onClick={handleLogout}
                className="text-xs text-muted-foreground hover:text-foreground"
              >
                管理終了
              </button>
            </>
          ) : (
            <button
              onClick={() => setShowTokenInput(true)}
              className="text-xs text-muted-foreground hover:text-foreground"
            >
              管理
            </button>
          )}
        </div>
      </div>

      {showTokenInput && (
        <div className="mb-4 flex gap-2">
          <input
            type="password"
            value={tokenInput}
            onChange={(e) => setTokenInput(e.target.value)}
            placeholder="管理トークンを入力"
            className="border rounded px-3 py-1.5 text-sm bg-background text-foreground flex-1"
            onKeyDown={(e) => e.key === "Enter" && handleLogin()}
          />
          <button onClick={handleLogin} className="border rounded px-3 py-1.5 text-sm">OK</button>
          <button onClick={() => setShowTokenInput(false)} className="text-sm text-muted-foreground">取消</button>
        </div>
      )}

      {error && (
        <div className="mb-4 rounded border border-red-300 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>
      )}

      <TwitterAccountManager accounts={accounts} adminToken={adminToken} onUpdate={fetchData} />

      {loading ? (
        <p className="text-muted-foreground">読み込み中...</p>
      ) : summaries.length === 0 ? (
        <p className="text-muted-foreground">まだ要約がありません。アカウントを追加して「今すぐ更新」を押してください。</p>
      ) : (
        Array.from(summariesByAccount.entries()).map(([username, acctSummaries]) => (
          <div key={username} className="mb-6">
            <Link
              href={`/twitter/${username}`}
              className="text-lg font-semibold mb-2 block hover:underline"
            >
              @{username}
              <span className="text-sm text-muted-foreground font-normal ml-2">
                ({acctSummaries[0]?.account.display_name})
              </span>
            </Link>
            <TwitterSummaryCard summary={acctSummaries[0]} />
            {acctSummaries.length > 1 && (
              <Link
                href={`/twitter/${username}`}
                className="text-xs text-muted-foreground hover:text-foreground"
              >
                過去の要約を見る →
              </Link>
            )}
          </div>
        ))
      )}
    </main>
  );
}
```

- [ ] **Step 2: Add Twitter nav link to layout**

In `frontend/src/app/layout.tsx`, add a Link after the "履歴検索" link:

```tsx
            <Link href="/twitter" className="text-muted-foreground hover:text-foreground transition-colors">Twitter要約</Link>
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/app/twitter/page.tsx frontend/src/app/layout.tsx
git commit -m "feat: add main Twitter summary page and nav link"
```

---

## Task 11: Frontend — Account Detail Page

**Files:**
- Create: `frontend/src/app/twitter/[username]/page.tsx`

- [ ] **Step 1: Create account detail page**

```tsx
// frontend/src/app/twitter/[username]/page.tsx
"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import type { TwitterAccount, TwitterSummary } from "@/lib/api";
import { twitterApi } from "@/lib/api";
import { TwitterSummaryCard } from "@/components/twitter-summary-card";

export default function TwitterAccountPage() {
  const params = useParams<{ username: string }>();
  const username = params.username;

  const [accounts, setAccounts] = useState<TwitterAccount[]>([]);
  const [summaries, setSummaries] = useState<TwitterSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const perPage = 20;

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const accs = await twitterApi.getAccounts();
        setAccounts(accs);
        const account = accs.find((a) => a.username === username);
        if (account) {
          const data = await twitterApi.getSummaries({
            account_id: account.id,
            page,
            per_page: perPage,
          });
          setSummaries(data.items);
          setTotal(data.total);
        }
      } catch {}
      setLoading(false);
    };
    load();
  }, [username, page]);

  const account = accounts.find((a) => a.username === username);
  const totalPages = Math.ceil(total / perPage);

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <Link href="/twitter" className="text-sm text-muted-foreground hover:text-foreground mb-4 block">
        ← 一覧に戻る
      </Link>
      <h1 className="text-2xl font-bold mb-1">@{username}</h1>
      {account && (
        <p className="text-muted-foreground text-sm mb-4">{account.display_name}</p>
      )}

      {loading ? (
        <p className="text-muted-foreground">読み込み中...</p>
      ) : summaries.length === 0 ? (
        <p className="text-muted-foreground">このアカウントの要約はまだありません。</p>
      ) : (
        <>
          {summaries.map((s) => (
            <TwitterSummaryCard key={s.id} summary={s} />
          ))}
          {totalPages > 1 && (
            <div className="flex items-center justify-center gap-4 mt-4">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page <= 1}
                className="text-sm text-muted-foreground hover:text-foreground disabled:opacity-50"
              >
                ← 前へ
              </button>
              <span className="text-sm text-muted-foreground">{page} / {totalPages}</span>
              <button
                onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
                disabled={page >= totalPages}
                className="text-sm text-muted-foreground hover:text-foreground disabled:opacity-50"
              >
                次へ →
              </button>
            </div>
          )}
        </>
      )}
    </main>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/app/twitter/\\[username\\]/page.tsx
git commit -m "feat: add Twitter account detail page with summary history"
```

---

## Task 12: Integration Verification

**Files:** None (verification only)

- [ ] **Step 1: Run all backend tests**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/ -v`
Expected: All tests PASS

- [ ] **Step 2: Start backend and verify endpoints**

```bash
kill $(pgrep -f "uvicorn app.main") 2>/dev/null
TWITTER_API_KEY="<key>" TWITTER_ADMIN_TOKEN="mysecret" DATABASE_URL="sqlite:///./dev.db" uvicorn app.main:app --port 8000
```

Verify:
```bash
# Health check
curl http://localhost:8000/api/health

# List accounts (empty)
curl http://localhost:8000/api/twitter/accounts

# Add account (requires auth)
curl -X POST http://localhost:8000/api/twitter/accounts \
  -H "Authorization: Bearer mysecret" \
  -H "Content-Type: application/json" \
  -d '{"username":"paurooteri"}'

# Trigger refresh
curl -X POST "http://localhost:8000/api/twitter/summaries/refresh" \
  -H "Authorization: Bearer mysecret"

# Check summaries
curl http://localhost:8000/api/twitter/summaries
```

- [ ] **Step 3: Verify frontend**

```bash
cd frontend && npm run dev
```

Open `http://localhost:3000/twitter`:
- Nav shows "Twitter要約" link
- Page loads without errors
- Admin mode works (enter token, add account, refresh)

- [ ] **Step 4: Commit any integration fixes**

```bash
git add -A
git commit -m "fix: integration fixes for Twitter summarizer"
```
