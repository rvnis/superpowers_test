# TDNET適時開示まとめアプリ Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build an app that scrapes TDNET disclosures, classifies them by category, summarizes them with LLM, and presents them via a web dashboard with Discord/LINE notifications.

**Architecture:** Python FastAPI backend handles scraping, classification, LLM summarization, scheduling, and notifications. Next.js frontend provides a dashboard for browsing disclosures. PostgreSQL stores all data. Docker Compose orchestrates the three services.

**Tech Stack:** Python 3.12, FastAPI, SQLAlchemy, Alembic, APScheduler, pdfplumber, anthropic SDK, Next.js 14 (App Router), TypeScript, shadcn/ui, Tailwind CSS, PostgreSQL 16, Docker Compose

**Spec:** `docs/superpowers/specs/2026-03-18-tdnet-summarizer-design.md`

---

## File Structure

```
tdnet-summarizer/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI app + lifespan (scheduler start)
│   │   ├── config.py                  # Settings via pydantic-settings
│   │   ├── database.py                # SQLAlchemy engine, session
│   │   ├── models.py                  # ORM models (Stock, Disclosure, NotificationLog, NotificationDisclosure)
│   │   ├── schemas.py                 # Pydantic request/response schemas
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── disclosures.py         # GET /api/disclosures, GET /api/disclosures/{id}
│   │   │   ├── stocks.py              # GET /api/stocks, GET /api/stocks/search
│   │   │   ├── watchlist.py           # GET/POST/DELETE /api/watchlist
│   │   │   └── stats.py              # GET /api/stats/daily, GET /api/health
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── scraper.py             # TDNET HTML parsing + PDF download
│   │   │   ├── classifier.py          # Keyword-based category classification
│   │   │   ├── pdf_extractor.py       # pdfplumber text extraction
│   │   │   ├── summarizer.py          # LLM provider abstraction + summarization
│   │   │   ├── notifier_discord.py    # Discord webhook notification
│   │   │   └── notifier_line.py       # LINE Messaging API notification
│   │   └── scheduler.py              # APScheduler job definitions
│   └── tests/
│       ├── conftest.py                # Fixtures (test DB, client, factories)
│       ├── test_classifier.py
│       ├── test_scraper.py
│       ├── test_pdf_extractor.py
│       ├── test_summarizer.py
│       ├── test_notifier_discord.py
│       ├── test_notifier_line.py
│       ├── test_router_disclosures.py
│       ├── test_router_stocks.py
│       ├── test_router_watchlist.py
│       └── test_router_stats.py
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── tsconfig.json
│   ├── next.config.js
│   ├── tailwind.config.ts
│   ├── components.json                # shadcn/ui config
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx             # Root layout
│   │   │   ├── page.tsx               # Main disclosure list page
│   │   │   ├── watchlist/
│   │   │   │   └── page.tsx           # Watchlist management
│   │   │   └── search/
│   │   │       └── page.tsx           # History search
│   │   ├── components/
│   │   │   ├── disclosure-card.tsx     # Single disclosure with expand/collapse summary
│   │   │   ├── disclosure-list.tsx     # Grouped list of disclosures
│   │   │   ├── category-tabs.tsx       # Category filter tabs
│   │   │   ├── date-picker.tsx         # Date selector
│   │   │   ├── stock-search.tsx        # Stock search input
│   │   │   ├── watchlist-badge.tsx     # Watchlist highlight indicator
│   │   │   └── daily-stats.tsx         # Category count summary bar
│   │   └── lib/
│   │       └── api.ts                 # API client (fetch wrapper)
│   └── __tests__/
│       └── components/
│           ├── disclosure-card.test.tsx
│           └── category-tabs.test.tsx
```

---

## Task 1: Project Scaffolding & Docker Compose

**Files:**
- Create: `docker-compose.yml`
- Create: `.env.example`
- Create: `backend/Dockerfile`
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/config.py`
- Create: `frontend/Dockerfile`
- Create: `frontend/package.json`
- Create: `frontend/next.config.js`

- [ ] **Step 1: Create project root files**

`.env.example`:
```env
# Database
DATABASE_URL=postgresql://tdnet:tdnet@db:5432/tdnet

# LLM
ANTHROPIC_API_KEY=sk-ant-xxx

# Discord
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/xxx

# LINE
LINE_CHANNEL_ACCESS_TOKEN=xxx
LINE_USER_ID=xxx

# Scheduler
SCRAPE_INTERVAL_MINUTES=15
NOTIFICATION_TIME=16:30
```

`docker-compose.yml`:
```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: tdnet
      POSTGRES_PASSWORD: tdnet
      POSTGRES_DB: tdnet
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    env_file: .env
    depends_on:
      - db
    volumes:
      - ./backend:/app
      - pdf_cache:/app/pdf_cache

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    depends_on:
      - backend
    volumes:
      - ./frontend:/app
      - /app/node_modules

volumes:
  pgdata:
  pdf_cache:
```

- [ ] **Step 2: Create backend Dockerfile and pyproject.toml**

`backend/Dockerfile`:
```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN pip install uv

COPY pyproject.toml .
RUN uv pip install --system -e ".[dev]"

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

`backend/pyproject.toml`:
```toml
[project]
name = "tdnet-summarizer-backend"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.34",
    "sqlalchemy>=2.0",
    "psycopg2-binary>=2.9",
    "alembic>=1.14",
    "pydantic-settings>=2.7",
    "httpx>=0.28",
    "beautifulsoup4>=4.12",
    "pdfplumber>=0.11",
    "anthropic>=0.42",
    "apscheduler>=3.10,<4",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.0",
    "pytest-asyncio>=0.24",
    "httpx>=0.28",
]
```

- [ ] **Step 3: Create minimal FastAPI app with config**

`backend/app/__init__.py`: empty file

`backend/app/config.py`:
```python
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str = "postgresql://tdnet:tdnet@db:5432/tdnet"
    anthropic_api_key: str = ""
    discord_webhook_url: str = ""
    line_channel_access_token: str = ""
    line_user_id: str = ""
    scrape_interval_minutes: int = 15
    notification_time: str = "16:30"

    model_config = {"env_file": ".env"}


settings = Settings()
```

`backend/app/main.py`:
```python
from fastapi import FastAPI

app = FastAPI(title="TDNET Summarizer API")


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
```

- [ ] **Step 4: Create frontend scaffold**

`frontend/Dockerfile`:
```dockerfile
FROM node:20-alpine

WORKDIR /app

COPY package.json package-lock.json* ./
RUN npm install

COPY . .

CMD ["npm", "run", "dev"]
```

Initialize Next.js project:
```bash
cd frontend && npx create-next-app@latest . --typescript --tailwind --eslint --app --src-dir --import-alias "@/*" --no-git
```

- [ ] **Step 5: Verify Docker Compose starts all services**

Run: `docker compose up --build -d`
Verify: `curl http://localhost:8000/api/health` returns `{"status": "ok"}`
Verify: `http://localhost:3000` shows Next.js default page

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: project scaffolding with Docker Compose (FastAPI + Next.js + PostgreSQL)"
```

---

## Task 2: Database Models & Migrations

**Files:**
- Create: `backend/app/database.py`
- Create: `backend/app/models.py`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`

- [ ] **Step 1: Write tests for model relationships**

`backend/tests/conftest.py`:
```python
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models import Stock, Disclosure, NotificationLog, NotificationDisclosure


@pytest.fixture
def db_engine():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)


@pytest.fixture
def db_session(db_engine):
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.close()
```

