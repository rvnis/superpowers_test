from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class Stock(Base):
    __tablename__ = "stocks"

    id = Column(Integer, primary_key=True)
    code = Column(String(5), nullable=False, unique=True)
    name = Column(String(255), nullable=False)
    is_watchlist = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    disclosures = relationship("Disclosure", back_populates="stock")


class Disclosure(Base):
    __tablename__ = "disclosures"

    id = Column(Integer, primary_key=True)
    tdnet_doc_id = Column(String(100), unique=True)
    stock_id = Column(Integer, ForeignKey("stocks.id"))
    title = Column(String(500), nullable=False)
    category = Column(String(50), nullable=False)
    pdf_url = Column(Text)
    pdf_text = Column(Text)
    summary = Column(JSON)
    disclosed_at = Column(DateTime(timezone=True), nullable=False)
    raw_html = Column(Text)
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    stock = relationship("Stock", back_populates="disclosures")
    notifications = relationship("NotificationDisclosure", back_populates="disclosure")

    __table_args__ = (
        Index("idx_disclosures_stock_disclosed", "stock_id", "disclosed_at"),
        Index("idx_disclosures_category", "category"),
        Index("idx_disclosures_disclosed_at", "disclosed_at"),
    )


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id = Column(Integer, primary_key=True)
    channel = Column(String(20), nullable=False)
    sent_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    payload = Column(JSON)

    disclosures = relationship("NotificationDisclosure", back_populates="notification")


class NotificationDisclosure(Base):
    __tablename__ = "notification_disclosures"

    notification_id = Column(Integer, ForeignKey("notification_logs.id"), primary_key=True)
    disclosure_id = Column(Integer, ForeignKey("disclosures.id"), primary_key=True)

    notification = relationship("NotificationLog", back_populates="disclosures")
    disclosure = relationship("Disclosure", back_populates="notifications")
