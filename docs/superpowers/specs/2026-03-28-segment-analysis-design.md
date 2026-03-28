# Segment Analysis Design

## Overview

Add segment data management and quarterly analysis to the existing TDNET summarizer app. Users specify a stock code, Claude Code extracts segment information from the earnings PDF, and imports it via CLI. The frontend displays segment data tables, quarterly calculations, and trend charts.

## Requirements

- Manual stock selection: user specifies stock code and quarter in conversation
- Claude Code extracts segment info from TDNET earnings PDFs (no Claude API needed)
- CLI script imports structured segment data into DB
- Automatic quarterly standalone calculation from cumulative data (2Q cumulative - 1Q = 2Q standalone)
- Year-over-year comparison
- Segment-level operating margin and trend charts
- Web UI: stock list page + per-stock detail page with tables and charts
- All endpoints are public (no auth)
- Data deletion/correction via CLI only (no delete API)

## Data Model

### SegmentReport

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| stock_code | String(5) | e.g. "9369" (matches existing Stock.code) |
| stock_name | String(255) | e.g. "キユソ流通" |
| fiscal_year | String(10) | e.g. "2026-11" (fiscal year end) |
| quarter | Integer | 1, 2, 3, or 4 |
| is_cumulative | Boolean | true=cumulative, false=quarterly standalone (calculated) |
| period_label | String(50) | e.g. "2026年11月期 1Q" for display |
| pdf_url | String, nullable | Source TDNET PDF URL |
| created_at | DateTime | |
| updated_at | DateTime | |

**Unique constraint:** `(stock_code, fiscal_year, quarter, is_cumulative)`

Note: SegmentReport stores `stock_code` and `stock_name` directly rather than FK to Stock table. This is intentional — segment analysis may target stocks not in the TDNET disclosure watchlist, and avoids coupling the two features.

### SegmentData

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| report_id | Integer FK → SegmentReport | Parent report |
| segment_name | String(100) | e.g. "共同物流事業", "全社合計" |
| revenue | Integer, nullable | Operating revenue in millions of yen |
| operating_profit | Integer, nullable | Operating profit in millions of yen |
| revenue_yoy | Float, nullable | Year-over-year change (%) — from PDF for cumulative, calculated for standalone |
| operating_profit_yoy | Float, nullable | Year-over-year change (%) |
| operating_margin | Float, nullable | Auto-calculated: operating_profit / revenue * 100 (null if revenue is 0 or null) |
| created_at | DateTime | |

**Index:** `(report_id, segment_name)` unique

## CLI Script

**`scripts/import_segment.py`**

```bash
# Direct JSON input
python scripts/import_segment.py \
  --stock-code 9369 --stock-name "キユソ流通" \
  --fiscal-year 2026-11 --quarter 1 \
  --data '[{"segment_name": "共同物流事業", "revenue": 33832, "operating_profit": 550, "revenue_yoy": 2.3, "operating_profit_yoy": -26.1}]'

# From JSON file
python scripts/import_segment.py \
  --stock-code 9369 --stock-name "キユソ流通" \
  --fiscal-year 2026-11 --quarter 1 \
  --file data/segments/9369_2026-11_1Q.json

# Delete a report
python scripts/import_segment.py \
  --stock-code 9369 --fiscal-year 2026-11 --quarter 1 --delete
```

### Behavior

- Validates: quarter must be 1-4, JSON must be valid, no duplicate segment_name within a report
- Saves with `is_cumulative=true`
- Auto-calculates `operating_margin`: `operating_profit / revenue * 100` (null if revenue is 0 or null)
- Upserts: if same stock_code/fiscal_year/quarter/is_cumulative already exists, replaces it
- After upsert, triggers quarterly standalone calculation for this quarter AND any subsequent quarters that depend on it

### Quarterly Standalone Calculation

When cumulative data for quarter N is imported and quarter N-1 cumulative data exists:

```
Q(N) standalone = Q(N) cumulative - Q(N-1) cumulative
```

For Q1, cumulative equals standalone (copied as-is).

This applies per-segment (matched by segment_name): each segment's revenue and operating_profit are subtracted independently.

