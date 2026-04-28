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
