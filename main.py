from fastapi import FastAPI
import uvicorn
import os
import time
from loguru import logger
from logging_config import configure_logging
from utils.helper import make_api_call

ENV = os.getenv("ENV", "development")
configure_logging(ENV)


app = FastAPI()


@app.middleware("http")
async def log_request_latency(request, call_next):
    start = time.monotonic()
    response = await call_next(request)
    latency_ms = round((time.monotonic() - start) * 1000, 3)

    logger.info(
        "HTTP request completed",
        extra={
            "method": request.method,
            "path": request.url.path,
            "query": request.url.query,
            "status_code": response.status_code,
            "latency_ms": latency_ms,
        },
    )

    return response


@app.get("/")
async def root():
    logger.info("Root endpoint accessed")
    return {"message": "Hello World"}


@app.get("/items/{item_id}")
async def read_item(item_id: int, q: str = None):
    logger.info(
        f"Item endpoint accessed",
        extra={"item_id": item_id, "query": q, "idk": "random_string"},
    )
    return {"item_id": item_id, "q": q}


@app.get("/health")
async def health():
    logger.info("Health check endpoint accessed")
    # make api call to github.com
    r = make_api_call("https://api.github.com")
    return {"status": "ok"}


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        workers=1,
        access_log=False,
    )
