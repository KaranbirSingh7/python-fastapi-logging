import os
import time

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from loguru import logger
import uvicorn

from logging_config import configure_logging
from utils.helper import make_api_call

ENV = os.getenv("ENV", "development")
configure_logging(ENV)

app = FastAPI()


@app.middleware("http")
async def log_request_latency(request: Request, call_next):
    start = time.monotonic()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        latency_ms = round((time.monotonic() - start) * 1000, 3)
        extra = {
            "method": request.method,
            "path": request.url.path,
            "status_code": status_code,
            "latency_ms": latency_ms,
        }
        if request.url.query:
            extra["query"] = request.url.query

        logger.info("HTTP request completed", extra=extra)


@app.get("/")
async def root():
    logger.info("Root endpoint accessed")
    return {"message": "Hello World"}


@app.get("/items/{item_id}")
async def read_item(item_id: int, q: str | None = None):
    extra: dict[str, int | str] = {"item_id": item_id}
    if q is not None:
        extra["query"] = q
    logger.info("Item endpoint accessed", extra=extra)
    return {"item_id": item_id, "q": q}


@app.get("/health")
async def health():
    logger.info("Health check endpoint accessed")
    data = await make_api_call("https://api.github.com")
    if data is None:
        return JSONResponse(status_code=503, content={"status": "degraded"})
    return {"status": "ok"}


if __name__ == "__main__":
    is_dev = ENV != "production"
    host = os.getenv("HOST", "127.0.0.1" if is_dev else "0.0.0.0")
    port = int(os.getenv("PORT", "8000"))
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        reload=is_dev,
        workers=1,
        access_log=False,
        log_config=None,
    )
