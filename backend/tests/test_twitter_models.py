"""Tests for Twitter-related models: TwitterAccount, TwitterTweet, TwitterSummary, TwitterSummaryTweet."""
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import TwitterAccount, TwitterTweet, TwitterSummary, TwitterSummaryTweet


def test_twitter_account_creation(db_session):
    """Verify that a TwitterAccount can be created with correct default values."""
    account = TwitterAccount(username="test_user", display_name="Test User")
    db_session.add(account)
    db_session.commit()

    result = db_session.query(TwitterAccount).filter_by(username="test_user").first()
    assert result.id is not None
    assert result.username == "test_user"
    assert result.is_active is True
    assert result.created_at is not None


def test_twitter_tweet_belongs_to_account(db_session):
    """Verify that a TwitterTweet is correctly related to its TwitterAccount."""
    account = TwitterAccount(username="tweet_owner", display_name="Tweet Owner")
    db_session.add(account)
    db_session.commit()

    tweet = TwitterTweet(
        account_id=account.id,
        tweet_id="1234567890",
        text="Hello, world!",
        tweeted_at=datetime(2026, 3, 28, 10, 0, tzinfo=timezone.utc),
    )
    db_session.add(tweet)
    db_session.commit()

    result = db_session.query(TwitterTweet).filter_by(tweet_id="1234567890").first()
    assert result.account.username == "tweet_owner"
    assert result.text == "Hello, world!"


def test_twitter_summary_with_tweets(db_session):
    """Verify that a TwitterSummary can link multiple tweets via TwitterSummaryTweet."""
    account = TwitterAccount(username="summarized_user", display_name="Summarized User")
    db_session.add(account)
    db_session.commit()

    tweet1 = TwitterTweet(
        account_id=account.id,
        tweet_id="111",
        text="First tweet",
        tweeted_at=datetime(2026, 3, 28, 9, 0, tzinfo=timezone.utc),
    )
    tweet2 = TwitterTweet(
        account_id=account.id,
        tweet_id="222",
        text="Second tweet",
        tweeted_at=datetime(2026, 3, 28, 10, 0, tzinfo=timezone.utc),
    )
    db_session.add_all([tweet1, tweet2])
    db_session.commit()

    summary = TwitterSummary(
        account_id=account.id,
        period_start=datetime(2026, 3, 28, 0, 0, tzinfo=timezone.utc),
        period_end=datetime(2026, 3, 28, 12, 0, tzinfo=timezone.utc),
        tweet_count=2,
        summary_text="Two tweets were posted today.",
    )
    db_session.add(summary)
    db_session.commit()

    link1 = TwitterSummaryTweet(summary_id=summary.id, tweet_id=tweet1.id)
    link2 = TwitterSummaryTweet(summary_id=summary.id, tweet_id=tweet2.id)
    db_session.add_all([link1, link2])
    db_session.commit()

    result = db_session.query(TwitterSummary).first()
    assert len(result.summary_tweets) == 2
    assert result.account.username == "summarized_user"
    assert result.summary_tweets[0].tweet.text in ["First tweet", "Second tweet"]


def test_twitter_account_unique_username(db_session):
    """Verify that duplicate usernames raise an IntegrityError."""
    account1 = TwitterAccount(username="duplicate_user", display_name="User One")
    db_session.add(account1)
    db_session.commit()

    account2 = TwitterAccount(username="duplicate_user", display_name="User Two")
    db_session.add(account2)
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_twitter_tweet_unique_tweet_id(db_session):
    """Verify that duplicate tweet_ids raise an IntegrityError."""
    account = TwitterAccount(username="unique_tweet_owner", display_name="Owner")
    db_session.add(account)
    db_session.commit()

    tweet1 = TwitterTweet(
        account_id=account.id,
        tweet_id="DUPLICATE_ID",
        text="Original tweet",
        tweeted_at=datetime(2026, 3, 28, 10, 0, tzinfo=timezone.utc),
    )
    db_session.add(tweet1)
    db_session.commit()

    tweet2 = TwitterTweet(
        account_id=account.id,
        tweet_id="DUPLICATE_ID",
        text="Duplicate tweet",
        tweeted_at=datetime(2026, 3, 28, 11, 0, tzinfo=timezone.utc),
    )
    db_session.add(tweet2)
    with pytest.raises(IntegrityError):
        db_session.commit()