`backend/tests/test_models.py`:
```python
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
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'app.database'`

- [ ] **Step 3: Create database.py and models.py**

`backend/app/database.py`:
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import settings


class Base(DeclarativeBase):
    pass


def get_engine():
    return create_engine(settings.database_url)


def get_session_local():
    return sessionmaker(bind=get_engine())


# Lazy initialization — avoids connecting at import time (important for tests)
_engine = None
_SessionLocal = None


def SessionLocal():
    global _engine, _SessionLocal
    if _SessionLocal is None:
        _engine = get_engine()
        _SessionLocal = sessionmaker(bind=_engine)
    return _SessionLocal()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

`backend/app/models.py`:
```python
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy import JSON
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
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_models.py -v`
Expected: PASS (SQLite used for tests, JSONB falls back to JSON)

- [ ] **Step 5: Set up Alembic**

```bash
cd backend && alembic init alembic
```

Edit `backend/alembic/env.py` to import models and use `settings.database_url`:
```python
from app.database import Base
from app.models import Stock, Disclosure, NotificationLog, NotificationDisclosure
from app.config import settings

config = context.config
config.set_main_option("sqlalchemy.url", settings.database_url)
target_metadata = Base.metadata
```

Generate initial migration:
```bash
alembic revision --autogenerate -m "initial tables"
```

- [ ] **Step 6: Commit**

```bash
git add -A
git commit -m "feat: database models, migrations, and model tests"
```

---

## Task 3: Disclosure Classifier

**Files:**
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/classifier.py`
- Create: `backend/tests/test_classifier.py`

- [ ] **Step 1: Write failing tests for classifier**

`backend/tests/test_classifier.py`:
```python
from app.services.classifier import classify_disclosure


def test_classify_kessan_tanshin():
    assert classify_disclosure("2026年3月期 第3四半期決算短信〔日本基準〕（連結）") == "決算短信"


def test_classify_forecast_revision():
    assert classify_disclosure("業績予想の修正に関するお知らせ") == "業績予想"


def test_classify_upward_revision():
    assert classify_disclosure("通期業績予想の上方修正に関するお知らせ") == "業績予想"


def test_classify_dividend():
    assert classify_disclosure("配当予想の修正に関するお知らせ") == "配当"


def test_classify_dividend_surplus():
    assert classify_disclosure("剰余金の配当に関するお知らせ") == "配当"


def test_classify_presentation():
    assert classify_disclosure("2026年3月期 第3四半期 決算説明資料") == "説明資料"


def test_classify_other():
    assert classify_disclosure("代表取締役の異動に関するお知らせ") == "その他"


def test_classify_priority_kessan_over_presentation():
    """決算短信 and 説明 both in title — 決算短信 wins."""
    assert classify_disclosure("決算短信（説明資料添付）") == "決算短信"
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_classifier.py -v`
Expected: FAIL — `ModuleNotFoundError`

- [ ] **Step 3: Implement classifier**

`backend/app/services/__init__.py`: empty file

`backend/app/services/classifier.py`:
```python
from typing import Literal

Category = Literal["決算短信", "業績予想", "配当", "説明資料", "その他"]

CATEGORY_RULES: list[tuple[Category, list[str]]] = [
    ("決算短信", ["決算短信", "四半期決算"]),
    ("業績予想", ["業績予想の修正", "通期業績予想", "上方修正", "下方修正"]),
    ("配当", ["配当予想の修正", "剰余金の配当", "増配", "減配"]),
    ("説明資料", ["説明資料", "決算説明", "プレゼンテーション"]),
]


def classify_disclosure(title: str) -> Category:
    for category, keywords in CATEGORY_RULES:
        if any(kw in title for kw in keywords):
            return category
    return "その他"
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_classifier.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/__init__.py backend/app/services/classifier.py backend/tests/test_classifier.py
git commit -m "feat: keyword-based disclosure classifier with tests"
```

---

## Task 4: PDF Text Extractor

**Files:**
- Create: `backend/app/services/pdf_extractor.py`
- Create: `backend/tests/test_pdf_extractor.py`
- Create: `backend/tests/fixtures/sample.pdf` (test fixture)

- [ ] **Step 1: Write failing tests**

`backend/tests/test_pdf_extractor.py`:
```python
import os
from pathlib import Path
from unittest.mock import patch, MagicMock

from app.services.pdf_extractor import extract_text_from_pdf


def test_extract_text_from_pdf_bytes():
    """Test extraction from raw PDF bytes using a mock."""
    mock_page = MagicMock()
    mock_page.extract_text.return_value = "売上高 100億円\n営業利益 10億円"

    with patch("app.services.pdf_extractor.pdfplumber.open") as mock_open:
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]
        mock_pdf.__enter__ = lambda s: mock_pdf
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_open.return_value = mock_pdf

        result = extract_text_from_pdf(b"fake-pdf-bytes")

    assert "売上高" in result
    assert "営業利益" in result


def test_extract_text_empty_pdf():
    """Test that empty PDF returns empty string."""
    with patch("app.services.pdf_extractor.pdfplumber.open") as mock_open:
        mock_pdf = MagicMock()
        mock_pdf.pages = []
        mock_pdf.__enter__ = lambda s: mock_pdf
        mock_pdf.__exit__ = MagicMock(return_value=False)
        mock_open.return_value = mock_pdf

        result = extract_text_from_pdf(b"fake-pdf-bytes")

    assert result == ""
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_pdf_extractor.py -v`
Expected: FAIL

- [ ] **Step 3: Implement PDF extractor**

`backend/app/services/pdf_extractor.py`:
```python
import io

import pdfplumber


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    text_parts: list[str] = []
    with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
        for page in pdf.pages:
            page_text = page.extract_text()
            if page_text:
                text_parts.append(page_text)
    return "\n".join(text_parts)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_pdf_extractor.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/pdf_extractor.py backend/tests/test_pdf_extractor.py
git commit -m "feat: PDF text extractor using pdfplumber"
```

---

## Task 5: TDNET Scraper

**Files:**
- Create: `backend/app/services/scraper.py`
- Create: `backend/tests/test_scraper.py`
- Create: `backend/tests/fixtures/tdnet_sample.html` (test fixture)

- [ ] **Step 0: Verify TDNET robots.txt and terms of service**

Before implementing the scraper, check:
```bash
curl https://www.release.tdnet.info/robots.txt
```
Review the output for any `Disallow` rules that affect `/inbs/` paths. Also review TDNETの利用規約. If automated access is prohibited, switch to the TDNET RSS feed or other alternative. Document findings in a comment at the top of `scraper.py`.

- [ ] **Step 1: Create test fixture HTML**

`backend/tests/fixtures/tdnet_sample.html` — a minimal HTML snippet mimicking the TDNET disclosure list table structure. Examine the actual TDNET page structure at implementation time and create a representative sample.

- [ ] **Step 2: Write failing tests for scraper**

`backend/tests/test_scraper.py`:
```python
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest

from app.services.scraper import parse_disclosure_list, TdnetDisclosure


@pytest.fixture
def sample_html():
    return Path(__file__).parent / "fixtures" / "tdnet_sample.html"


def test_parse_disclosure_list(sample_html):
    html = sample_html.read_text(encoding="utf-8")
    results = parse_disclosure_list(html)

    assert len(results) > 0
    first = results[0]
    assert isinstance(first, TdnetDisclosure)
    assert first.stock_code  # not empty
    assert first.stock_name  # not empty
    assert first.title  # not empty
    assert first.pdf_url  # not empty
    assert first.doc_id  # not empty


