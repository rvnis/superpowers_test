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


class TwitterAccountResponse(BaseModel):
    id: int
    username: str
    display_name: str
    is_active: bool
    created_at: datetime
    model_config = {"from_attributes": True}


class TwitterAccountCreateRequest(BaseModel):
    username: str


class TwitterTweetResponse(BaseModel):
    id: int
    tweet_id: str
    text: str
    like_count: int
    retweet_count: int
    reply_count: int
    view_count: int
    tweeted_at: datetime
    model_config = {"from_attributes": True}


class TwitterSummaryResponse(BaseModel):
    id: int
    account: TwitterAccountResponse
    period_start: datetime
    period_end: datetime
    tweet_count: int
    summary_text: str
    created_at: datetime
    model_config = {"from_attributes": True}


class TwitterSummaryDetailResponse(TwitterSummaryResponse):
    tweets: list[TwitterTweetResponse]


class TwitterSummaryListResponse(BaseModel):
    items: list[TwitterSummaryResponse]
    total: int


# --- Segment schemas ---

class SegmentDataResponse(BaseModel):
    segment_name: str
    revenue: int | None
    operating_profit: int | None
    revenue_yoy: float | None
    operating_profit_yoy: float | None
    operating_margin: float | None
    model_config = {"from_attributes": True}


class SegmentReportResponse(BaseModel):
    fiscal_year: str
    quarter: int
    is_cumulative: bool
    period_label: str
    segments: list[SegmentDataResponse]
    model_config = {"from_attributes": True}


class SegmentStockResponse(BaseModel):
    stock_code: str
    stock_name: str
    reports: list[SegmentReportResponse]


class SegmentStockListItem(BaseModel):
    stock_code: str
    stock_name: str
    latest_quarter: str


class SegmentChartSeries(BaseModel):
    segments: list[str]
    revenue: list[dict]
    operating_profit: list[dict]
    operating_margin: list[dict]