**YoY for standalone values:**
- CLI input YoY values are stored as-is for cumulative records (from PDF)
- For standalone records, YoY is recalculated from previous year's standalone data if available, otherwise set to null

**Edge cases:**
- If Q(N-1) data doesn't exist, standalone calculation is skipped (only cumulative is saved). When Q(N-1) is later imported, all dependent quarters are recalculated.
- If Q(N-1) data is modified, all subsequent standalone records (Q(N), Q(N+1), ...) in the same fiscal year are recalculated.
- A segment that exists in Q(N) but not Q(N-1) gets its cumulative value as standalone.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/segments/stocks` | List stocks that have segment data |
| GET | `/api/segments/{stock_code}` | All segment reports for a stock |
| GET | `/api/segments/{stock_code}/quarterly` | Quarterly standalone data only (same format as above, filtered) |
| GET | `/api/segments/{stock_code}/chart` | Chart-ready time series by segment |

All endpoints are public (no authentication). Non-existent stock_code returns empty results (not 404).

### GET `/api/segments/stocks`

Response:
```json
[
  {"stock_code": "9369", "stock_name": "キユソ流通", "latest_quarter": "2026年11月期 1Q"}
]
```

### GET `/api/segments/{stock_code}`

Query params: `fiscal_year` (optional), `is_cumulative` (optional boolean)

Response:
```json
{
  "stock_code": "9369",
  "stock_name": "キユソ流通",
  "reports": [
    {
      "fiscal_year": "2026-11",
      "quarter": 1,
      "is_cumulative": true,
      "period_label": "2026年11月期 1Q",
      "segments": [
        {"segment_name": "共同物流事業", "revenue": 33832, "operating_profit": 550, "revenue_yoy": 2.3, "operating_profit_yoy": -26.1, "operating_margin": 1.63},
        {"segment_name": "全社合計", "revenue": 50089, "operating_profit": 1289, "revenue_yoy": 3.2, "operating_profit_yoy": 5.4, "operating_margin": 2.57}
      ]
    }
  ]
}
```

### GET `/api/segments/{stock_code}/quarterly`

Same response format as above, but only returns `is_cumulative=false` records.

### GET `/api/segments/{stock_code}/chart`

Query params: `fiscal_year` (required), `exclude_segments` (optional, comma-separated segment names to exclude from chart, e.g. "調整額")

Returns data formatted for Recharts. Period includes fiscal year for multi-year comparison:
```json
{
  "segments": ["共同物流事業", "専用物流事業", "関連事業"],
  "revenue": [
    {"period": "25/11 1Q", "共同物流事業": 33100, "専用物流事業": 9536, "関連事業": 5919},
    {"period": "26/11 1Q", "共同物流事業": 33832, "専用物流事業": 9727, "関連事業": 6528}
  ],
  "operating_profit": [...],
  "operating_margin": [...]
}
```

## Frontend

### Pages

**`/segments` (Stock list)**
- Cards showing stocks with segment data
- Each card: stock code, name, latest quarter revenue/profit
- Link to detail page

**`/segments/[stockCode]` (Stock detail)**
- **Fiscal year selector** dropdown
- **Toggle**: cumulative / quarterly standalone view
- **Table**: segment × quarter matrix (revenue, operating profit, margin, YoY). Horizontally scrollable on mobile.
- **Bar chart**: revenue and operating profit by segment over quarters (Recharts BarChart)
- **Line chart**: operating margin trend by segment (Recharts LineChart)
- "調整額" and similar non-business segments are excluded from charts by default

### Navigation
- Add "セグメント分析" link to existing nav in `layout.tsx`

### New dependency
- `recharts` package for charts (verify React 19 compatibility before adding)

## Workflow Summary

```
1. User: "9369の2026年11月期1Q決算短信を処理して"
2. Claude Code:
   a. Fetch PDF from TDNET
   b. Extract text with pdfplumber
   c. Read segment info from text
   d. Run: python scripts/import_segment.py --stock-code 9369 ...
3. DB: SegmentReport + SegmentData records created
4. If previous quarter exists: quarterly standalone auto-calculated
5. If previous quarter is modified: dependent standalones recalculated
6. User views results at /segments/9369
```
