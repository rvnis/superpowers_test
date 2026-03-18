from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Disclosure
from app.schemas import DailyStatsResponse

router = APIRouter(prefix="/api", tags=["stats"])
JST = timezone(timedelta(hours=9))



@router.get("/stats/daily", response_model=DailyStatsResponse)
def daily_stats(date: date | None = Query(None), db: Session = Depends(get_db)):
    target = date or datetime.now(JST).date()
    start = datetime(target.year, target.month, target.day, tzinfo=JST)
    end = start + timedelta(days=1)

    rows = (
        db.query(Disclosure.category, func.count())
        .filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)
        .group_by(Disclosure.category)
        .all()
    )

    by_category = {cat: count for cat, count in rows}
    total = sum(by_category.values())
    return DailyStatsResponse(date=str(target), total=total, by_category=by_category)


@router.post("/notifications/test")
async def test_notification(db: Session = Depends(get_db)):
    """Manually trigger a notification for today's disclosures (for testing)."""
    from app.services.notifier_discord import build_discord_payload, send_discord_notification
    from app.services.notifier_line import build_line_message, send_line_notification

    today = datetime.now(JST).date()
    start = datetime(today.year, today.month, today.day, tzinfo=JST)
    end = start + timedelta(days=1)

    disclosures = db.query(Disclosure).filter(
        Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end
    ).all()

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
    errors = []

    try:
        payload = build_discord_payload(date_str, watchlist_items, stats)
        await send_discord_notification(payload)
    except Exception as e:
        errors.append(f"Discord: {e}")

    try:
        message = build_line_message(date_str, watchlist_items, stats)
        await send_line_notification(message)
    except Exception as e:
        errors.append(f"LINE: {e}")

    return {
        "date": date_str,
        "disclosures_count": len(disclosures),
        "watchlist_count": len(watchlist_items),
        "stats": stats,
        "errors": errors,
    }


@router.post("/scrape/trigger")
async def trigger_scrape(db: Session = Depends(get_db)):
    """Manually trigger a scrape job (for testing)."""
    from app.services.scraper import fetch_disclosure_list
    from app.services.classifier import classify_disclosure
    from app.models import Stock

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
    return {"new_disclosures": new_count, "total_fetched": len(disclosures)}
