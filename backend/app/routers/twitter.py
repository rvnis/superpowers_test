"""Twitter account monitoring and summary endpoints."""

import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.database import get_db
from app.models import TwitterAccount, TwitterSummary, TwitterSummaryTweet
from app.schemas import (
    TwitterAccountCreateRequest,
    TwitterAccountResponse,
    TwitterSummaryDetailResponse,
    TwitterSummaryListResponse,
    TwitterTweetResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/twitter", tags=["twitter"])

ADMIN_TOKEN = settings.twitter_admin_token


def require_admin(authorization: str = Header(None)):
    """Dependency that checks Bearer token for admin endpoints."""
    if not ADMIN_TOKEN:
        raise HTTPException(status_code=500, detail="TWITTER_ADMIN_TOKENが設定されていません")
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="認証が必要です")
    token = authorization.removeprefix("Bearer ").strip()
    if token != ADMIN_TOKEN:
        raise HTTPException(status_code=403, detail="トークンが無効です")


# --- Account endpoints ---

@router.get("/accounts", response_model=list[TwitterAccountResponse])
def list_accounts(db: Session = Depends(get_db)):
    """List all active monitored accounts."""
    return db.query(TwitterAccount).filter(TwitterAccount.is_active == True).all()


@router.post("/accounts", response_model=TwitterAccountResponse)
def add_account(
    body: TwitterAccountCreateRequest,
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    """Add a new account to monitor."""
    existing = db.query(TwitterAccount).filter(
        TwitterAccount.username == body.username
    ).first()
    if existing:
        if not existing.is_active:
            existing.is_active = True
            db.commit()
            db.refresh(existing)
            return existing
        raise HTTPException(status_code=409, detail="このアカウントは既に登録されています")

    account = TwitterAccount(username=body.username, display_name=body.username)
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


@router.delete("/accounts/{account_id}")
def delete_account(
    account_id: int,
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    """Soft-delete an account (set is_active=False)."""
    account = db.get(TwitterAccount, account_id)
    if not account:
        raise HTTPException(status_code=404, detail="アカウントが見つかりません")
    account.is_active = False
    db.commit()
    return {"ok": True}


# --- Summary endpoints ---

@router.get("/summaries", response_model=TwitterSummaryListResponse)
def list_summaries(
    account_id: int | None = Query(None),
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """List summaries with optional account filter and pagination."""
    base_query = db.query(TwitterSummary)
    if account_id:
        base_query = base_query.filter(TwitterSummary.account_id == account_id)

    total = base_query.count()
    items = (
        base_query.options(joinedload(TwitterSummary.account))
        .order_by(TwitterSummary.created_at.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )
    return TwitterSummaryListResponse(items=items, total=total)


@router.get("/summaries/{summary_id}", response_model=TwitterSummaryDetailResponse)
def get_summary(summary_id: int, db: Session = Depends(get_db)):
    """Get a summary with its source tweets."""
    summary = (
        db.query(TwitterSummary)
        .options(
            joinedload(TwitterSummary.account),
            joinedload(TwitterSummary.summary_tweets).joinedload(TwitterSummaryTweet.tweet),
        )
        .filter(TwitterSummary.id == summary_id)
        .first()
    )
    if not summary:
        raise HTTPException(status_code=404, detail="要約が見つかりません")

    tweets = [link.tweet for link in summary.summary_tweets]
    return TwitterSummaryDetailResponse(
        id=summary.id,
        account=summary.account,
        period_start=summary.period_start,
        period_end=summary.period_end,
        tweet_count=summary.tweet_count,
        summary_text=summary.summary_text,
        created_at=summary.created_at,
        tweets=tweets,
    )


@router.post("/summaries/refresh")
async def refresh_summaries(
    account_id: int | None = Query(None),
    db: Session = Depends(get_db),
    _admin: None = Depends(require_admin),
):
    """Manually trigger fetch & summarize for one or all accounts."""
    from app.scheduler import twitter_fetch_summarize_job

    result = await twitter_fetch_summarize_job(
        db=db, account_id=account_id, notify=False
    )
    return result
