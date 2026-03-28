import asyncio
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Disclosure, Stock, NotificationLog, NotificationDisclosure
from app.services.classifier import classify_disclosure
from app.services.pdf_extractor import extract_text_from_pdf
from app.services.scraper import fetch_disclosure_list, fetch_pdf
from app.services.summarizer import summarize_disclosure
from app.services.notifier_discord import build_discord_payload, send_discord_notification
from app.services.notifier_line import build_line_message, send_line_notification
from app.models import TwitterAccount, TwitterTweet, TwitterSummary, TwitterSummaryTweet
from app.services.twitter_fetcher import fetch_user_tweets
from app.services.twitter_summarizer import summarize_tweets
from app.services.notifier_discord import build_twitter_discord_payload
from app.services.notifier_line import build_twitter_line_message

logger = logging.getLogger(__name__)
JST = timezone(timedelta(hours=9))
scheduler = AsyncIOScheduler(timezone="Asia/Tokyo")


async def scrape_job():
    """Fetch new disclosures from TDNET and store them."""
    logger.info("Starting TDNET scrape job")
    db = SessionLocal()
    try:
        disclosures = await fetch_disclosure_list()
        new_count = 0

        for d in disclosures:
            existing = db.query(Disclosure).filter(Disclosure.tdnet_doc_id == d.doc_id).first()
            if existing:
                continue

            stock = db.query(Stock).filter(Stock.code == d.stock_code).first()
            if not stock:
                stock = Stock(code=d.stock_code, name=d.stock_name)
                db.add(stock)
                db.flush()

            category = classify_disclosure(d.title)

            disclosure = Disclosure(
                tdnet_doc_id=d.doc_id,
                stock_id=stock.id,
                title=d.title,
                category=category,
                pdf_url=d.pdf_url,
                disclosed_at=d.disclosed_at,
            )
            db.add(disclosure)
            new_count += 1

        db.commit()
        logger.info(f"Scrape complete: {new_count} new disclosures")
        await summarize_job(db)

    except Exception:
        logger.exception("Scrape job failed")
        db.rollback()
    finally:
        db.close()


async def summarize_job(db: Session | None = None):
    """Summarize unsummarized disclosures."""
    own_session = db is None
    if own_session:
        db = SessionLocal()

    try:
        watchlist_codes = {s.code for s in db.query(Stock).filter(Stock.is_watchlist == True).all()}
        unsummarized = db.query(Disclosure).filter(Disclosure.summary == None).all()

        for disclosure in unsummarized:
            should_summarize = (
                disclosure.stock and disclosure.stock.code in watchlist_codes
            ) or disclosure.category in ("決算短信", "業績予想", "配当")

            if not should_summarize:
                continue

            if not disclosure.pdf_text and disclosure.pdf_url:
                try:
                    pdf_bytes = await fetch_pdf(disclosure.pdf_url)
                    disclosure.pdf_text = extract_text_from_pdf(pdf_bytes)
                except Exception:
                    logger.exception(f"PDF fetch failed: {disclosure.pdf_url}")
                    continue

            if disclosure.pdf_text:
                try:
                    disclosure.summary = summarize_disclosure(
                        category=disclosure.category,
                        title=disclosure.title,
                        text=disclosure.pdf_text,
                    )
                except Exception:
                    logger.exception(f"Summarization failed: {disclosure.id}")

        db.commit()
    except Exception:
        logger.exception("Summarize job failed")
        db.rollback()
    finally:
        if own_session:
            db.close()


async def notification_job():
    """Send daily summary notification to Discord and LINE."""
    logger.info("Starting notification job")
    db = SessionLocal()
    try:
        today = datetime.now(JST).date()
        start = datetime(today.year, today.month, today.day, tzinfo=JST)
        end = start + timedelta(days=1)

        disclosures = (
            db.query(Disclosure)
            .filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)
            .all()
        )

        if not disclosures:
            logger.info("No disclosures today, skipping notification")
            return

        stats: dict[str, int] = {}
        watchlist_items: list[dict] = []

        for d in disclosures:
            stats[d.category] = stats.get(d.category, 0) + 1
            if d.stock and d.stock.is_watchlist:
                watchlist_items.append({
                    "stock_code": d.stock.code,
                    "stock_name": d.stock.name,
                    "title": d.title,
                    "summary": d.summary,
                })

        date_str = today.isoformat()

        try:
            discord_payload = build_discord_payload(date_str, watchlist_items, stats)
            await send_discord_notification(discord_payload)
        except Exception:
            logger.exception("Discord notification failed")

        try:
            line_message = build_line_message(date_str, watchlist_items, stats)
            await send_line_notification(line_message)
        except Exception:
            logger.exception("LINE notification failed")

        notification = NotificationLog(
            channel="discord+line",
            payload={"stats": stats, "watchlist_count": len(watchlist_items)},
        )
        db.add(notification)
        db.flush()
        for d in disclosures:
            db.add(NotificationDisclosure(
                notification_id=notification.id,
                disclosure_id=d.id,
            ))
        db.commit()
        logger.info(f"Notification sent: {len(disclosures)} disclosures")

    except Exception:
        logger.exception("Notification job failed")
        db.rollback()
    finally:
        db.close()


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
                unsummarized = (
                    db.query(TwitterTweet)
                    .filter(
                        TwitterTweet.account_id == account.id,
                        ~TwitterTweet.id.in_(summarized_tweet_ids) if summarized_tweet_ids else True,
                    )
                    .order_by(TwitterTweet.tweeted_at.asc())
                    .all()
                )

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


def configure_scheduler():
    """Add jobs to scheduler. Called once at app startup."""
    hour, minute = settings.notification_time.split(":")

    scheduler.add_job(
        scrape_job,
        CronTrigger(day_of_week="mon-fri", hour="9-17", minute=f"*/{settings.scrape_interval_minutes}", timezone="Asia/Tokyo"),
        id="scrape_job",
        replace_existing=True,
    )

    scheduler.add_job(
        notification_job,
        CronTrigger(day_of_week="mon-fri", hour=int(hour), minute=int(minute), timezone="Asia/Tokyo"),
        id="notification_job",
        replace_existing=True,
    )

    from apscheduler.triggers.interval import IntervalTrigger

    scheduler.add_job(
        twitter_fetch_summarize_job,
        IntervalTrigger(hours=settings.twitter_fetch_interval_hours),
        id="twitter_fetch_summarize_job",
        replace_existing=True,
    )
