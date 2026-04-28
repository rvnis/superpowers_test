from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Stock
from app.schemas import StockResponse

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("", response_model=list[StockResponse])
def list_stocks(db: Session = Depends(get_db)):
    return db.query(Stock).all()


@router.get("/search", response_model=list[StockResponse])
def search_stocks(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    return (
        db.query(Stock)
        .filter(Stock.code.ilike(f"%{q}%") | Stock.name.ilike(f"%{q}%"))
        .limit(20)
        .all()
    )
