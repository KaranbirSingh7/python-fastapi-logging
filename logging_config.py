from loguru import logger
import sys
import json
import logging
import re
import time


class InterceptHandler(logging.Handler):
    def __init__(self, dev: bool = False):
        super().__init__()
        self.dev = dev

    def emit(self, record: logging.LogRecord) -> None:
        if self.dev:
            timestamp = time.strftime(
                "%Y-%m-%dT%H:%M:%S", time.localtime(record.created)
            )
            log_line = f"{timestamp}.{int(record.msecs):03d} - {record.levelname} - {record.name} - {record.getMessage()}"
            print(log_line)
            return

        log_entry = {
            "timestamp": record.created,
            "level": record.levelname,
            "logger": record.name,
        }

        if record.name == "uvicorn.access":
            message = record.getMessage()
            access_pattern = (
                r'(\d+\.\d+\.\d+\.\d+):(\d+) - "(\w+) ([^"]+) HTTP/([\d.]+)" (\d+)'
            )
            match = re.match(access_pattern, message)
            if match:
                client_ip, port, method, path, http_version, status_code = (
                    match.groups()
                )
                log_entry.update(
                    {
                        "client_ip": client_ip,
                        "client_port": int(port),
                        "method": method,
                        "path": path,
                        "http_version": http_version,
                        "status_code": int(status_code),
                    }
                )
            else:
                log_entry["message"] = message
        else:
            log_entry["message"] = record.getMessage()

        if hasattr(record, "extra") and record.extra:
            log_entry.update(record.extra)

        print(json.dumps(log_entry))


def dev_app_sink(message):
    record = message.record
    extra = record["extra"]
    extra_fields = {}
    if extra:
        if "extra" in extra and isinstance(extra["extra"], dict):
            extra_fields = extra["extra"]
        else:
            extra_fields = extra

    extra_text = (
        ""
        if not extra_fields
        else " " + " ".join(f"{k}={v}" for k, v in extra_fields.items())
    )
    timestamp = record["time"].strftime("%Y-%m-%dT%H:%M:%S.%f%z")
    print(
        f"{timestamp} - {record['level'].name} - app - {record['message']}{extra_text}"
    )


def app_log_sink(message):
    record = message.record
    log_entry = {
        "timestamp": record["time"].timestamp(),
        "level": record["level"].name,
        "logger": "app",
        "message": record["message"],
    }
    if record["extra"]:
        if "extra" in record["extra"] and isinstance(record["extra"]["extra"], dict):
            log_entry.update(record["extra"]["extra"])
        else:
            log_entry.update(record["extra"])
    print(json.dumps(log_entry))


def configure_logging(env: str = "development"):
    logger.remove()

    if env == "production":
        logger.add(app_log_sink)

        for name in ["uvicorn", "uvicorn.error"]:
            logger_instance = logging.getLogger(name)
            logger_instance.handlers.clear()
            logger_instance.addHandler(InterceptHandler())
            logger_instance.setLevel(logging.INFO)
            logger_instance.propagate = False
    else:
        logger.add(dev_app_sink)

        for name in ["uvicorn", "uvicorn.error"]:
            logger_instance = logging.getLogger(name)
            logger_instance.handlers.clear()
            logger_instance.addHandler(InterceptHandler(dev=True))
            logger_instance.setLevel(logging.INFO)
            logger_instance.propagate = False
