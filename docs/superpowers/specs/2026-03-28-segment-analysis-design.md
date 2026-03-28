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

## Data Model

### SegmentReport

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| stock_code | String(10) | e.g. "9369" |
| stock_name | String(255) | e.g. "キユソ流通" |
| fiscal_year | String(10) | e.g. "2026-11" (fiscal year end) |
| quarter | Integer | 1, 2, 3, or 4 |
| is_cumulative | Boolean | true=cumulative, false=quarterly standalone (calculated) |
| period_label | String(50) | e.g. "2026年11月期 1Q" for display |
| pdf_url | String, nullable | Source TDNET PDF URL |
| created_at | DateTime | |

**Unique constraint:** `(stock_code, fiscal_year, quarter, is_cumulative)`

### SegmentData

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| report_id | Integer FK → SegmentReport | Parent report |
| segment_name | String(100) | e.g. "共同物流事業", "全社合計" |
| revenue | BigInteger, nullable | Operating revenue in millions of yen |
| operating_profit | BigInteger, nullable | Operating profit in millions of yen |
| revenue_yoy | Float, nullable | Year-over-year change (%) |
| operating_profit_yoy | Float, nullable | Year-over-year change (%) |
| operating_margin | Float, nullable | Auto-calculated: operating_profit / revenue * 100 |

**Index:** `(report_id, segment_name)`

## CLI Script

**`scripts/import_segment.py`**

```bash
# Direct JSON input
python scripts/import_segment.py \
  --stock-code 9369 --stock-name "キユソ流通" \
  --fiscal-year 2026-11 --quarter 1 \
  --data '[{"segment_name": "共同物流事業", "revenue": 33832, "operating_profit": 550, ...}]'

# From JSON file
python scripts/import_segment.py \
  --stock-code 9369 --stock-name "キユソ流通" \
  --fiscal-year 2026-11 --quarter 1 \
  --file data/segments/9369_2026-11_1Q.json
```

Behavior:
- Saves with `is_cumulative=true`
- Auto-calculates `operating_margin` from revenue and operating_profit
- If previous quarter cumulative data exists, auto-generates quarterly standalone record (`is_cumulative=false`)
- Upserts: if same stock_code/fiscal_year/quarter/is_cumulative already exists, replaces it

### Quarterly Standalone Calculation

When cumulative data for quarter N is imported and quarter N-1 cumulative data exists:

```
Q(N) standalone = Q(N) cumulative - Q(N-1) cumulative
```

For Q1, cumulative equals standalone (no previous quarter to subtract).

This applies per-segment: each segment's revenue and operating_profit are subtracted independently. YoY percentages are NOT subtracted — they are recalculated from standalone values if previous year data exists.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/segments/stocks` | List stocks that have segment data |
| GET | `/api/segments/{stock_code}` | All segment reports for a stock (both cumulative and standalone) |
| GET | `/api/segments/{stock_code}/quarterly` | Quarterly standalone data only |
| GET | `/api/segments/{stock_code}/chart` | Chart-ready time series by segment |

All endpoints are public (no authentication).

### GET `/api/segments/stocks`

Response:
```json
[
  {"stock_code": "9369", "stock_name": "キユソ流通", "latest_quarter": "2026年11月期 1Q"}
]
```

### GET `/api/segments/{stock_code}`

Query params: `fiscal_year` (optional filter)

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

### GET `/api/segments/{stock_code}/chart`

Returns data formatted for Recharts consumption:
```json
{
  "revenue": [
    {"period": "1Q", "共同物流事業": 33832, "専用物流事業": 9727, "関連事業": 6528},
    {"period": "2Q", ...}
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
- **Toggle**: cumulative / quarterly standalone view
- **Table**: segment × quarter matrix (revenue, operating profit, margin, YoY)
- **Bar chart**: revenue and operating profit by segment over quarters
- **Line chart**: operating margin trend by segment
- All charts use Recharts

### Navigation
- Add "セグメント分析" link to existing nav in `layout.tsx`

### New dependency
- `recharts` package for charts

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
5. User views results at /segments/9369
```
