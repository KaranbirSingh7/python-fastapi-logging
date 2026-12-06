import asyncio
import json
import logging
import re
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient
import httpx
from loguru import logger

from logging_config import InterceptHandler, configure_logging
from main import app
from utils.helper import make_api_call

DEV_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{6}[+-]\d{4}")


def test_root_endpoint_and_dev_logging(capsys):
    configure_logging("development")
    client = TestClient(app)

    response = client.get("/")

    assert response.status_code == 200
    assert response.json() == {"message": "Hello World"}

    lines = [line for line in capsys.readouterr().out.splitlines() if line]
    assert len(lines) == 2
    for line in lines:
        assert DEV_TIMESTAMP_RE.match(line), f"Unexpected timestamp format: {line}"
    assert " - INFO - main - Root endpoint accessed" in lines[0]
    assert "HTTP request completed method=GET path=/ status_code=200" in lines[1]
    assert "query=" not in lines[1]


def test_read_item_with_and_without_query(capsys):
    configure_logging("development")
    client = TestClient(app)

    res_no_query = client.get("/items/7")
    assert res_no_query.status_code == 200
    assert res_no_query.json() == {"item_id": 7, "q": None}

    res_with_query = client.get("/items/7?q=hello")
    assert res_with_query.status_code == 200
    assert res_with_query.json() == {"item_id": 7, "q": "hello"}

    out = capsys.readouterr().out
    assert "Item endpoint accessed item_id=7\n" in out
    assert "Item endpoint accessed item_id=7 query=hello" in out


def test_health_endpoint_ok():
    configure_logging("development")
    client = TestClient(app)

    with patch("main.make_api_call", new=AsyncMock(return_value={"current_user_url": "..."})):
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_health_endpoint_degraded_on_upstream_failure():
    configure_logging("development")
    client = TestClient(app)

    with patch("main.make_api_call", new=AsyncMock(return_value=None)):
        response = client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"status": "degraded"}


def test_make_api_call_success_and_timeout_passed(capsys):
    configure_logging("development")

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"ok": True}
    mock_response.raise_for_status = MagicMock()

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(return_value=mock_response)
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("utils.helper.httpx.AsyncClient", return_value=mock_client) as client_cls:
        result = asyncio.run(make_api_call("https://example.com", timeout=2.5))

    assert result == {"ok": True}
    client_cls.assert_called_once_with(timeout=2.5)
    out = capsys.readouterr().out
    assert " - INFO - utils.helper - API call successful url=https://example.com status_code=200" in out


def test_make_api_call_http_error_returns_none(capsys):
    configure_logging("development")

    mock_client = AsyncMock()
    mock_client.get = AsyncMock(side_effect=httpx.ConnectTimeout("timed out"))
    mock_client.__aenter__ = AsyncMock(return_value=mock_client)
    mock_client.__aexit__ = AsyncMock(return_value=False)

    with patch("utils.helper.httpx.AsyncClient", return_value=mock_client):
        result = asyncio.run(make_api_call("https://example.com"))

    assert result is None
    out = capsys.readouterr().out
    assert " - ERROR - utils.helper - API call failed url=https://example.com error=timed out" in out


def test_intercept_handler_matches_dev_timestamp_format(capsys):
    handler = InterceptHandler(dev=True)
    record = logging.LogRecord(
        name="uvicorn.error",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Started server process",
        args=(),
        exc_info=None,
    )

    handler.emit(record)

    line = capsys.readouterr().out.strip()
    assert DEV_TIMESTAMP_RE.match(line), f"Unexpected timestamp format: {line}"
    assert " - INFO - uvicorn.error - Started server process" in line


def test_production_json_logging_and_bind_with_extra(capsys):
    configure_logging("production")

    logger.bind(request_id="req-123").info("Bound log", extra={"user": "alice"})

    line = capsys.readouterr().out.strip()
    payload = json.loads(line)
    assert payload["level"] == "INFO"
    assert payload["message"] == "Bound log"
    assert payload["request_id"] == "req-123"
    assert payload["user"] == "alice"
    assert isinstance(payload["timestamp"], float)


def test_middleware_logs_500_on_unhandled_exception(capsys):
    configure_logging("development")

    @app.get("/_test_boom")
    async def _boom():
        raise RuntimeError("boom")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/_test_boom")

    assert response.status_code == 500
    out = capsys.readouterr().out
    assert "HTTP request completed method=GET path=/_test_boom status_code=500" in out
