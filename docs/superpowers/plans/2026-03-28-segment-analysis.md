# Segment Analysis Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add segment data extraction from earnings reports, quarterly standalone calculations, and interactive charts for segment-level financial analysis.

**Architecture:** Extend the existing FastAPI + Next.js app with two new DB tables (SegmentReport, SegmentData), a CLI import script, a new API router, and frontend pages with Recharts for visualization. Data entry is via CLI (invoked by Claude Code after PDF extraction).

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy, Next.js 14, TypeScript, Tailwind CSS, Recharts

**Spec:** `docs/superpowers/specs/2026-03-28-segment-analysis-design.md`

---

## File Structure

```
backend/
  app/
    models.py                          # Modify: add SegmentReport, SegmentData
    schemas.py                         # Modify: add segment-related Pydantic schemas
    main.py                            # Modify: register segments router
    routers/
      segments.py                      # Create: segment API endpoints
    services/
      segment_calculator.py            # Create: quarterly standalone calculation logic
  tests/
    test_segment_models.py             # Create: model tests
    test_segment_calculator.py         # Create: quarterly calculation tests
    test_segment_router.py             # Create: API endpoint tests
scripts/
  import_segment.py                    # Create: CLI import script
frontend/
  src/
    app/
      layout.tsx                       # Modify: add nav link
      segments/
        page.tsx                       # Create: stock list page
        [stockCode]/
          page.tsx                     # Create: stock detail page with charts
    components/
      segment-table.tsx                # Create: segment × quarter matrix table
      segment-charts.tsx               # Create: Recharts bar + line charts
    lib/
      api.ts                           # Modify: add segment API functions
```

---

## Task 1: Data Models

**Files:**
- Modify: `backend/app/models.py`
- Create: `backend/tests/test_segment_models.py`

- [ ] **Step 1: Write failing tests for segment models**

```python
# backend/tests/test_segment_models.py
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import SegmentReport, SegmentData


def test_segment_report_creation(db_session):
    report = SegmentReport(
        stock_code="9369", stock_name="キユソ流通",
        fiscal_year="2026-11", quarter=1, is_cumulative=True,
        period_label="2026年11月期 1Q",
    )
    db_session.add(report)
    db_session.commit()

    assert report.id is not None
    assert report.stock_code == "9369"
    assert report.created_at is not None


def test_segment_data_belongs_to_report(db_session):
    report = SegmentReport(
        stock_code="9369", stock_name="キユソ流通",
        fiscal_year="2026-11", quarter=1, is_cumulative=True,
        period_label="2026年11月期 1Q",
    )
    db_session.add(report)
    db_session.flush()

    data = SegmentData(
        report_id=report.id, segment_name="共同物流事業",
        revenue=33832, operating_profit=550,
        revenue_yoy=2.3, operating_profit_yoy=-26.1,
    )
    db_session.add(data)
    db_session.commit()

    assert data.report.stock_code == "9369"
    assert len(report.segments) == 1
    assert data.operating_margin == pytest.approx(1.63, rel=0.01)


def test_segment_report_unique_constraint(db_session):
    r1 = SegmentReport(
        stock_code="9369", stock_name="A",
        fiscal_year="2026-11", quarter=1, is_cumulative=True,
        period_label="1Q",
    )
    r2 = SegmentReport(
        stock_code="9369", stock_name="A",
        fiscal_year="2026-11", quarter=1, is_cumulative=True,
        period_label="1Q",
    )
    db_session.add(r1)
    db_session.commit()
    db_session.add(r2)
    with pytest.raises(IntegrityError):
        db_session.commit()


def test_operating_margin_null_when_revenue_zero(db_session):
    report = SegmentReport(
        stock_code="1234", stock_name="Test",
        fiscal_year="2026-03", quarter=1, is_cumulative=True,
        period_label="1Q",
    )
    db_session.add(report)
    db_session.flush()

    data = SegmentData(
        report_id=report.id, segment_name="調整額",
        revenue=0, operating_profit=-100,
    )
    db_session.add(data)
    db_session.commit()

    assert data.operating_margin is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_segment_models.py -v`
Expected: ImportError — SegmentReport, SegmentData not found

- [ ] **Step 3: Implement models**

In `backend/app/models.py`, add `Float` to the Column type imports, then add after the Twitter model classes:

