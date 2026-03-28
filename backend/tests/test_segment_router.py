# backend/tests/test_segment_router.py
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, StaticPool
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app
from app.models import SegmentReport, SegmentData


def make_test_db():
    """Create an in-memory SQLite database for testing."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine)


Session = make_test_db()


def get_test_db():
    """Override get_db with in-memory test database."""
    db = Session()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = get_test_db


def setup_function():
    """Clear database before each test."""
    db = Session()
    db.query(SegmentData).delete()
    db.query(SegmentReport).delete()
    db.commit()
    db.close()


client = TestClient(app)


def _create_report(db, stock_code="9369", fiscal_year="2026-11", quarter=1, is_cumulative=True):
    """Helper to create a test SegmentReport with two SegmentData rows."""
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
