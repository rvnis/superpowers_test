import pytest
from unittest.mock import patch, AsyncMock
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import TwitterAccount, TwitterSummary, TwitterTweet, TwitterSummaryTweet
from datetime import datetime, timezone

ADMIN_TOKEN = "test-admin-token"


@pytest.fixture
def test_db():
    # StaticPool ensures all connections share the same in-memory SQLite DB
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    session = Session()
    yield session
    session.close()
    Base.metadata.drop_all(engine)


@pytest.fixture
def client(test_db):
    # Reuse the same engine (and connection via StaticPool) for all sessions
    engine = test_db.get_bind()
    TestSession = sessionmaker(bind=engine, autocommit=False, autoflush=False)

    def override_get_db():
        session = TestSession()
        try:
            yield session
        finally:
            session.close()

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
