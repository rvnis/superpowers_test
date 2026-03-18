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
