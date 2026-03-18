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


@router.post("/extract-all")
async def extract_all_pdfs(
    date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    """Extract PDF text for all disclosures on a given date that don't have text yet."""
    from app.services.scraper import fetch_pdf
    from app.services.pdf_extractor import extract_text_from_pdf

    query = db.query(Disclosure).filter(Disclosure.pdf_text == None, Disclosure.pdf_url != None)

    if date:
        start = datetime(date.year, date.month, date.day, tzinfo=JST)
        end = start + timedelta(days=1)
        query = query.filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)

    disclosures = query.limit(10).all()  # Limit to 10 at a time to avoid timeout
    extracted = 0
    errors = 0

    for d in disclosures:
        try:
            pdf_bytes = await fetch_pdf(d.pdf_url)
            d.pdf_text = extract_text_from_pdf(pdf_bytes)
            extracted += 1
        except Exception:
            errors += 1

    db.commit()
    return {"extracted": extracted, "errors": errors, "remaining": query.count()}


@router.get("/{disclosure_id}", response_model=DisclosureResponse)
def get_disclosure(disclosure_id: int, db: Session = Depends(get_db)):
    disclosure = db.get(Disclosure, disclosure_id)
    if not disclosure:
        raise HTTPException(status_code=404, detail="Disclosure not found")
    return disclosure


@router.post("/{disclosure_id}/extract-pdf")
async def extract_pdf_text(disclosure_id: int, db: Session = Depends(get_db)):
    """Extract text from the disclosure's PDF and store it."""
    disclosure = db.query(Disclosure).get(disclosure_id)
    if not disclosure:
        raise HTTPException(status_code=404, detail="Disclosure not found")

    if disclosure.pdf_text:
        return {"id": disclosure_id, "pdf_text": disclosure.pdf_text, "cached": True}

    if not disclosure.pdf_url:
        raise HTTPException(status_code=400, detail="No PDF URL available")

    from app.services.scraper import fetch_pdf
    from app.services.pdf_extractor import extract_text_from_pdf

    pdf_bytes = await fetch_pdf(disclosure.pdf_url)
    text = extract_text_from_pdf(pdf_bytes)

    disclosure.pdf_text = text
    db.commit()

    return {"id": disclosure_id, "pdf_text": text, "cached": False}
