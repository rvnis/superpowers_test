from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Stock
from app.schemas import StockResponse, WatchlistAddRequest

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[StockResponse])
def list_watchlist(db: Session = Depends(get_db)):
    return db.query(Stock).filter(Stock.is_watchlist == True).all()


@router.post("", response_model=StockResponse)
def add_to_watchlist(req: WatchlistAddRequest, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.code == req.stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    stock.is_watchlist = True
    db.commit()
    db.refresh(stock)
    return stock


@router.delete("/{stock_id}")
def remove_from_watchlist(stock_id: int, db: Session = Depends(get_db)):
    stock = db.get(Stock, stock_id)
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    stock.is_watchlist = False
    db.commit()
    return {"ok": True}
