from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.routers import disclosures, stocks, watchlist, stats, twitter, segments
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
app.include_router(twitter.router)
app.include_router(segments.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