```python
class SegmentReport(Base):
    """A single earnings report's segment data for a specific quarter."""

    __tablename__ = "segment_reports"

    id = Column(Integer, primary_key=True)
    stock_code = Column(String(5), nullable=False)
    stock_name = Column(String(255), nullable=False)
    fiscal_year = Column(String(10), nullable=False)
    quarter = Column(Integer, nullable=False)
    is_cumulative = Column(Boolean, nullable=False, default=True)
    period_label = Column(String(50), nullable=False)
    pdf_url = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    segments = relationship("SegmentData", back_populates="report", cascade="all, delete-orphan")

    __table_args__ = (
        Index("uq_segment_report", "stock_code", "fiscal_year", "quarter", "is_cumulative", unique=True),
    )


class SegmentData(Base):
    """Financial data for one segment within a report."""

    __tablename__ = "segment_data"

    id = Column(Integer, primary_key=True)
    report_id = Column(Integer, ForeignKey("segment_reports.id", ondelete="CASCADE"), nullable=False)
    segment_name = Column(String(100), nullable=False)
    revenue = Column(Integer, nullable=True)
    operating_profit = Column(Integer, nullable=True)
    revenue_yoy = Column(Float, nullable=True)
    operating_profit_yoy = Column(Float, nullable=True)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

    report = relationship("SegmentReport", back_populates="segments")

    __table_args__ = (
        Index("uq_segment_data", "report_id", "segment_name", unique=True),
    )

    @property
    def operating_margin(self) -> float | None:
        """Calculate operating margin as percentage."""
        if not self.revenue or self.revenue == 0:
            return None
        return round(self.operating_profit / self.revenue * 100, 2)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_segment_models.py -v`
Expected: All 4 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/models.py backend/tests/test_segment_models.py
git commit -m "feat: add SegmentReport and SegmentData models"
```

---

## Task 2: Pydantic Schemas

**Files:**
- Modify: `backend/app/schemas.py`

- [ ] **Step 1: Add segment schemas**

Append to `backend/app/schemas.py`:

```python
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
```

- [ ] **Step 2: Commit**

```bash
git add backend/app/schemas.py
git commit -m "feat: add Pydantic schemas for segment endpoints"
```

---

## Task 3: Quarterly Calculation Service

**Files:**
- Create: `backend/app/services/segment_calculator.py`
- Create: `backend/tests/test_segment_calculator.py`

- [ ] **Step 1: Write failing tests**

```python
# backend/tests/test_segment_calculator.py
from app.services.segment_calculator import calculate_standalone_segments, calculate_yoy


def test_q1_standalone_equals_cumulative():
    cumulative = [
        {"segment_name": "事業A", "revenue": 1000, "operating_profit": 100},
        {"segment_name": "全社合計", "revenue": 2000, "operating_profit": 200},
    ]
    result = calculate_standalone_segments(quarter=1, cumulative=cumulative, prev_cumulative=None)
    assert result[0]["revenue"] == 1000
    assert result[0]["operating_profit"] == 100


def test_q2_standalone_is_difference():
    q2_cum = [
        {"segment_name": "事業A", "revenue": 3000, "operating_profit": 250},
        {"segment_name": "全社合計", "revenue": 5000, "operating_profit": 400},
    ]
    q1_cum = [
        {"segment_name": "事業A", "revenue": 1000, "operating_profit": 100},
        {"segment_name": "全社合計", "revenue": 2000, "operating_profit": 200},
    ]
    result = calculate_standalone_segments(quarter=2, cumulative=q2_cum, prev_cumulative=q1_cum)
    assert result[0]["segment_name"] == "事業A"
    assert result[0]["revenue"] == 2000
    assert result[0]["operating_profit"] == 150
    assert result[1]["revenue"] == 3000


def test_segment_missing_in_prev_uses_cumulative():
    q2_cum = [
        {"segment_name": "新事業", "revenue": 500, "operating_profit": 50},
    ]
    q1_cum = []
    result = calculate_standalone_segments(quarter=2, cumulative=q2_cum, prev_cumulative=q1_cum)
    assert result[0]["revenue"] == 500


def test_standalone_without_prev_quarter_returns_none():
    q3_cum = [
        {"segment_name": "事業A", "revenue": 6000, "operating_profit": 600},
    ]
    result = calculate_standalone_segments(quarter=3, cumulative=q3_cum, prev_cumulative=None)
    assert result is None


def test_calculate_yoy():
    current = [{"segment_name": "事業A", "revenue": 1200, "operating_profit": 150}]
    previous = [{"segment_name": "事業A", "revenue": 1000, "operating_profit": 100}]
    result = calculate_yoy(current, previous)
    assert result[0]["revenue_yoy"] == 20.0
    assert result[0]["operating_profit_yoy"] == 50.0


def test_calculate_yoy_no_previous():
    current = [{"segment_name": "事業A", "revenue": 1200, "operating_profit": 150}]
    result = calculate_yoy(current, None)
    assert result[0]["revenue_yoy"] is None
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_segment_calculator.py -v`
Expected: ImportError

- [ ] **Step 3: Implement calculation service**

```python
# backend/app/services/segment_calculator.py
"""Quarterly standalone calculation and YoY comparison for segment data."""


