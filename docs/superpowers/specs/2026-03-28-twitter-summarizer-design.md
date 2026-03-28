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
| view_count | Integer | |
| tweeted_at | DateTime | Original tweet timestamp |
| fetched_at | DateTime | When we fetched it |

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

## Backend

### Scheduled Job (APScheduler, every 6 hours)

1. Query TwitterAccount where is_active=true
2. For each account:
   a. Fetch tweets from TwitterAPI.io (1-2 pages)
   b. Skip tweets already in DB (by tweet_id), save new ones
   c. If no new tweets, skip
   d. Collect un-summarized tweets since last summary
   e. Send to Claude API for summarization
   f. Save TwitterSummary record
   g. Send Discord/LINE notification with summary text and web link

### API Endpoints

| Method | Path | Auth | Description |
|--------|------|------|-------------|
| GET | `/api/twitter/accounts` | Public | List monitored accounts |
| POST | `/api/twitter/accounts` | Admin | Add account (body: `{username}`) |
| DELETE | `/api/twitter/accounts/{id}` | Admin | Remove account |
| GET | `/api/twitter/summaries` | Public | List summaries (pagination, account filter) |
| GET | `/api/twitter/summaries/{id}` | Public | Summary detail with source tweets |
| POST | `/api/twitter/summaries/refresh` | Admin | Manually trigger fetch & summarize |

### Admin Authentication

- Environment variable `TWITTER_ADMIN_TOKEN` holds the shared secret
- Admin endpoints require `Authorization: Bearer <token>` header
- GET endpoints have no authentication

## Frontend

### Pages

**`/twitter` (Main page)**
- List of monitored accounts with display name and last summary time
- Latest summary card for each account
- "Update now" button (calls refresh endpoint, admin only)
- Mobile-first responsive design

**`/twitter/[username]` (Account detail page)**
- Summary history in reverse chronological order
- Each summary expandable to show source tweets

**Admin mode**
- "Admin" button in header opens token input dialog
- Token stored in localStorage
- After auth: account add form and delete buttons become visible

### Navigation
- Add "Twitter" link to existing app header/nav

## Notifications

### Discord
Reuse existing `notifier_discord.py`. Send Embed with:
- Title: `@username のツイート要約`
- Body: Summary text
- Footer: Period, tweet count
- Link to web page

### LINE
Reuse existing `notifier_line.py`. Send summary text + web link.

### Timing
- Notify only when scheduled job generates a new summary
- Manual refresh does not trigger notifications

## Tech Stack (no additions)

- TwitterAPI.io for tweet fetching (existing `twitter_fetcher.py`)
- Claude API for summarization (existing `summarizer.py`)
- APScheduler for periodic jobs (existing `scheduler.py`)
- Discord/LINE notifiers (existing)
- SQLAlchemy models + Alembic migrations
- Next.js pages with Tailwind CSS
