# backend/app/routers/segments.py
"""Segment analysis API endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import SegmentReport, SegmentData
from app.schemas import (
    SegmentChartSeries,
    SegmentStockListItem,
    SegmentStockResponse,
    SegmentReportResponse,
    SegmentDataResponse,
)

router = APIRouter(prefix="/api/segments", tags=["segments"])


@router.get("/stocks", response_model=list[SegmentStockListItem])
def list_stocks(db: Session = Depends(get_db)):
    """List stocks that have segment data."""
    from sqlalchemy import func

    stocks = (
        db.query(
            SegmentReport.stock_code,
            SegmentReport.stock_name,
            func.max(SegmentReport.period_label).label("latest_quarter"),
        )
        .group_by(SegmentReport.stock_code, SegmentReport.stock_name)
        .all()
    )
    return [
        SegmentStockListItem(
            stock_code=s.stock_code,
            stock_name=s.stock_name,
            latest_quarter=s.latest_quarter,
        )
        for s in stocks
    ]


@router.get("/{stock_code}/quarterly", response_model=SegmentStockResponse)
def get_quarterly_segments(
    stock_code: str,
    fiscal_year: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Get quarterly standalone segment data only."""
    return get_stock_segments(stock_code, fiscal_year, is_cumulative=False, db=db)


@router.get("/{stock_code}/chart", response_model=SegmentChartSeries)
def get_chart_data(
    stock_code: str,
    fiscal_year: str = Query(...),
    exclude_segments: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Get chart-ready time series data for Recharts visualization."""
    reports = (
        db.query(SegmentReport)
        .options(joinedload(SegmentReport.segments))
        .filter(
            SegmentReport.stock_code == stock_code,
            SegmentReport.fiscal_year == fiscal_year,
            SegmentReport.is_cumulative == False,  # noqa: E712
        )
        .order_by(SegmentReport.quarter)
        .all()
    )

    excluded = set(exclude_segments.split(",")) if exclude_segments else set()

    # Collect segment names from all reports
    all_segments: set[str] = set()
    for r in reports:
        for s in r.segments:
            if s.segment_name not in excluded:
                all_segments.add(s.segment_name)

    segments = sorted(all_segments)
    fy_short = fiscal_year.replace("-", "/")

    revenue_series = []
    profit_series = []
    margin_series = []

    for r in reports:
        period = f"{fy_short} {r.quarter}Q"
        seg_map = {s.segment_name: s for s in r.segments}

        rev_point: dict = {"period": period}
        prof_point: dict = {"period": period}
        margin_point: dict = {"period": period}

        for seg_name in segments:
            s = seg_map.get(seg_name)
            rev_point[seg_name] = s.revenue if s else None
            prof_point[seg_name] = s.operating_profit if s else None
            margin_point[seg_name] = s.operating_margin if s else None

        revenue_series.append(rev_point)
        profit_series.append(prof_point)
        margin_series.append(margin_point)

    return SegmentChartSeries(
        segments=segments,
        revenue=revenue_series,
        operating_profit=profit_series,
        operating_margin=margin_series,
    )


@router.get("/{stock_code}", response_model=SegmentStockResponse)
def get_stock_segments(
    stock_code: str,
    fiscal_year: str | None = Query(None),
    is_cumulative: bool | None = Query(None),
    db: Session = Depends(get_db),
):
    """Get all segment reports for a stock."""
    query = (
        db.query(SegmentReport)
        .options(joinedload(SegmentReport.segments))
        .filter(SegmentReport.stock_code == stock_code)
    )
    if fiscal_year:
        query = query.filter(SegmentReport.fiscal_year == fiscal_year)
    if is_cumulative is not None:
        query = query.filter(SegmentReport.is_cumulative == is_cumulative)  # noqa: E712

    reports = query.order_by(SegmentReport.fiscal_year, SegmentReport.quarter).all()

    stock_name = reports[0].stock_name if reports else ""

    return SegmentStockResponse(
        stock_code=stock_code,
        stock_name=stock_name,
        reports=[
            SegmentReportResponse(
                fiscal_year=r.fiscal_year,
                quarter=r.quarter,
                is_cumulative=r.is_cumulative,
                period_label=r.period_label,
                segments=[
                    SegmentDataResponse(
                        segment_name=s.segment_name,
                        revenue=s.revenue,
                        operating_profit=s.operating_profit,
                        revenue_yoy=s.revenue_yoy,
                        operating_profit_yoy=s.operating_profit_yoy,
                        operating_margin=s.operating_margin,
                    )
                    for s in r.segments
                ],
            )
            for r in reports
        ],
    )