def calculate_standalone_segments(
    quarter: int,
    cumulative: list[dict],
    prev_cumulative: list[dict] | None,
) -> list[dict] | None:
    """Calculate quarterly standalone values from cumulative data.

    Args:
        quarter: Current quarter (1-4).
        cumulative: Current quarter cumulative segment data.
        prev_cumulative: Previous quarter cumulative segment data (None if Q1 or unavailable).

    Returns:
        List of standalone segment dicts, or None if prev_cumulative is needed but missing.
    """
    if quarter == 1:
        # Q1 standalone equals cumulative
        return [
            {
                "segment_name": s["segment_name"],
                "revenue": s.get("revenue"),
                "operating_profit": s.get("operating_profit"),
            }
            for s in cumulative
        ]

    if prev_cumulative is None:
        return None

    # Build lookup for previous quarter
    prev_by_name = {s["segment_name"]: s for s in prev_cumulative}

    result = []
    for seg in cumulative:
        name = seg["segment_name"]
        prev = prev_by_name.get(name)

        if prev is None:
            # Segment not in previous quarter — use cumulative as standalone
            result.append({
                "segment_name": name,
                "revenue": seg.get("revenue"),
                "operating_profit": seg.get("operating_profit"),
            })
        else:
            rev = None
            if seg.get("revenue") is not None and prev.get("revenue") is not None:
                rev = seg["revenue"] - prev["revenue"]
            op = None
            if seg.get("operating_profit") is not None and prev.get("operating_profit") is not None:
                op = seg["operating_profit"] - prev["operating_profit"]
            result.append({
                "segment_name": name,
                "revenue": rev,
                "operating_profit": op,
            })

    return result


def calculate_yoy(
    current: list[dict],
    previous: list[dict] | None,
) -> list[dict]:
    """Calculate year-over-year change percentages.

    Args:
        current: Current period segment data.
        previous: Same period previous year segment data.

    Returns:
        List of dicts with revenue_yoy and operating_profit_yoy added.
    """
    if previous is None:
        return [
            {**s, "revenue_yoy": None, "operating_profit_yoy": None}
            for s in current
        ]

    prev_by_name = {s["segment_name"]: s for s in previous}

    result = []
    for seg in current:
        prev = prev_by_name.get(seg["segment_name"])
        rev_yoy = None
        op_yoy = None

        if prev:
            prev_rev = prev.get("revenue")
            prev_op = prev.get("operating_profit")
            cur_rev = seg.get("revenue")
            cur_op = seg.get("operating_profit")

            if prev_rev and cur_rev is not None:
                rev_yoy = round((cur_rev - prev_rev) / abs(prev_rev) * 100, 1)
            if prev_op and cur_op is not None:
                op_yoy = round((cur_op - prev_op) / abs(prev_op) * 100, 1)

        result.append({**seg, "revenue_yoy": rev_yoy, "operating_profit_yoy": op_yoy})

    return result
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_segment_calculator.py -v`
Expected: All 6 tests PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/segment_calculator.py backend/tests/test_segment_calculator.py
git commit -m "feat: add quarterly standalone and YoY calculation service"
```

---

## Task 4: CLI Import Script

**Files:**
- Create: `scripts/import_segment.py`

- [ ] **Step 1: Create import script**

