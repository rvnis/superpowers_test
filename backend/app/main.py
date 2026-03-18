from fastapi import FastAPI

app = FastAPI(title="TDNET Summarizer API")


@app.get("/api/health")
def health_check():
    return {"status": "ok"}
