from datetime import datetime
from pydantic import BaseModel


class StockBase(BaseModel):
    code: str
    name: str


class StockResponse(StockBase):
    id: int
    is_watchlist: bool
    model_config = {"from_attributes": True}


class DisclosureResponse(BaseModel):
    id: int
    tdnet_doc_id: str | None
    stock: StockResponse | None
    title: str
    category: str
    pdf_url: str | None
    summary: dict | None
    pdf_text: str | None
    disclosed_at: datetime
    model_config = {"from_attributes": True}


class DisclosureListResponse(BaseModel):
    items: list[DisclosureResponse]
    total: int


class WatchlistAddRequest(BaseModel):
    stock_code: str


class DailyStatsResponse(BaseModel):
    date: str
    total: int
    by_category: dict[str, int]