```python
#!/usr/bin/env python3
"""Import segment data from JSON into the database.

Usage:
    python scripts/import_segment.py --stock-code 9369 --stock-name "キユソ流通" \
        --fiscal-year 2026-11 --quarter 1 --data '[...]'
    python scripts/import_segment.py --stock-code 9369 --fiscal-year 2026-11 --quarter 1 \
        --file data/segments/9369_2026-11_1Q.json
    python scripts/import_segment.py --stock-code 9369 --fiscal-year 2026-11 --quarter 1 --delete
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "backend"))

from app.database import Base, get_engine, SessionLocal  # noqa: E402
from app.config import settings  # noqa: E402
from app.models import SegmentReport, SegmentData  # noqa: E402
from app.services.segment_calculator import calculate_standalone_segments  # noqa: E402


def get_db_url() -> str:
    """Get database URL, defaulting to local SQLite."""
    import os
    return os.environ.get("DATABASE_URL", "sqlite:///./dev.db")


def ensure_tables(engine):
    """Create tables if they don't exist."""
    Base.metadata.create_all(engine)


def upsert_report(db, stock_code: str, stock_name: str, fiscal_year: str,
                   quarter: int, is_cumulative: bool, period_label: str,
                   segments_data: list[dict], pdf_url: str | None = None) -> SegmentReport:
    """Insert or update a segment report with its data."""
    # Find existing report
    existing = db.query(SegmentReport).filter(
        SegmentReport.stock_code == stock_code,
        SegmentReport.fiscal_year == fiscal_year,
        SegmentReport.quarter == quarter,
        SegmentReport.is_cumulative == is_cumulative,
    ).first()

    if existing:
        # Delete old segment data
        db.query(SegmentData).filter(SegmentData.report_id == existing.id).delete()
        report = existing
        report.stock_name = stock_name
        report.period_label = period_label
        if pdf_url:
            report.pdf_url = pdf_url
    else:
        report = SegmentReport(
            stock_code=stock_code, stock_name=stock_name,
            fiscal_year=fiscal_year, quarter=quarter,
            is_cumulative=is_cumulative, period_label=period_label,
            pdf_url=pdf_url,
        )
        db.add(report)

    db.flush()

    # Add segment data
    for seg in segments_data:
        revenue = seg.get("revenue")
        operating_profit = seg.get("operating_profit")

        data = SegmentData(
            report_id=report.id,
            segment_name=seg["segment_name"],
            revenue=revenue,
            operating_profit=operating_profit,
            revenue_yoy=seg.get("revenue_yoy"),
            operating_profit_yoy=seg.get("operating_profit_yoy"),
        )
        db.add(data)

    return report


def recalculate_standalones(db, stock_code: str, fiscal_year: str, from_quarter: int):
    """Recalculate standalone records for quarters >= from_quarter."""
    for q in range(max(from_quarter, 1), 5):
        cum_report = db.query(SegmentReport).filter(
            SegmentReport.stock_code == stock_code,
            SegmentReport.fiscal_year == fiscal_year,
            SegmentReport.quarter == q,
            SegmentReport.is_cumulative == True,
        ).first()

        if not cum_report:
            continue

        cum_data = [
            {"segment_name": s.segment_name, "revenue": s.revenue, "operating_profit": s.operating_profit}
            for s in cum_report.segments
        ]

        # Get previous quarter cumulative
        prev_data = None
        if q > 1:
            prev_report = db.query(SegmentReport).filter(
                SegmentReport.stock_code == stock_code,
                SegmentReport.fiscal_year == fiscal_year,
                SegmentReport.quarter == q - 1,
                SegmentReport.is_cumulative == True,
            ).first()
            if prev_report:
                prev_data = [
                    {"segment_name": s.segment_name, "revenue": s.revenue, "operating_profit": s.operating_profit}
                    for s in prev_report.segments
                ]

        standalone = calculate_standalone_segments(q, cum_data, prev_data)
        if standalone is None:
            continue

        period_label = cum_report.period_label
        upsert_report(
            db, stock_code, cum_report.stock_name, fiscal_year, q,
            is_cumulative=False, period_label=period_label,
            segments_data=standalone,
        )
        print(f"  Standalone Q{q} calculated")


def main():
    parser = argparse.ArgumentParser(description="Import segment data")
    parser.add_argument("--stock-code", required=True)
    parser.add_argument("--stock-name", default="")
    parser.add_argument("--fiscal-year", required=True)
    parser.add_argument("--quarter", type=int, required=True)
    parser.add_argument("--data", help="JSON string of segment data")
    parser.add_argument("--file", help="Path to JSON file")
    parser.add_argument("--pdf-url", help="Source PDF URL")
    parser.add_argument("--delete", action="store_true", help="Delete report instead of importing")
    args = parser.parse_args()

    if args.quarter not in (1, 2, 3, 4):
        print("ERROR: quarter must be 1, 2, 3, or 4")
        sys.exit(1)

    settings.database_url = get_db_url()
    engine = get_engine()
    ensure_tables(engine)
    db = SessionLocal()

    try:
        if args.delete:
            deleted = db.query(SegmentReport).filter(
                SegmentReport.stock_code == args.stock_code,
                SegmentReport.fiscal_year == args.fiscal_year,
                SegmentReport.quarter == args.quarter,
            ).delete()
            db.commit()
            print(f"Deleted {deleted} reports for {args.stock_code} {args.fiscal_year} Q{args.quarter}")
            return

        # Load segment data
        if args.file:
            segments_data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        elif args.data:
            segments_data = json.loads(args.data)
        else:
            print("ERROR: --data or --file is required")
            sys.exit(1)

        # Validate
        names = [s["segment_name"] for s in segments_data]
        if len(names) != len(set(names)):
            print("ERROR: duplicate segment_name found")
            sys.exit(1)

        period_label = f"{args.fiscal_year.replace('-', '年')}月期 {args.quarter}Q"

        # Import cumulative
        upsert_report(
            db, args.stock_code, args.stock_name, args.fiscal_year, args.quarter,
            is_cumulative=True, period_label=period_label,
            segments_data=segments_data, pdf_url=args.pdf_url,
        )
        print(f"Imported {args.stock_code} {args.fiscal_year} Q{args.quarter} ({len(segments_data)} segments)")

        # Recalculate standalones
        recalculate_standalones(db, args.stock_code, args.fiscal_year, args.quarter)

        db.commit()
        print("Done!")

    except Exception as e:
        db.rollback()
        print(f"ERROR: {e}")
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Test locally with the Kyuso data**

```bash
cd /workspaces/superpowers_test
DATABASE_URL="sqlite:///./dev.db" python scripts/import_segment.py \
  --stock-code 9369 --stock-name "キユソ流通" \
  --fiscal-year 2026-11 --quarter 1 \
  --data '[
    {"segment_name": "共同物流事業", "revenue": 33832, "operating_profit": 550, "revenue_yoy": 2.3, "operating_profit_yoy": -26.1},
    {"segment_name": "専用物流事業", "revenue": 9727, "operating_profit": 291, "revenue_yoy": 2.0, "operating_profit_yoy": 42.6},
    {"segment_name": "関連事業", "revenue": 6528, "operating_profit": 439, "revenue_yoy": 10.3, "operating_profit_yoy": 65.4},
    {"segment_name": "全社合計", "revenue": 50089, "operating_profit": 1289, "revenue_yoy": 3.2, "operating_profit_yoy": 5.4}
  ]'
