# Twitter Summarizer Design

## Overview

Add periodic tweet fetching and summarization to the existing TDNET summarizer app. Users can register X (Twitter) accounts to monitor, and the system fetches tweets every 6 hours, summarizes them with Claude, and delivers summaries via web UI, Discord, and LINE.

## Requirements

- Users can add/remove monitored accounts via the web UI (admin-only)
- Tweets fetched every 6 hours via TwitterAPI.io
- Summaries generated per-account using Claude API
- Summaries viewable by anyone on a mobile-friendly web page
- Past summaries stored indefinitely
- Discord/LINE notifications on new summary generation
- Write operations (add/delete accounts) require admin token; read operations are public

## Migration from Existing Twitter Endpoints

The existing `backend/app/routers/twitter.py` provides ad-hoc tweet fetching (`GET /api/twitter/tweets/{username}`) and instant summarization (`GET /api/twitter/tweets/{username}/summary`) without DB persistence. These endpoints will be **removed** and replaced by the new DB-backed design. The existing `backend/app/services/twitter_fetcher.py` will be **reused** as the underlying fetch mechanism.

## Data Model

Three new tables added to the existing database:

### TwitterAccount

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| username | String, unique | X screen name (without @) |
| display_name | String | Display name from X profile |
| is_active | Boolean | Monitoring ON/OFF, default true |
| created_at | DateTime | Account registration time |
| updated_at | DateTime | Last modified time |

### TwitterTweet

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| account_id | Integer FK → TwitterAccount | Parent account |
| tweet_id | String, unique | X tweet ID |
| text | Text | Tweet full text |
| like_count | Integer | |
| retweet_count | Integer | |
| reply_count | Integer | |
| view_count | Integer, default 0 | May be 0 if unavailable |
| tweeted_at | DateTime | Original tweet timestamp |
| created_at | DateTime | Record creation time |

**Indexes:** `(account_id, tweeted_at)` composite index for period queries.

### TwitterSummary

| Column | Type | Description |
|--------|------|-------------|
| id | Integer PK | Auto-increment |
| account_id | Integer FK → TwitterAccount | Parent account |
| period_start | DateTime | Summary coverage start |
| period_end | DateTime | Summary coverage end |
| tweet_count | Integer | Number of tweets summarized |
| summary_text | Text | Claude-generated summary |
| created_at | DateTime | When summary was generated |
| notified_at | DateTime, nullable | When notification was sent |

**Indexes:** `(account_id, period_end)` composite index for latest summary lookup.

### TwitterSummaryTweet (join table)

| Column | Type | Description |
|--------|------|-------------|
| summary_id | Integer FK → TwitterSummary | |
| tweet_id | Integer FK → TwitterTweet | |

Composite PK on `(summary_id, tweet_id)`. Tracks exactly which tweets were included in each summary.

## Backend

### Configuration Additions (config.py Settings)

- `twitter_api_key: str` — TwitterAPI.io API key (existing)
- `twitter_admin_token: str` — Shared secret for admin endpoints
- `twitter_fetch_interval_hours: int = 6` — Fetch interval

### Scheduled Job (APScheduler, every 6 hours, 24/7 including weekends)

Uses IntervalTrigger (unlike TDNET's CronTrigger which is weekday-only).

1. Query TwitterAccount where is_active=true
2. For each account (failures in one account do not block others):
   a. Fetch tweets from TwitterAPI.io (1-2 pages)
   b. Skip tweets already in DB (by tweet_id), save new ones
   c. If no new tweets, skip to next account
   d. Collect un-summarized tweets (tweets not linked to any summary via TwitterSummaryTweet)
   e. Send to Claude API for summarization
   f. Save TwitterSummary record and link tweets via TwitterSummaryTweet
   g. Send Discord/LINE notification with summary text and web link
3. On first run for an account (no prior summary), summarize all fetched tweets

### Error Handling

- Per-account error isolation: if one account fails (API error, rate limit), log the error and continue with the next account
- TwitterAPI.io failures: retry up to 2 times with exponential backoff (reuse existing pattern from `scraper.py`)
- Claude API failures: skip summarization, leave tweets un-summarized for next cycle

### API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/twitter/accounts` | Public | List monitored accounts |
| POST | `/api/twitter/accounts` | Admin | Add account (body: `{username}`) |
| DELETE | `/api/twitter/accounts/{id}` | Admin | Soft-delete (set is_active=false) |
| GET | `/api/twitter/summaries` | Public | List summaries (query: `account_id`, `page`, `per_page` default 20, max 100) |
| GET | `/api/twitter/summaries/{id}` | Public | Summary detail with source tweets |
| POST | `/api/twitter/summaries/refresh` | Admin | Manually trigger fetch & summarize (optional query: `account_id` for single account) |

### Admin Authentication

- Environment variable `TWITTER_ADMIN_TOKEN` holds the shared secret
- FastAPI dependency that checks `Authorization: Bearer <token>` header
- Admin endpoints use this dependency; GET endpoints have no authentication

## Frontend

### Pages

**`/twitter` (Main page)**
- List of monitored accounts with display name and last summary time
- Latest summary card for each account
- "Update now" button (calls refresh endpoint, admin only)
- Mobile-first responsive design

**`/twitter/[username]` (Account detail page)**
- Summary history in reverse chronological order (paginated)
- Each summary expandable to show source tweets

**Admin mode**
- "Admin" button in header opens token input dialog
- Token stored in localStorage
- After auth: account add form, delete buttons, and refresh button become visible

### Navigation
- Add "Twitter" link to existing nav in `frontend/src/app/layout.tsx`

## Notifications

### Discord
Reuse `send_discord_notification()` from existing `notifier_discord.py` for HTTP posting. Build a new payload function for Twitter summaries with Embed format:
- Title: `@username のツイート要約`
- Body: Summary text
- Footer: Period, tweet count
- Link to web page

### LINE
Reuse `send_line_notification()` from existing `notifier_line.py` for HTTP posting. Build new message format with summary text + web link.

### Timing
- Notify only when scheduled job generates a new summary
- Manual refresh does not trigger notifications

## Tech Stack (no additions)

- TwitterAPI.io for tweet fetching (existing `twitter_fetcher.py`)
- Claude API for summarization (existing `summarizer.py`)
- APScheduler for periodic jobs (existing `scheduler.py`)
- Discord/LINE notifiers (existing send functions)
- SQLAlchemy models + Alembic migrations
- Next.js pages with Tailwind CSS
