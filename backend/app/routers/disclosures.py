from datetime import date, datetime, timedelta, timezone
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload
from app.database import get_db
from app.models import Disclosure, Stock
from app.schemas import DisclosureListResponse, DisclosureResponse

router = APIRouter(prefix="/api/disclosures", tags=["disclosures"])
JST = timezone(timedelta(hours=9))


@router.get("", response_model=DisclosureListResponse)
def list_disclosures(
    date: date | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    category: str | None = Query(None),
    stock_code: str | None = Query(None),
    q: str | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(Disclosure)

    if date:
        start = datetime(date.year, date.month, date.day, tzinfo=JST)
        end = start + timedelta(days=1)
        query = query.filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)
    else:
        if date_from:
            start = datetime(date_from.year, date_from.month, date_from.day, tzinfo=JST)
            query = query.filter(Disclosure.disclosed_at >= start)
        if date_to:
            end = datetime(date_to.year, date_to.month, date_to.day, tzinfo=JST) + timedelta(days=1)
            query = query.filter(Disclosure.disclosed_at < end)

    if category:
        query = query.filter(Disclosure.category == category)
    if stock_code:
        query = query.join(Stock).filter(Stock.code == stock_code)
    if q:
        query = query.filter(Disclosure.title.ilike(f"%{q}%"))

    total = query.count()
    items = (
        query.options(joinedload(Disclosure.stock))
        .order_by(Disclosure.disclosed_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return DisclosureListResponse(items=items, total=total)


@router.get("/{disclosure_id}", response_model=DisclosureResponse)
def get_disclosure(disclosure_id: int, db: Session = Depends(get_db)):
    disclosure = db.get(Disclosure, disclosure_id)
    if not disclosure:
        raise HTTPException(status_code=404, detail="Disclosure not found")
    return disclosure