```

Expected: "Imported 9369 2026-11 Q1 (4 segments)" and "Standalone Q1 calculated"

- [ ] **Step 3: Commit**

```bash
git add scripts/import_segment.py
git commit -m "feat: add CLI script for segment data import"
```

---

## Task 5: API Router

**Files:**
- Create: `backend/app/routers/segments.py`
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_segment_router.py`

- [ ] **Step 1: Write failing tests**

```python
# backend/tests/test_segment_router.py
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import SegmentReport, SegmentData


def make_test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


Session = make_test_db()


def get_test_db():
    db = Session()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = get_test_db


def setup_function():
    db = Session()
    db.query(SegmentData).delete()
    db.query(SegmentReport).delete()
    db.commit()
    db.close()


client = TestClient(app)


def _create_report(db, stock_code="9369", fiscal_year="2026-11", quarter=1, is_cumulative=True):
    report = SegmentReport(
        stock_code=stock_code, stock_name="キユソ流通",
        fiscal_year=fiscal_year, quarter=quarter,
        is_cumulative=is_cumulative, period_label=f"{quarter}Q",
    )
    db.add(report)
    db.flush()
    db.add(SegmentData(report_id=report.id, segment_name="事業A", revenue=1000, operating_profit=100))
    db.add(SegmentData(report_id=report.id, segment_name="全社合計", revenue=2000, operating_profit=200))
    db.commit()
    return report


def test_list_stocks_empty():
    resp = client.get("/api/segments/stocks")
    assert resp.status_code == 200
    assert resp.json() == []


def test_list_stocks_with_data():
    db = Session()
    _create_report(db)
    db.close()

    resp = client.get("/api/segments/stocks")
    data = resp.json()
    assert len(data) == 1
    assert data[0]["stock_code"] == "9369"


def test_get_stock_segments():
    db = Session()
    _create_report(db)
    db.close()

    resp = client.get("/api/segments/9369")
    data = resp.json()
    assert data["stock_code"] == "9369"
    assert len(data["reports"]) == 1
    assert len(data["reports"][0]["segments"]) == 2


def test_get_stock_not_found():
    resp = client.get("/api/segments/0000")
    data = resp.json()
    assert data["reports"] == []


def test_chart_endpoint():
    db = Session()
    _create_report(db, quarter=1, is_cumulative=False)
    _create_report(db, quarter=2, is_cumulative=False)
    db.close()

    resp = client.get("/api/segments/9369/chart?fiscal_year=2026-11")
    data = resp.json()
    assert "segments" in data
    assert len(data["revenue"]) == 2
```

- [ ] **Step 2: Run tests to verify they fail**

- [ ] **Step 3: Implement router**

```python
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
    from sqlalchemy import func, distinct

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
        query = query.filter(SegmentReport.is_cumulative == is_cumulative)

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
    """Get chart-ready time series data."""
    reports = (
        db.query(SegmentReport)
        .options(joinedload(SegmentReport.segments))
        .filter(
            SegmentReport.stock_code == stock_code,
            SegmentReport.fiscal_year == fiscal_year,
            SegmentReport.is_cumulative == False,
        )
        .order_by(SegmentReport.quarter)
        .all()
    )

    excluded = set(exclude_segments.split(",")) if exclude_segments else set()

    # Collect segment names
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

        rev_point = {"period": period}
        prof_point = {"period": period}
        margin_point = {"period": period}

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
```

- [ ] **Step 4: Register router in main.py**

Add to imports in `backend/app/main.py`:
```python
from app.routers import disclosures, stocks, watchlist, stats, twitter, segments
```

Add after `app.include_router(twitter.router)`:
```python
app.include_router(segments.router)
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/test_segment_router.py -v`
Expected: All 5 tests PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/routers/segments.py backend/app/main.py backend/tests/test_segment_router.py
git commit -m "feat: add segment analysis API endpoints"
```

---

## Task 6: Frontend — API Client & Types

**Files:**
- Modify: `frontend/src/lib/api.ts`

- [ ] **Step 1: Add segment types and API functions**

Append to `frontend/src/lib/api.ts`:

```typescript
// --- Segment types ---