def test_parse_disclosure_list_empty_html():
    results = parse_disclosure_list("<html><body></body></html>")
    assert results == []
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_scraper.py -v`
Expected: FAIL

- [ ] **Step 4: Implement scraper**

`backend/app/services/scraper.py`:
```python
import asyncio
import time
from dataclasses import dataclass
from datetime import datetime

import httpx
from bs4 import BeautifulSoup


@dataclass
class TdnetDisclosure:
    doc_id: str
    stock_code: str
    stock_name: str
    title: str
    pdf_url: str
    disclosed_at: datetime


TDNET_BASE_URL = "https://www.release.tdnet.info/inbs"
REQUEST_DELAY_SECONDS = 1.0
USER_AGENT = "TDNETSummarizer/1.0 (personal use)"


def parse_disclosure_list(html: str) -> list[TdnetDisclosure]:
    """Parse TDNET disclosure list HTML and extract disclosure metadata.

    The actual parsing logic depends on TDNET's HTML structure
    and should be adjusted after inspecting the live page.
    """
    soup = BeautifulSoup(html, "html.parser")
    results: list[TdnetDisclosure] = []

    # TDNET uses a table with class "main-table" or similar.
    # Each row contains: time, code, company name, title (with PDF link).
    # The exact selectors must be verified against the live site.
    rows = soup.select("tr.news-firing-list, tr[class*='firing']")
    if not rows:
        rows = soup.select("table tr")[1:]  # fallback: skip header

    for row in rows:
        cells = row.find_all("td")
        if len(cells) < 4:
            continue

        link = row.find("a", href=True)
        if not link:
            continue

        pdf_url = link.get("href", "")
        doc_id = pdf_url.split("/")[-1].replace(".pdf", "") if pdf_url else ""

        results.append(
            TdnetDisclosure(
                doc_id=doc_id,
                stock_code=cells[1].get_text(strip=True),
                stock_name=cells[2].get_text(strip=True),
                title=cells[3].get_text(strip=True),
                pdf_url=pdf_url,
                disclosed_at=_parse_time(cells[0].get_text(strip=True)),
            )
        )

    return results


def _parse_time(time_str: str) -> datetime:
    """Parse TDNET time string. Format varies — adjust at implementation time."""
    from datetime import timezone, timedelta
    jst = timezone(timedelta(hours=9))
    try:
        return datetime.strptime(time_str, "%H:%M").replace(
            year=datetime.now().year,
            month=datetime.now().month,
            day=datetime.now().day,
            tzinfo=jst,
        )
    except ValueError:
        return datetime.now(tz=jst)


MAX_RETRIES = 3


async def fetch_disclosure_list(date_str: str | None = None) -> list[TdnetDisclosure]:
    """Fetch today's disclosure list from TDNET with retry and exponential backoff."""
    url = f"{TDNET_BASE_URL}/I_list_001_{date_str or _today_str()}.html"

    for attempt in range(MAX_RETRIES):
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(url, headers={"User-Agent": USER_AGENT})
                response.raise_for_status()
            return parse_disclosure_list(response.text)
        except httpx.HTTPError:
            if attempt == MAX_RETRIES - 1:
                raise
            await asyncio.sleep(2 ** attempt)

    return []


async def fetch_pdf(pdf_url: str) -> bytes:
    """Download a PDF from TDNET with polite delay."""
    await asyncio.sleep(REQUEST_DELAY_SECONDS)

    async with httpx.AsyncClient() as client:
        response = await client.get(pdf_url, headers={"User-Agent": USER_AGENT})
        response.raise_for_status()

    return response.content


def _today_str() -> str:
    from datetime import timezone, timedelta
    jst = timezone(timedelta(hours=9))
    return datetime.now(jst).strftime("%Y%m%d")
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_scraper.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/services/scraper.py backend/tests/test_scraper.py backend/tests/fixtures/
git commit -m "feat: TDNET scraper with HTML parser and polite crawling"
```

---

## Task 6: LLM Summarizer

**Files:**
- Create: `backend/app/services/summarizer.py`
- Create: `backend/tests/test_summarizer.py`

- [ ] **Step 1: Write failing tests**

`backend/tests/test_summarizer.py`:
```python
from unittest.mock import patch, MagicMock

from app.services.summarizer import summarize_disclosure, build_prompt


def test_build_prompt_kessan():
    prompt = build_prompt(
        category="決算短信",
        title="2026年3月期 決算短信",
        text="売上高 1,000億円 前年比+5% 営業利益 100億円 前年比+10%",
    )
    assert "決算短信" in prompt
    assert "売上高" in prompt


def test_build_prompt_forecast():
    prompt = build_prompt(
        category="業績予想",
        title="業績予想の修正",
        text="修正前 100億 修正後 120億",
    )
    assert "業績予想" in prompt


def test_summarize_disclosure_calls_llm():
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text='{"revenue": "1000億円", "yoy": "+5%"}')]

    with patch("app.services.summarizer.get_client") as mock_client_fn:
        mock_client = MagicMock()
        mock_client.messages.create.return_value = mock_response
        mock_client_fn.return_value = mock_client

        result = summarize_disclosure(
            category="決算短信",
            title="決算短信",
            text="売上高 1000億円",
        )

    assert result is not None
    mock_client.messages.create.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_summarizer.py -v`
Expected: FAIL

- [ ] **Step 3: Implement summarizer**

`backend/app/services/summarizer.py`:
```python
import json

import anthropic

from app.config import settings


def get_client() -> anthropic.Anthropic:
    return anthropic.Anthropic(api_key=settings.anthropic_api_key)


CATEGORY_PROMPTS = {
    "決算短信": (
        "以下の決算短信から、次の項目をJSON形式で抽出してください:\n"
        "- revenue (売上高), operating_profit (営業利益), ordinary_profit (経常利益), "
        "net_profit (純利益) — それぞれ金額と前年比\n"
        "- progress_rate (進捗率、わかれば)\n"
        "- key_points (会社コメントの要点、2-3文)\n"
    ),
    "業績予想": (
        "以下の業績予想修正から、次の項目をJSON形式で抽出してください:\n"
        "- before (修正前の数値), after (修正後の数値)\n"
        "- reason (修正理由の要約、1-2文)\n"
    ),
    "配当": (
        "以下の配当関連開示から、次の項目をJSON形式で抽出してください:\n"
        "- before (修正前配当額), after (修正後配当額)\n"
        "- payout_ratio (配当性向、わかれば)\n"
        "- reason (修正理由、1文)\n"
    ),
    "説明資料": (
        "以下の説明資料から、要点を3-5行の箇条書きでJSON形式にまとめてください:\n"
        "- key_points (箇条書きのリスト)\n"
    ),
}


def build_prompt(category: str, title: str, text: str) -> str:
    system = CATEGORY_PROMPTS.get(category, "以下の開示資料を簡潔に要約してJSON形式で返してください。")
    return f"{system}\n\n# {title}\n\n{text[:8000]}"


