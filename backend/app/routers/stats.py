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