export interface SegmentData {
  segment_name: string;
  revenue: number | null;
  operating_profit: number | null;
  revenue_yoy: number | null;
  operating_profit_yoy: number | null;
  operating_margin: number | null;
}

export interface SegmentReport {
  fiscal_year: string;
  quarter: number;
  is_cumulative: boolean;
  period_label: string;
  segments: SegmentData[];
}

export interface SegmentStock {
  stock_code: string;
  stock_name: string;
  reports: SegmentReport[];
}

export interface SegmentStockListItem {
  stock_code: string;
  stock_name: string;
  latest_quarter: string;
}

export interface SegmentChartSeries {
  segments: string[];
  revenue: Record<string, unknown>[];
  operating_profit: Record<string, unknown>[];
  operating_margin: Record<string, unknown>[];
}

export const segmentApi = {
  getStocks: () => fetchApi<SegmentStockListItem[]>("/api/segments/stocks"),

  getStock: (stockCode: string, params: { fiscal_year?: string; is_cumulative?: boolean } = {}) => {
    const qs = new URLSearchParams();
    if (params.fiscal_year) qs.set("fiscal_year", params.fiscal_year);
    if (params.is_cumulative !== undefined) qs.set("is_cumulative", String(params.is_cumulative));
    return fetchApi<SegmentStock>(`/api/segments/${stockCode}?${qs}`);
  },

  getQuarterly: (stockCode: string, fiscalYear?: string) => {
    const qs = fiscalYear ? `?fiscal_year=${fiscalYear}` : "";
    return fetchApi<SegmentStock>(`/api/segments/${stockCode}/quarterly${qs}`);
  },

  getChart: (stockCode: string, fiscalYear: string, excludeSegments?: string) => {
    const qs = new URLSearchParams({ fiscal_year: fiscalYear });
    if (excludeSegments) qs.set("exclude_segments", excludeSegments);
    return fetchApi<SegmentChartSeries>(`/api/segments/${stockCode}/chart?${qs}`);
  },
};
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/lib/api.ts
git commit -m "feat: add segment API client types and functions"
```

---

## Task 7: Frontend — Segment Table Component

**Files:**
- Create: `frontend/src/components/segment-table.tsx`

- [ ] **Step 1: Create segment table component**

```tsx
// frontend/src/components/segment-table.tsx
"use client";

import type { SegmentReport } from "@/lib/api";

function fmt(n: number | null): string {
  if (n === null || n === undefined) return "-";
  return n.toLocaleString();
}

function fmtPct(n: number | null): string {
  if (n === null || n === undefined) return "-";
  const sign = n > 0 ? "+" : "";
  return `${sign}${n.toFixed(1)}%`;
}

function fmtMargin(n: number | null): string {
  if (n === null || n === undefined) return "-";
  return `${n.toFixed(1)}%`;
}

interface Props {
  reports: SegmentReport[];
}

