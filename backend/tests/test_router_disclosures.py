from datetime import datetime, timezone
from fastapi.testclient import TestClient
from app.main import app
from app.database import get_db, Base
from app.models import Stock, Disclosure
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
Base.metadata.create_all(engine)
TestSession = sessionmaker(bind=engine)


def override_get_db():
    session = TestSession()
    try:
        yield session
    finally:
        session.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)


def setup_function():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


def test_get_disclosures_empty():
    response = client.get("/api/disclosures")
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total"] == 0


def test_get_disclosures_with_data():
    session = TestSession()
    stock = Stock(code="72030", name="トヨタ自動車")
    session.add(stock)
    session.commit()

    disclosure = Disclosure(
        tdnet_doc_id="test_001",
        stock_id=stock.id,
        title="決算短信",
        category="決算短信",
        disclosed_at=datetime(2026, 3, 18, 6, 0, tzinfo=timezone.utc),
    )
    session.add(disclosure)
    session.commit()
    session.close()

    response = client.get("/api/disclosures", params={"date": "2026-03-18"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "決算短信"


def test_health_check():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