def summarize_disclosure(category: str, title: str, text: str) -> dict | None:
    client = get_client()
    prompt = build_prompt(category, title, text)

    response = client.messages.create(
        model="claude-sonnet-4-20250514",
        max_tokens=1024,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = response.content[0].text
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw_summary": raw}
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_summarizer.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/summarizer.py backend/tests/test_summarizer.py
git commit -m "feat: LLM summarizer with category-specific prompts"
```

---

## Task 7: Pydantic Schemas & REST API Endpoints

**Files:**
- Create: `backend/app/schemas.py`
- Create: `backend/app/routers/__init__.py`
- Create: `backend/app/routers/disclosures.py`
- Create: `backend/app/routers/stocks.py`
- Create: `backend/app/routers/watchlist.py`
- Create: `backend/app/routers/stats.py`
- Create: `backend/tests/test_router_disclosures.py`
- Create: `backend/tests/test_router_watchlist.py`
- Create: `backend/tests/test_router_stats.py`
- Modify: `backend/app/main.py` (register routers)

- [ ] **Step 1: Write Pydantic schemas**

`backend/app/schemas.py`:
```python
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
```

- [ ] **Step 2: Write failing tests for disclosure list endpoint**

`backend/tests/test_router_disclosures.py`:
```python
from datetime import datetime, timezone

from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db
from app.models import Stock, Disclosure
from tests.conftest import db_engine, db_session


def override_get_db(db_session):
    def _override():
        yield db_session
    return _override


def test_get_disclosures_empty(db_session):
    app.dependency_overrides[get_db] = override_get_db(db_session)
    client = TestClient(app)

    response = client.get("/api/disclosures")
    assert response.status_code == 200
    data = response.json()
    assert data["items"] == []
    assert data["total"] == 0

    app.dependency_overrides.clear()


def test_get_disclosures_with_data(db_session):
    app.dependency_overrides[get_db] = override_get_db(db_session)

    stock = Stock(code="72030", name="トヨタ自動車")
    db_session.add(stock)
    db_session.commit()

    disclosure = Disclosure(
        tdnet_doc_id="test_001",
        stock_id=stock.id,
        title="決算短信",
        category="決算短信",
        disclosed_at=datetime(2026, 3, 18, 15, 0, tzinfo=timezone.utc),
    )
    db_session.add(disclosure)
    db_session.commit()

    client = TestClient(app)
    response = client.get("/api/disclosures", params={"date": "2026-03-18"})
    assert response.status_code == 200
    data = response.json()
    assert data["total"] == 1
    assert data["items"][0]["title"] == "決算短信"

    app.dependency_overrides.clear()
```

- [ ] **Step 3: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_router_disclosures.py -v`
Expected: FAIL

- [ ] **Step 4: Implement routers**

`backend/app/routers/__init__.py`: empty file

`backend/app/routers/disclosures.py`:
```python
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Disclosure
from app.schemas import DisclosureListResponse, DisclosureResponse

router = APIRouter(prefix="/api/disclosures", tags=["disclosures"])

JST = timezone(timedelta(hours=9))


@router.get("", response_model=DisclosureListResponse)
def list_disclosures(
    date: date | None = Query(None),
    date_from: date | None = Query(None),
    date_to: date | None = Query(None),
    category: str | None = Query(None),
    stock_code: str | None = Query(None),
    q: str | None = Query(None),
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    query = db.query(Disclosure).options(joinedload(Disclosure.stock))

    if date:
        start = datetime(date.year, date.month, date.day, tzinfo=JST)
        end = start + timedelta(days=1)
        query = query.filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)
    else:
        if date_from:
            start = datetime(date_from.year, date_from.month, date_from.day, tzinfo=JST)
            query = query.filter(Disclosure.disclosed_at >= start)
        if date_to:
            end = datetime(date_to.year, date_to.month, date_to.day, tzinfo=JST) + timedelta(days=1)
            query = query.filter(Disclosure.disclosed_at < end)

    if category:
        query = query.filter(Disclosure.category == category)

    if stock_code:
        from app.models import Stock
        query = query.join(Stock).filter(Stock.code == stock_code)

    if q:
        query = query.filter(Disclosure.title.ilike(f"%{q}%"))

    total = query.count()
    items = query.order_by(Disclosure.disclosed_at.desc()).offset(offset).limit(limit).all()

    return DisclosureListResponse(items=items, total=total)


@router.get("/{disclosure_id}", response_model=DisclosureResponse)
def get_disclosure(disclosure_id: int, db: Session = Depends(get_db)):
    disclosure = db.query(Disclosure).options(joinedload(Disclosure.stock)).get(disclosure_id)
    if not disclosure:
        from fastapi import HTTPException
        raise HTTPException(status_code=404, detail="Disclosure not found")
    return disclosure
```

`backend/app/routers/watchlist.py`:
```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Stock
from app.schemas import StockResponse, WatchlistAddRequest

router = APIRouter(prefix="/api/watchlist", tags=["watchlist"])


@router.get("", response_model=list[StockResponse])
def list_watchlist(db: Session = Depends(get_db)):
    return db.query(Stock).filter(Stock.is_watchlist == True).all()


@router.post("", response_model=StockResponse)
def add_to_watchlist(req: WatchlistAddRequest, db: Session = Depends(get_db)):
    stock = db.query(Stock).filter(Stock.code == req.stock_code).first()
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    stock.is_watchlist = True
    db.commit()
    db.refresh(stock)
    return stock


@router.delete("/{stock_id}")
def remove_from_watchlist(stock_id: int, db: Session = Depends(get_db)):
    stock = db.query(Stock).get(stock_id)
    if not stock:
        raise HTTPException(status_code=404, detail="Stock not found")
    stock.is_watchlist = False
    db.commit()
    return {"ok": True}
```

`backend/app/routers/stocks.py`:
```python
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Stock
from app.schemas import StockResponse

router = APIRouter(prefix="/api/stocks", tags=["stocks"])


@router.get("", response_model=list[StockResponse])
def list_stocks(db: Session = Depends(get_db)):
    return db.query(Stock).all()


@router.get("/search", response_model=list[StockResponse])
def search_stocks(q: str = Query(..., min_length=1), db: Session = Depends(get_db)):
    return (
        db.query(Stock)
        .filter(Stock.code.ilike(f"%{q}%") | Stock.name.ilike(f"%{q}%"))
        .limit(20)
        .all()
    )
```

`backend/app/routers/stats.py`:
```python
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Disclosure
from app.schemas import DailyStatsResponse

router = APIRouter(prefix="/api", tags=["stats"])

JST = timezone(timedelta(hours=9))


@router.get("/stats/daily", response_model=DailyStatsResponse)
def daily_stats(
    date: date | None = Query(None),
    db: Session = Depends(get_db),
):
    target = date or datetime.now(JST).date()
    start = datetime(target.year, target.month, target.day, tzinfo=JST)
    end = start + timedelta(days=1)

    rows = (
        db.query(Disclosure.category, func.count())
        .filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)
        .group_by(Disclosure.category)
        .all()
    )

    by_category = {cat: count for cat, count in rows}
    total = sum(by_category.values())

    return DailyStatsResponse(date=str(target), total=total, by_category=by_category)
```

- [ ] **Step 5: Register routers in main.py**

`backend/app/main.py`:
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import disclosures, stocks, watchlist, stats

app = FastAPI(title="TDNET Summarizer API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(disclosures.router)
app.include_router(stocks.router)
app.include_router(watchlist.router)
app.include_router(stats.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_router_disclosures.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add backend/app/schemas.py backend/app/routers/ backend/app/main.py backend/tests/test_router_*.py
git commit -m "feat: REST API endpoints for disclosures, watchlist, stocks, stats"
```

---

## Task 8: Discord Notifier

**Files:**
- Create: `backend/app/services/notifier_discord.py`
- Create: `backend/tests/test_notifier_discord.py`

- [ ] **Step 1: Write failing tests**

`backend/tests/test_notifier_discord.py`:
```python
from unittest.mock import patch, AsyncMock

import pytest

from app.services.notifier_discord import build_discord_payload, send_discord_notification


def test_build_discord_payload():
    watchlist_items = [
        {"stock_code": "72030", "stock_name": "トヨタ自動車", "title": "決算短信", "summary": {"revenue": "45兆円"}},
    ]
    stats = {"決算短信": 42, "業績予想": 15, "配当": 8, "その他": 23}

    payload = build_discord_payload("2026-03-18", watchlist_items, stats)

    assert "embeds" in payload
    assert len(payload["embeds"]) > 0


def test_build_discord_payload_no_watchlist():
    payload = build_discord_payload("2026-03-18", [], {"決算短信": 5})
    assert "embeds" in payload


@pytest.mark.asyncio
async def test_send_discord_notification():
    with patch("app.services.notifier_discord.httpx.AsyncClient") as mock_cls:
        mock_client = AsyncMock()
        mock_client.post.return_value = AsyncMock(status_code=204)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_cls.return_value = mock_client

        await send_discord_notification({"embeds": []})

        mock_client.post.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_notifier_discord.py -v`
Expected: FAIL

- [ ] **Step 3: Implement Discord notifier**

`backend/app/services/notifier_discord.py`:
```python
import json

import httpx

from app.config import settings

CATEGORY_COLORS = {
    "決算短信": 0x3498DB,
    "業績予想": 0xE67E22,
    "配当": 0x2ECC71,
    "説明資料": 0x9B59B6,
    "その他": 0x95A5A6,
}


def build_discord_payload(
    date_str: str,
    watchlist_items: list[dict],
    stats: dict[str, int],
) -> dict:
    embeds = []

    if watchlist_items:
        watchlist_text = ""
        for item in watchlist_items:
            summary_text = json.dumps(item.get("summary", {}), ensure_ascii=False)[:200]
            watchlist_text += (
                f"**【{item['stock_code']} {item['stock_name']}】{item['title']}**\n"
                f"{summary_text}\n\n"
            )

        embeds.append({
            "title": f"⭐ ウォッチリスト銘柄",
            "description": watchlist_text[:4096],
            "color": 0xF1C40F,
        })

    stats_text = " / ".join(f"{cat}: {count}件" for cat, count in stats.items())
    embeds.append({
        "title": f"📋 {date_str} 全銘柄サマリー",
        "description": stats_text or "本日の開示はありません",
        "color": 0x3498DB,
    })

    return {"embeds": embeds}


async def send_discord_notification(payload: dict) -> None:
    if not settings.discord_webhook_url:
        return

    async with httpx.AsyncClient() as client:
        await client.post(
            settings.discord_webhook_url,
            json=payload,
            headers={"Content-Type": "application/json"},
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_notifier_discord.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/notifier_discord.py backend/tests/test_notifier_discord.py
git commit -m "feat: Discord webhook notifier with embed formatting"
```

---

## Task 9: LINE Notifier

**Files:**
- Create: `backend/app/services/notifier_line.py`
- Create: `backend/tests/test_notifier_line.py`

- [ ] **Step 1: Write failing tests**

`backend/tests/test_notifier_line.py`:
```python
from unittest.mock import patch, AsyncMock

import pytest

from app.services.notifier_line import build_line_message, send_line_notification


def test_build_line_message():
    watchlist_items = [
        {"stock_code": "72030", "stock_name": "トヨタ自動車", "title": "決算短信", "summary": {"revenue": "45兆円"}},
    ]
    stats = {"決算短信": 42}

    message = build_line_message("2026-03-18", watchlist_items, stats)

    assert "トヨタ自動車" in message
    assert "決算短信" in message


def test_build_line_message_no_watchlist():
    message = build_line_message("2026-03-18", [], {"決算短信": 5})
    assert "5件" in message


@pytest.mark.asyncio
async def test_send_line_notification():
    with patch("app.services.notifier_line.httpx.AsyncClient") as mock_cls:
        mock_client = AsyncMock()
        mock_client.post.return_value = AsyncMock(status_code=200)
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_cls.return_value = mock_client

        await send_line_notification("テスト通知")

        mock_client.post.assert_called_once()
```

- [ ] **Step 2: Run tests to verify they fail**

Run: `cd backend && python -m pytest tests/test_notifier_line.py -v`
Expected: FAIL

- [ ] **Step 3: Implement LINE notifier**

`backend/app/services/notifier_line.py`:
```python
import json

import httpx

from app.config import settings

LINE_API_URL = "https://api.line.me/v2/bot/message/push"


def build_line_message(
    date_str: str,
    watchlist_items: list[dict],
    stats: dict[str, int],
) -> str:
    lines = [f"📊 {date_str} 適時開示まとめ\n"]

    if watchlist_items:
        lines.append("⭐ ウォッチリスト銘柄")
        for item in watchlist_items:
            summary_text = json.dumps(item.get("summary", {}), ensure_ascii=False)[:150]
            lines.append(f"【{item['stock_code']} {item['stock_name']}】{item['title']}")
            lines.append(summary_text)
            lines.append("")

    lines.append("📋 全銘柄サマリー")
    for cat, count in stats.items():
        lines.append(f"  {cat}: {count}件")

    return "\n".join(lines)


async def send_line_notification(text: str) -> None:
    if not settings.line_channel_access_token or not settings.line_user_id:
        return

    payload = {
        "to": settings.line_user_id,
        "messages": [{"type": "text", "text": text[:5000]}],
    }

    async with httpx.AsyncClient() as client:
        await client.post(
            LINE_API_URL,
            json=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {settings.line_channel_access_token}",
            },
        )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `cd backend && python -m pytest tests/test_notifier_line.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/services/notifier_line.py backend/tests/test_notifier_line.py
git commit -m "feat: LINE Messaging API notifier"
```

---

## Task 10: Scheduler (APScheduler Jobs)

**Files:**
- Create: `backend/app/scheduler.py`
- Modify: `backend/app/main.py` (lifespan for scheduler start/stop)

- [ ] **Step 1: Implement scheduler with job definitions**

`backend/app/scheduler.py`:
```python
import asyncio
import logging
from datetime import datetime, timedelta, timezone

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Disclosure, Stock, NotificationLog, NotificationDisclosure
from app.services.classifier import classify_disclosure
from app.services.pdf_extractor import extract_text_from_pdf
from app.services.scraper import fetch_disclosure_list, fetch_pdf
from app.services.summarizer import summarize_disclosure
from app.services.notifier_discord import build_discord_payload, send_discord_notification
from app.services.notifier_line import build_line_message, send_line_notification

logger = logging.getLogger(__name__)

JST = timezone(timedelta(hours=9))

scheduler = AsyncIOScheduler(timezone="Asia/Tokyo")


async def scrape_job():
    """Fetch new disclosures from TDNET and store them."""
    logger.info("Starting TDNET scrape job")
    db = SessionLocal()
    try:
        disclosures = await fetch_disclosure_list()
        new_count = 0

        for d in disclosures:
            existing = db.query(Disclosure).filter(Disclosure.tdnet_doc_id == d.doc_id).first()
            if existing:
                continue

            stock = db.query(Stock).filter(Stock.code == d.stock_code).first()
            if not stock:
                stock = Stock(code=d.stock_code, name=d.stock_name)
                db.add(stock)
                db.flush()

            category = classify_disclosure(d.title)

            disclosure = Disclosure(
                tdnet_doc_id=d.doc_id,
                stock_id=stock.id,
                title=d.title,
                category=category,
                pdf_url=d.pdf_url,
                disclosed_at=d.disclosed_at,
            )
            db.add(disclosure)
            new_count += 1

        db.commit()
        logger.info(f"Scrape complete: {new_count} new disclosures")

        # Trigger summarization for new unsummarized disclosures
        await summarize_job(db)

    except Exception:
        logger.exception("Scrape job failed")
        db.rollback()
    finally:
        db.close()


async def summarize_job(db: Session | None = None):
    """Summarize unsummarized disclosures."""
    own_session = db is None
    if own_session:
        db = SessionLocal()

    try:
        watchlist_codes = {
            s.code for s in db.query(Stock).filter(Stock.is_watchlist == True).all()
        }

        unsummarized = db.query(Disclosure).filter(Disclosure.summary == None).all()

        for disclosure in unsummarized:
            should_summarize = (
                disclosure.stock and disclosure.stock.code in watchlist_codes
            ) or disclosure.category in ("決算短信", "業績予想", "配当")

            if not should_summarize:
                continue

            if not disclosure.pdf_text and disclosure.pdf_url:
                try:
                    pdf_bytes = await fetch_pdf(disclosure.pdf_url)
                    disclosure.pdf_text = extract_text_from_pdf(pdf_bytes)
                except Exception:
                    logger.exception(f"PDF fetch failed: {disclosure.pdf_url}")
                    continue

            if disclosure.pdf_text:
                try:
                    disclosure.summary = summarize_disclosure(
                        category=disclosure.category,
                        title=disclosure.title,
                        text=disclosure.pdf_text,
                    )
                except Exception:
                    logger.exception(f"Summarization failed: {disclosure.id}")

        db.commit()
    except Exception:
        logger.exception("Summarize job failed")
        db.rollback()
    finally:
        if own_session:
            db.close()


async def notification_job():
    """Send daily summary notification to Discord and LINE."""
    logger.info("Starting notification job")
    db = SessionLocal()
    try:
        today = datetime.now(JST).date()
        start = datetime(today.year, today.month, today.day, tzinfo=JST)
        end = start + timedelta(days=1)

        disclosures = (
            db.query(Disclosure)
            .filter(Disclosure.disclosed_at >= start, Disclosure.disclosed_at < end)
            .all()
        )

        if not disclosures:
            logger.info("No disclosures today, skipping notification")
            return

        # Build stats
        stats: dict[str, int] = {}
        watchlist_items: list[dict] = []

        for d in disclosures:
            stats[d.category] = stats.get(d.category, 0) + 1
            if d.stock and d.stock.is_watchlist:
                watchlist_items.append({
                    "stock_code": d.stock.code,
                    "stock_name": d.stock.name,
                    "title": d.title,
                    "summary": d.summary,
                })

        date_str = today.isoformat()

        # Send Discord
        try:
            discord_payload = build_discord_payload(date_str, watchlist_items, stats)
            await send_discord_notification(discord_payload)
        except Exception:
            logger.exception("Discord notification failed")

        # Send LINE
        try:
            line_message = build_line_message(date_str, watchlist_items, stats)
            await send_line_notification(line_message)
        except Exception:
            logger.exception("LINE notification failed")

        # Log notification
        notification = NotificationLog(
            channel="discord+line",
            payload={"stats": stats, "watchlist_count": len(watchlist_items)},
        )
        db.add(notification)
        for d in disclosures:
            db.add(NotificationDisclosure(
                notification_id=notification.id,
                disclosure_id=d.id,
            ))
        db.commit()

        logger.info(f"Notification sent: {len(disclosures)} disclosures")

    except Exception:
        logger.exception("Notification job failed")
        db.rollback()
    finally:
        db.close()


def configure_scheduler():
    """Add jobs to scheduler. Called once at app startup."""
    hour, minute = settings.notification_time.split(":")

    # Scrape every N minutes on weekdays 9:00-18:00 JST
    scheduler.add_job(
        scrape_job,
        CronTrigger(
            day_of_week="mon-fri",
            hour="9-17",
            minute=f"*/{settings.scrape_interval_minutes}",
            timezone="Asia/Tokyo",
        ),
        id="scrape_job",
        replace_existing=True,
    )

    # Daily notification
    scheduler.add_job(
        notification_job,
        CronTrigger(
            day_of_week="mon-fri",
            hour=int(hour),
            minute=int(minute),
            timezone="Asia/Tokyo",
        ),
        id="notification_job",
        replace_existing=True,
    )
```

- [ ] **Step 2: Update main.py with lifespan**

Update `backend/app/main.py` — add lifespan context manager:
```python
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import disclosures, stocks, watchlist, stats
from app.scheduler import scheduler, configure_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_scheduler()
    scheduler.start()
    yield
    scheduler.shutdown()


app = FastAPI(title="TDNET Summarizer API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(disclosures.router)
app.include_router(stocks.router)
app.include_router(watchlist.router)
app.include_router(stats.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
```

- [ ] **Step 3: Verify scheduler starts with app**

Run: `docker compose up backend`
Expected: Logs show "Adding job" messages from APScheduler at startup

- [ ] **Step 4: Commit**

```bash
git add backend/app/scheduler.py backend/app/main.py
git commit -m "feat: APScheduler with scrape, summarize, and notification jobs"
```

---

## Task 11: Frontend — API Client & Shared Components

**Files:**
- Create: `frontend/src/lib/api.ts`
- Create: `frontend/src/components/date-picker.tsx`
- Create: `frontend/src/components/category-tabs.tsx`
- Create: `frontend/src/components/daily-stats.tsx`
- Create: `frontend/src/components/watchlist-badge.tsx`

- [ ] **Step 1: Install shadcn/ui and dependencies**

```bash
cd frontend && npx shadcn@latest init
npx shadcn@latest add button card badge tabs input
```

- [ ] **Step 2: Create API client**

`frontend/src/lib/api.ts`:
```typescript
const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchApi<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: { "Content-Type": "application/json", ...options?.headers },
  });
  if (!res.ok) throw new Error(`API error: ${res.status}`);
  return res.json();
}

export interface Stock {
  id: number;
  code: string;
  name: string;
  is_watchlist: boolean;
}

export interface Disclosure {
  id: number;
  tdnet_doc_id: string | null;
  stock: Stock | null;
  title: string;
  category: string;
  pdf_url: string | null;
  summary: Record<string, unknown> | null;
  disclosed_at: string;
}

export interface DisclosureList {
  items: Disclosure[];
  total: number;
}

export interface DailyStats {
  date: string;
  total: number;
  by_category: Record<string, number>;
}

export const api = {
  getDisclosures: (params: Record<string, string>) => {
    const qs = new URLSearchParams(params).toString();
    return fetchApi<DisclosureList>(`/api/disclosures?${qs}`);
  },
  getDisclosure: (id: number) => fetchApi<Disclosure>(`/api/disclosures/${id}`),
  getDailyStats: (date?: string) => {
    const qs = date ? `?date=${date}` : "";
    return fetchApi<DailyStats>(`/api/stats/daily${qs}`);
  },
  getWatchlist: () => fetchApi<Stock[]>("/api/watchlist"),
  addToWatchlist: (stockCode: string) =>
    fetchApi<Stock>("/api/watchlist", {
      method: "POST",
      body: JSON.stringify({ stock_code: stockCode }),
    }),
  removeFromWatchlist: (stockId: number) =>
    fetchApi<void>(`/api/watchlist/${stockId}`, { method: "DELETE" }),
  searchStocks: (q: string) => fetchApi<Stock[]>(`/api/stocks/search?q=${q}`),
};
```

- [ ] **Step 3: Create shared UI components**

`frontend/src/components/category-tabs.tsx`:
```tsx
"use client";

import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";

const CATEGORIES = [
  { value: "", label: "全て" },
  { value: "決算短信", label: "決算短信" },
  { value: "業績予想", label: "業績予想" },
  { value: "配当", label: "配当" },
  { value: "説明資料", label: "説明資料" },
  { value: "その他", label: "その他" },
];

interface Props {
  value: string;
  onChange: (value: string) => void;
}

export function CategoryTabs({ value, onChange }: Props) {
  return (
    <Tabs value={value} onValueChange={onChange}>
      <TabsList>
        {CATEGORIES.map((cat) => (
          <TabsTrigger key={cat.value} value={cat.value}>
            {cat.label}
          </TabsTrigger>
        ))}
      </TabsList>
    </Tabs>
  );
}
```

`frontend/src/components/daily-stats.tsx`:
```tsx
interface Props {
  stats: Record<string, number>;
  total: number;
}

export function DailyStats({ stats, total }: Props) {
  return (
    <div className="flex items-center gap-4 text-sm text-muted-foreground py-2">
      <span className="font-medium">計 {total}件</span>
      {Object.entries(stats).map(([cat, count]) => (
        <span key={cat}>
          {cat}: {count}件
        </span>
      ))}
    </div>
  );
}
```

`frontend/src/components/watchlist-badge.tsx`:
```tsx
import { Badge } from "@/components/ui/badge";

export function WatchlistBadge() {
  return (
    <Badge variant="secondary" className="bg-yellow-100 text-yellow-800">
      ⭐ ウォッチ
    </Badge>
  );
}
```

- [ ] **Step 4: Commit**

```bash
git add frontend/src/lib/ frontend/src/components/
git commit -m "feat: frontend API client and shared UI components"
```

---

## Task 12: Frontend — Main Disclosure List Page

**Files:**
- Create: `frontend/src/components/disclosure-card.tsx`
- Create: `frontend/src/components/disclosure-list.tsx`
- Modify: `frontend/src/app/page.tsx`
- Modify: `frontend/src/app/layout.tsx`

- [ ] **Step 1: Create disclosure card component**

`frontend/src/components/disclosure-card.tsx`:
```tsx
"use client";

import { useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { WatchlistBadge } from "./watchlist-badge";
import type { Disclosure } from "@/lib/api";

const CATEGORY_COLORS: Record<string, string> = {
  "決算短信": "bg-blue-100 text-blue-800",
  "業績予想": "bg-orange-100 text-orange-800",
  "配当": "bg-green-100 text-green-800",
  "説明資料": "bg-purple-100 text-purple-800",
  "その他": "bg-gray-100 text-gray-800",
};

interface Props {
  disclosure: Disclosure;
}

export function DisclosureCard({ disclosure }: Props) {
  const [expanded, setExpanded] = useState(false);
  const colorClass = CATEGORY_COLORS[disclosure.category] || CATEGORY_COLORS["その他"];
  const time = new Date(disclosure.disclosed_at).toLocaleTimeString("ja-JP", {
    hour: "2-digit",
    minute: "2-digit",
  });

  return (
    <Card className="cursor-pointer" onClick={() => setExpanded(!expanded)}>
      <CardHeader className="pb-2">
        <div className="flex items-center gap-2 flex-wrap">
          <span className="text-sm text-muted-foreground">{time}</span>
          <Badge className={colorClass}>{disclosure.category}</Badge>
          {disclosure.stock?.is_watchlist && <WatchlistBadge />}
          <CardTitle className="text-base">{disclosure.title}</CardTitle>
        </div>
        {disclosure.stock && (
          <p className="text-sm text-muted-foreground">
            {disclosure.stock.code} {disclosure.stock.name}
          </p>
        )}
      </CardHeader>
      {expanded && disclosure.summary && (
        <CardContent>
          <pre className="text-sm whitespace-pre-wrap bg-muted p-3 rounded">
            {JSON.stringify(disclosure.summary, null, 2)}
          </pre>
          {disclosure.pdf_url && (
            <a
              href={disclosure.pdf_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-blue-600 underline mt-2 inline-block"
              onClick={(e) => e.stopPropagation()}
            >
              PDF原文を開く
            </a>
          )}
        </CardContent>
      )}
    </Card>
  );
}
```

- [ ] **Step 2: Create disclosure list (grouped by stock)**

`frontend/src/components/disclosure-list.tsx`:
```tsx
import { DisclosureCard } from "./disclosure-card";
import type { Disclosure } from "@/lib/api";

interface Props {
  disclosures: Disclosure[];
}

export function DisclosureList({ disclosures }: Props) {
  // Group by stock code
  const grouped = new Map<string, Disclosure[]>();
  for (const d of disclosures) {
    const key = d.stock?.code || "unknown";
    if (!grouped.has(key)) grouped.set(key, []);
    grouped.get(key)!.push(d);
  }

  // Sort: watchlist stocks first
  const entries = [...grouped.entries()].sort((a, b) => {
    const aWatch = a[1][0]?.stock?.is_watchlist ? 0 : 1;
    const bWatch = b[1][0]?.stock?.is_watchlist ? 0 : 1;
    return aWatch - bWatch;
  });

  return (
    <div className="space-y-4">
      {entries.map(([code, items]) => (
        <div key={code}>
          <h3 className="text-sm font-medium text-muted-foreground mb-2">
            {items[0]?.stock?.code} {items[0]?.stock?.name}
          </h3>
          <div className="space-y-2">
            {items.map((d) => (
              <DisclosureCard key={d.id} disclosure={d} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
```

- [ ] **Step 3: Build main page**

`frontend/src/app/page.tsx`:
```tsx
"use client";

import { useEffect, useState } from "react";
import { api, type Disclosure, type DailyStats as DailyStatsType } from "@/lib/api";
import { CategoryTabs } from "@/components/category-tabs";
import { DailyStats } from "@/components/daily-stats";
import { DisclosureList } from "@/components/disclosure-list";

export default function Home() {
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [category, setCategory] = useState("");
  const [disclosures, setDisclosures] = useState<Disclosure[]>([]);
  const [stats, setStats] = useState<DailyStatsType | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    const params: Record<string, string> = { date };
    if (category) params.category = category;

    Promise.all([
      api.getDisclosures(params),
      api.getDailyStats(date),
    ]).then(([disclosureData, statsData]) => {
      setDisclosures(disclosureData.items);
      setStats(statsData);
      setLoading(false);
    });
  }, [date, category]);

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">TDNET 適時開示まとめ</h1>

      <div className="flex items-center gap-4 mb-4">
        <input
          type="date"
          value={date}
          onChange={(e) => setDate(e.target.value)}
          className="border rounded px-3 py-1.5 text-sm"
        />
      </div>

      {stats && <DailyStats stats={stats.by_category} total={stats.total} />}

      <CategoryTabs value={category} onChange={setCategory} />

      <div className="mt-4">
        {loading ? (
          <p className="text-muted-foreground">読み込み中...</p>
        ) : disclosures.length === 0 ? (
          <p className="text-muted-foreground">該当する開示はありません</p>
        ) : (
          <DisclosureList disclosures={disclosures} />
        )}
      </div>
    </main>
  );
}
```

- [ ] **Step 4: Update layout**

`frontend/src/app/layout.tsx`:
```tsx
import type { Metadata } from "next";
import { Inter } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const inter = Inter({ subsets: ["latin"] });

export const metadata: Metadata = {
  title: "TDNET適時開示まとめ",
  description: "TDNETの適時開示情報を自動取得・分類・要約",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ja">
      <body className={inter.className}>
        <nav className="border-b px-4 py-3">
          <div className="container mx-auto max-w-4xl flex gap-6 text-sm">
            <Link href="/" className="font-bold">TDNET まとめ</Link>
            <Link href="/watchlist" className="text-muted-foreground hover:text-foreground">ウォッチリスト</Link>
            <Link href="/search" className="text-muted-foreground hover:text-foreground">履歴検索</Link>
          </div>
        </nav>
        {children}
      </body>
    </html>
  );
}
```

- [ ] **Step 5: Verify page renders**

Run: `docker compose up frontend`
Verify: `http://localhost:3000` shows the main page layout (empty data is fine at this stage)

- [ ] **Step 6: Commit**

```bash
git add frontend/src/
git commit -m "feat: main disclosure list page with category tabs and grouped view"
```

---

## Task 13: Frontend — Watchlist Management Page

**Files:**
- Create: `frontend/src/components/stock-search.tsx`
- Create: `frontend/src/app/watchlist/page.tsx`

- [ ] **Step 1: Create stock search component**

`frontend/src/components/stock-search.tsx`:
```tsx
"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { api, type Stock } from "@/lib/api";

interface Props {
  onAdd: () => void;
}

export function StockSearch({ onAdd }: Props) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Stock[]>([]);

  const handleSearch = async () => {
    if (query.length < 1) return;
    const stocks = await api.searchStocks(query);
    setResults(stocks);
  };

  const handleAdd = async (code: string) => {
    await api.addToWatchlist(code);
    setResults([]);
    setQuery("");
    onAdd();
  };

  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <Input
          placeholder="銘柄コード or 銘柄名"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && handleSearch()}
        />
        <Button onClick={handleSearch}>検索</Button>
      </div>
      {results.length > 0 && (
        <div className="border rounded p-2 space-y-1">
          {results.map((s) => (
            <div key={s.id} className="flex items-center justify-between py-1">
              <span className="text-sm">{s.code} {s.name}</span>
              <Button size="sm" variant="outline" onClick={() => handleAdd(s.code)}>
                追加
              </Button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
```

- [ ] **Step 2: Create watchlist page**

`frontend/src/app/watchlist/page.tsx`:
```tsx
"use client";

import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { StockSearch } from "@/components/stock-search";
import { api, type Stock } from "@/lib/api";

export default function WatchlistPage() {
  const [stocks, setStocks] = useState<Stock[]>([]);

  const loadWatchlist = () => {
    api.getWatchlist().then(setStocks);
  };

  useEffect(loadWatchlist, []);

  const handleRemove = async (stockId: number) => {
    await api.removeFromWatchlist(stockId);
    loadWatchlist();
  };

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">ウォッチリスト管理</h1>

      <div className="mb-6">
        <h2 className="text-lg font-medium mb-2">銘柄を追加</h2>
        <StockSearch onAdd={loadWatchlist} />
      </div>

      <h2 className="text-lg font-medium mb-2">登録済み銘柄</h2>
      {stocks.length === 0 ? (
        <p className="text-muted-foreground">ウォッチリストは空です</p>
      ) : (
        <div className="space-y-2">
          {stocks.map((s) => (
            <Card key={s.id}>
              <CardContent className="flex items-center justify-between py-3">
                <span>{s.code} {s.name}</span>
                <Button size="sm" variant="destructive" onClick={() => handleRemove(s.id)}>
                  削除
                </Button>
              </CardContent>
            </Card>
          ))}
        </div>
      )}
    </main>
  );
}
```

- [ ] **Step 3: Commit**

```bash
git add frontend/src/components/stock-search.tsx frontend/src/app/watchlist/
git commit -m "feat: watchlist management page with stock search"
```

---

## Task 14: Frontend — History Search Page

**Files:**
- Create: `frontend/src/app/search/page.tsx`

- [ ] **Step 1: Create search page**

`frontend/src/app/search/page.tsx`:
```tsx
"use client";

import { useState } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import { CategoryTabs } from "@/components/category-tabs";
import { DisclosureList } from "@/components/disclosure-list";
import { api, type Disclosure } from "@/lib/api";

export default function SearchPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [stockCode, setStockCode] = useState("");
  const [category, setCategory] = useState("");
  const [keyword, setKeyword] = useState("");
  const [results, setResults] = useState<Disclosure[]>([]);
  const [searched, setSearched] = useState(false);

  const handleSearch = async () => {
    const params: Record<string, string> = {};
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    if (category) params.category = category;
    if (stockCode) params.stock_code = stockCode;
    if (keyword) params.q = keyword;

    const data = await api.getDisclosures(params);
    setResults(data.items);
    setSearched(true);
  };

  return (
    <main className="container mx-auto px-4 py-6 max-w-4xl">
      <h1 className="text-2xl font-bold mb-4">履歴検索</h1>

      <div className="space-y-3 mb-4">
        <div className="flex gap-2 items-center">
          <label className="text-sm w-20">期間</label>
          <input
            type="date"
            value={dateFrom}
            onChange={(e) => setDateFrom(e.target.value)}
            className="border rounded px-3 py-1.5 text-sm"
          />
          <span>〜</span>
          <input
            type="date"
            value={dateTo}
            onChange={(e) => setDateTo(e.target.value)}
            className="border rounded px-3 py-1.5 text-sm"
          />
        </div>
        <div className="flex gap-2 items-center">
          <label className="text-sm w-20">銘柄</label>
          <Input
            placeholder="銘柄コード"
            value={stockCode}
            onChange={(e) => setStockCode(e.target.value)}
            className="max-w-40"
          />
        </div>
        <div className="flex gap-2 items-center">
          <label className="text-sm w-20">キーワード</label>
          <Input
            placeholder="フリーワード"
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
          />
        </div>

        <CategoryTabs value={category} onChange={setCategory} />

        <Button onClick={handleSearch}>検索</Button>
      </div>

      {searched && (
        results.length === 0 ? (
          <p className="text-muted-foreground">該当する開示はありません</p>
        ) : (
          <DisclosureList disclosures={results} />
        )
      )}
    </main>
  );
}
```

- [ ] **Step 2: Commit**

```bash
git add frontend/src/app/search/
git commit -m "feat: history search page with date range, category, and keyword filters"
```

---

## Task 15: End-to-End Integration Test

**Files:**
- No new files — verify the full flow works with Docker Compose

- [ ] **Step 1: Run all backend tests**

```bash
cd backend && python -m pytest -v
```
Expected: All tests PASS

- [ ] **Step 2: Start full stack**

```bash
docker compose up --build -d
```

- [ ] **Step 3: Verify health endpoint**

```bash
curl http://localhost:8000/api/health
```
Expected: `{"status": "ok"}`

- [ ] **Step 4: Run Alembic migration**

```bash
docker compose exec backend alembic upgrade head
```
Expected: Tables created in PostgreSQL

- [ ] **Step 5: Verify frontend connects to backend**

Open `http://localhost:3000` — should show the main page.
Navigate to `/watchlist` and `/search` — both pages should load without errors.

- [ ] **Step 6: Commit any integration fixes**

```bash
git add -A
git commit -m "fix: integration fixes from end-to-end testing"
```