export function SegmentTable({ reports }: Props) {
  if (reports.length === 0) return <p className="text-muted-foreground">データがありません</p>;

  // Get all unique segment names
  const segmentNames = Array.from(
    new Set(reports.flatMap((r) => r.segments.map((s) => s.segment_name)))
  );

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm border-collapse">
        <thead>
          <tr className="border-b">
            <th className="text-left p-2 sticky left-0 bg-background">セグメント</th>
            {reports.map((r) => (
              <th key={`${r.quarter}-${r.is_cumulative}`} className="text-right p-2 min-w-[120px]" colSpan={3}>
                {r.period_label}
              </th>
            ))}
          </tr>
          <tr className="border-b text-xs text-muted-foreground">
            <th className="text-left p-2 sticky left-0 bg-background"></th>
            {reports.map((r) => (
              <React.Fragment key={`h-${r.quarter}-${r.is_cumulative}`}>
                <th className="text-right p-2">売上</th>
                <th className="text-right p-2">営業利益</th>
                <th className="text-right p-2">利益率</th>
              </React.Fragment>
            ))}
          </tr>
        </thead>
        <tbody>
          {segmentNames.map((segName) => (
            <tr key={segName} className="border-b hover:bg-muted/50">
              <td className="p-2 font-medium sticky left-0 bg-background whitespace-nowrap">{segName}</td>
              {reports.map((r) => {
                const seg = r.segments.find((s) => s.segment_name === segName);
                return (
                  <React.Fragment key={`${r.quarter}-${r.is_cumulative}-${segName}`}>
                    <td className="text-right p-2 tabular-nums">
                      {fmt(seg?.revenue ?? null)}
                      {seg?.revenue_yoy != null && (
                        <div className={`text-xs ${seg.revenue_yoy >= 0 ? "text-green-500" : "text-red-500"}`}>
                          {fmtPct(seg.revenue_yoy)}
                        </div>
                      )}
                    </td>
                    <td className="text-right p-2 tabular-nums">
                      {fmt(seg?.operating_profit ?? null)}
                      {seg?.operating_profit_yoy != null && (
                        <div className={`text-xs ${seg.operating_profit_yoy >= 0 ? "text-green-500" : "text-red-500"}`}>
                          {fmtPct(seg.operating_profit_yoy)}
                        </div>
                      )}
                    </td>
                    <td className="text-right p-2 tabular-nums">{fmtMargin(seg?.operating_margin ?? null)}</td>
                  </React.Fragment>
                );
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

import React from "react";
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/components/segment-table.tsx
git commit -m "feat: add segment data table component"
```

---

## Task 8: Frontend — Charts Component

**Files:**
- Create: `frontend/src/components/segment-charts.tsx`

- [ ] **Step 1: Install recharts**

```bash
cd /workspaces/superpowers_test/frontend && npm install recharts
```

- [ ] **Step 2: Create charts component**

```tsx
// frontend/src/components/segment-charts.tsx
"use client";

import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer,
} from "recharts";
import type { SegmentChartSeries } from "@/lib/api";

const COLORS = ["#3b82f6", "#ef4444", "#22c55e", "#f59e0b", "#8b5cf6", "#ec4899", "#06b6d4"];

interface Props {
  data: SegmentChartSeries;
}

export function SegmentCharts({ data }: Props) {
  if (data.revenue.length === 0) return <p className="text-muted-foreground">チャートデータがありません</p>;

  const segments = data.segments.filter((s) => s !== "全社合計");

  return (
    <div className="space-y-8">
      <div>
        <h3 className="text-sm font-semibold mb-2">営業収益（百万円）</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={data.revenue}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" fontSize={12} />
            <YAxis fontSize={12} />
            <Tooltip />
            <Legend />
            {segments.map((seg, i) => (
              <Bar key={seg} dataKey={seg} fill={COLORS[i % COLORS.length]} stackId="revenue" />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div>
        <h3 className="text-sm font-semibold mb-2">営業利益（百万円）</h3>
        <ResponsiveContainer width="100%" height={300}>
          <BarChart data={data.operating_profit}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" fontSize={12} />
            <YAxis fontSize={12} />
            <Tooltip />
            <Legend />
            {segments.map((seg, i) => (
              <Bar key={seg} dataKey={seg} fill={COLORS[i % COLORS.length]} />
            ))}
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div>
        <h3 className="text-sm font-semibold mb-2">営業利益率（%）</h3>
        <ResponsiveContainer width="100%" height={300}>
          <LineChart data={data.operating_margin}>
            <CartesianGrid strokeDasharray="3 3" />
            <XAxis dataKey="period" fontSize={12} />
            <YAxis fontSize={12} unit="%" />
            <Tooltip />
            <Legend />
            {segments.map((seg, i) => (
              <Line key={seg} type="monotone" dataKey={seg} stroke={COLORS[i % COLORS.length]} strokeWidth={2} />
            ))}
          </LineChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/segment-charts.tsx frontend/package.json frontend/package-lock.json
git commit -m "feat: add segment charts component with Recharts"
```

---

## Task 9: Frontend — Stock List Page

**Files:**
- Create: `frontend/src/app/segments/page.tsx`
- Modify: `frontend/src/app/layout.tsx`

- [ ] **Step 1: Create stock list page**

```tsx
// frontend/src/app/segments/page.tsx
"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import type { SegmentStockListItem } from "@/lib/api";
import { segmentApi } from "@/lib/api";

export default function SegmentsPage() {
  const [stocks, setStocks] = useState<SegmentStockListItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    segmentApi.getStocks().then(setStocks).finally(() => setLoading(false));
  }, []);

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">セグメント分析</h1>
      {loading ? (
        <p className="text-muted-foreground">読み込み中...</p>
      ) : stocks.length === 0 ? (
        <p className="text-muted-foreground">セグメントデータがありません。CLIからデータをインポートしてください。</p>
      ) : (
        <div className="grid gap-3">
          {stocks.map((s) => (
            <Link
              key={s.stock_code}
              href={`/segments/${s.stock_code}`}
              className="border rounded-lg p-4 hover:bg-muted/50 transition-colors block"
            >
              <div className="flex items-center justify-between">
                <div>
                  <span className="font-mono font-bold">{s.stock_code}</span>
                  <span className="ml-2">{s.stock_name}</span>
                </div>
                <span className="text-sm text-muted-foreground">{s.latest_quarter}</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </main>
  );
}
```

- [ ] **Step 2: Add nav link to layout.tsx**

In `frontend/src/app/layout.tsx`, add after the Twitter要約 link:

```tsx
            <Link href="/segments" className="text-muted-foreground hover:text-foreground transition-colors">セグメント分析</Link>
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/app/segments/page.tsx frontend/src/app/layout.tsx
git commit -m "feat: add segment stock list page and nav link"
```

---

## Task 10: Frontend — Stock Detail Page

**Files:**
- Create: `frontend/src/app/segments/[stockCode]/page.tsx`

- [ ] **Step 1: Create stock detail page**

```tsx
// frontend/src/app/segments/[stockCode]/page.tsx
"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import type { SegmentStock, SegmentChartSeries } from "@/lib/api";
import { segmentApi } from "@/lib/api";
import { SegmentTable } from "@/components/segment-table";
import { SegmentCharts } from "@/components/segment-charts";

export default function SegmentDetailPage() {
  const params = useParams<{ stockCode: string }>();
  const stockCode = params.stockCode;

  const [data, setData] = useState<SegmentStock | null>(null);
  const [chartData, setChartData] = useState<SegmentChartSeries | null>(null);
  const [showCumulative, setShowCumulative] = useState(false);
  const [loading, setLoading] = useState(true);
  const [fiscalYear, setFiscalYear] = useState<string>("");

  useEffect(() => {
    const load = async () => {
      setLoading(true);
      try {
        const stock = await segmentApi.getStock(stockCode);
        setData(stock);
        // Get unique fiscal years
        const years = Array.from(new Set(stock.reports.map((r) => r.fiscal_year)));
        const latestYear = years.sort().reverse()[0] || "";
        setFiscalYear(latestYear);
      } catch (e) {
        console.error("Failed to load segment data", e);
      }
      setLoading(false);
    };
    load();
  }, [stockCode]);

  useEffect(() => {
    if (!fiscalYear) return;
    segmentApi.getChart(stockCode, fiscalYear, "調整額").then(setChartData).catch(console.error);
  }, [stockCode, fiscalYear]);

  if (loading) return <main className="container mx-auto px-4 py-6 max-w-4xl"><p className="text-muted-foreground">読み込み中...</p></main>;
  if (!data) return null;

  const fiscalYears = Array.from(new Set(data.reports.map((r) => r.fiscal_year))).sort().reverse();
  const filteredReports = data.reports.filter(
    (r) => r.fiscal_year === fiscalYear && r.is_cumulative === showCumulative
  );

  return (
    <main className="container mx-auto px-4 py-6 max-w-5xl">
      <Link href="/segments" className="text-sm text-muted-foreground hover:text-foreground mb-4 block">
        ← 一覧に戻る
      </Link>
      <h1 className="text-2xl font-bold mb-1">
        <span className="font-mono">{stockCode}</span> {data.stock_name}
      </h1>

      <div className="flex items-center gap-4 my-4 flex-wrap">
        <select
          value={fiscalYear}
          onChange={(e) => setFiscalYear(e.target.value)}
          className="border rounded px-3 py-1.5 text-sm bg-background text-foreground"
        >
          {fiscalYears.map((fy) => (
            <option key={fy} value={fy}>{fy.replace("-", "年")}月期</option>
          ))}
        </select>

        <div className="flex gap-1 border rounded overflow-hidden">
          <button
            onClick={() => setShowCumulative(false)}
            className={`px-3 py-1.5 text-sm ${!showCumulative ? "bg-foreground text-background" : "bg-background text-foreground"}`}
          >
            四半期
          </button>
          <button
            onClick={() => setShowCumulative(true)}
            className={`px-3 py-1.5 text-sm ${showCumulative ? "bg-foreground text-background" : "bg-background text-foreground"}`}
          >
            累計
          </button>
        </div>
      </div>

      <section className="mb-8">
        <h2 className="text-lg font-semibold mb-2">データテーブル</h2>
        <SegmentTable reports={filteredReports} />
      </section>

      {chartData && !showCumulative && (
        <section>
          <h2 className="text-lg font-semibold mb-2">チャート</h2>
          <SegmentCharts data={chartData} />
        </section>
      )}
    </main>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add "frontend/src/app/segments/[stockCode]/page.tsx"
git commit -m "feat: add segment detail page with table and charts"
```

---

## Task 11: Integration Verification

**Files:** None (verification only)

- [ ] **Step 1: Run all backend tests**

Run: `cd /workspaces/superpowers_test/backend && python -m pytest tests/ -v`
Expected: All tests PASS

- [ ] **Step 2: Import test data and verify endpoints**

```bash
# Restart backend
kill $(pgrep -f "uvicorn app.main") 2>/dev/null
DATABASE_URL="sqlite:///./dev.db" uvicorn app.main:app --port 8000 &

# Verify
curl http://localhost:8000/api/segments/stocks
curl http://localhost:8000/api/segments/9369
curl "http://localhost:8000/api/segments/9369/chart?fiscal_year=2026-11"
```

- [ ] **Step 3: Verify frontend**

Open `http://localhost:3000/segments`:
- Nav shows "セグメント分析" link
- Stock list page shows 9369
- Detail page shows table and charts

- [ ] **Step 4: Commit any fixes**

```bash
git add -A && git commit -m "fix: integration fixes for segment analysis"
```
