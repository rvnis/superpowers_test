from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Stock(Base):
    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True)
    code = Column(String(5), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    is_watchlist = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    disclosures = relationship("Disclosure", back_populates="stock")


class Disclosure(Base):
    __tablename__ = "disclosures"

    id = Column(Integer, primary_key=True)
    tdnet_doc_id = Column(String(100), unique=True)
    stock_id = Column(Integer, ForeignKey("stocks.id"))
    title = Column(String(500), nullable=False)
    category = Column(String(50), nullable=False)
    pdf_url = Column(Text)
    pdf_text = Column(Text)
    summary = Column(JSON)
    disclosed_at = Column(DateTime(timezone=True), nullable=False)
    raw_html = Column(Text)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    stock = relationship("Stock", back_populates="disclosures")
    notifications = relationship("NotificationDisclosure", back_populates="disclosure")

    __table_args__ = (
        Index("idx_disclosures_stock_disclosed", "stock_id", "disclosed_at"),
        Index("idx_disclosures_category", "category"),
        Index("idx_disclosures_disclosed_at", "disclosed_at"),
    )


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True)
    channel = Column(String(20), nullable=False)
    sent_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    payload = Column(JSON)

    disclosures = relationship("NotificationDisclosure", back_populates="notification")


class NotificationDisclosure(Base):
    __tablename__ = "notification_disclosures"

    notification_id = Column(Integer, ForeignKey("notification_logs.id"), primary_key=True)
    disclosure_id = Column(Integer, ForeignKey("disclosures.id"), primary_key=True)

    notification = relationship("NotificationLog", back_populates="disclosures")
    disclosure = relationship("Disclosure", back_populates="notifications")


class TwitterAccount(Base):
    """Represents a Twitter account being monitored for tweets."""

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
    """Represents a single tweet fetched from a monitored Twitter account."""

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

    __table_args__ = (Index("idx_twitter_tweets_account_tweeted", "account_id", "tweeted_at"),)


class TwitterSummary(Base):
    """Represents an AI-generated summary of tweets from a monitored account for a given period."""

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

    __table_args__ = (Index("idx_twitter_summaries_account_period", "account_id", "period_end"),)


class TwitterSummaryTweet(Base):
    """Join table linking TwitterSummary records to the TwitterTweet records they include."""

    __tablename__ = "twitter_summary_tweets"

    summary_id = Column(Integer, ForeignKey("twitter_summaries.id"), primary_key=True)
    tweet_id = Column(Integer, ForeignKey("twitter_tweets.id"), primary_key=True)

    summary = relationship("TwitterSummary", back_populates="summary_tweets")
    tweet = relationship("TwitterTweet", back_populates="summary_links")
