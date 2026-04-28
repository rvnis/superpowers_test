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
    r1 = SegmentReport(stock_code="9369", stock_name="A", fiscal_year="2026-11", quarter=1, is_cumulative=True, period_label="1Q")
    r2 = SegmentReport(stock_code="9369", stock_name="A", fiscal_year="2026-11", quarter=1, is_cumulative=True, period_label="1Q")
    db_session.add(r1)
    db_session.commit()
    db_session.add(r2)
    with pytest.raises(IntegrityError):
        db_session.commit()

def test_operating_margin_null_when_revenue_zero(db_session):
    report = SegmentReport(stock_code="1234", stock_name="Test", fiscal_year="2026-03", quarter=1, is_cumulative=True, period_label="1Q")
    db_session.add(report)
    db_session.flush()
    data = SegmentData(report_id=report.id, segment_name="調整額", revenue=0, operating_profit=-100)
    db_session.add(data)
    db_session.commit()
    assert data.operating_margin is None
