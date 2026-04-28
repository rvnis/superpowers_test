from datetime import datetime, timezone

from app.models import Stock, Disclosure


def test_create_stock(db_session):
    stock = Stock(code="72030", name="トヨタ自動車", is_watchlist=True)
    db_session.add(stock)
    db_session.commit()

    result = db_session.query(Stock).filter_by(code="72030").first()
    assert result.name == "トヨタ自動車"
    assert result.is_watchlist is True


def test_create_disclosure_with_stock(db_session):
    stock = Stock(code="72030", name="トヨタ自動車")
    db_session.add(stock)
    db_session.commit()

    disclosure = Disclosure(
        tdnet_doc_id="20260318_72030_001",
        stock_id=stock.id,
        title="2026年3月期 第3四半期決算短信",
        category="決算短信",
        disclosed_at=datetime(2026, 3, 18, 15, 0, tzinfo=timezone.utc),
    )
    db_session.add(disclosure)
    db_session.commit()

    result = db_session.query(Disclosure).first()
    assert result.stock.name == "トヨタ自動車"
    assert result.category == "決算短信"
