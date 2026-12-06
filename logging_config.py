from datetime import datetime
import json
import logging
import traceback

from loguru import logger

DEV_TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%S.%f%z"


def _extract_extra(extra: dict) -> dict:
    """Flatten Loguru's `extra` dict while preserving bound context fields."""
    if not extra:
        return {}
    nested = extra.get("extra")
    if isinstance(nested, dict):
        merged = {k: v for k, v in extra.items() if k != "extra"}
        merged.update(nested)
        return merged
    return dict(extra)


def _format_loguru_exception(exc) -> str | None:
    if not exc:
        return None
    return "".join(traceback.format_exception(exc.type, exc.value, exc.traceback)).rstrip()


class InterceptHandler(logging.Handler):
    def __init__(self, dev: bool = False):
        super().__init__()
        self.dev = dev

    def emit(self, record: logging.LogRecord) -> None:
        if self.dev:
            timestamp = (
                datetime.fromtimestamp(record.created)
                .astimezone()
                .strftime(DEV_TIMESTAMP_FORMAT)
            )
            log_line = (
                f"{timestamp} - {record.levelname} - {record.name} - {record.getMessage()}"
            )
            if record.exc_info:
                log_line = f"{log_line}\n{logging.Formatter().formatException(record.exc_info)}"
            print(log_line, flush=True)
            return

        log_entry = {
            "timestamp": record.created,
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            log_entry["exception"] = logging.Formatter().formatException(record.exc_info)

        if hasattr(record, "extra") and record.extra:
            log_entry.update(record.extra)

        print(json.dumps(log_entry), flush=True)


def dev_app_sink(message) -> None:
    record = message.record
    extra_fields = _extract_extra(record["extra"])
    extra_text = (
        ""
        if not extra_fields
        else " " + " ".join(f"{k}={v}" for k, v in extra_fields.items())
    )
    timestamp = record["time"].strftime(DEV_TIMESTAMP_FORMAT)
    log_line = (
        f"{timestamp} - {record['level'].name} - {record['name']} - {record['message']}{extra_text}"
    )
    exc_text = _format_loguru_exception(record["exception"])
    if exc_text:
        log_line = f"{log_line}\n{exc_text}"
    print(log_line, flush=True)


def app_log_sink(message) -> None:
    record = message.record
    log_entry = {
        "timestamp": record["time"].timestamp(),
        "level": record["level"].name,
        "logger": record["name"],
        "message": record["message"],
    }
    exc_text = _format_loguru_exception(record["exception"])
    if exc_text:
        log_entry["exception"] = exc_text
    extra_fields = _extract_extra(record["extra"])
    if extra_fields:
        log_entry.update(extra_fields)
    print(json.dumps(log_entry), flush=True)


def configure_logging(env: str = "development") -> None:
    logger.remove()
    is_prod = env == "production"
    logger.add(app_log_sink if is_prod else dev_app_sink)

    for name in ["uvicorn", "uvicorn.error"]:
        logger_instance = logging.getLogger(name)
        logger_instance.handlers.clear()
        logger_instance.addHandler(InterceptHandler(dev=not is_prod))
        logger_instance.setLevel(logging.INFO)
        logger_instance.propagate = False
