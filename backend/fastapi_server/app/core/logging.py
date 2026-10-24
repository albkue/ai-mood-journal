"""
Structured logging: one JSON object per line on stdout (Coolify collects stdout).

Every record carries request_id and user_id when inside a request. Rules:
- Never log journal content, titles, passwords, tokens or request/response bodies.
- Log ids, counts, status codes and exception *types*; exception messages from ML or DB
  code may embed user text, so prefer `error_type=type(e).__name__` over `str(e)`.
"""
import json
import logging
import sys
import time
import traceback
from contextvars import ContextVar
from datetime import datetime, timezone

from app.core.request_id import request_id_var

user_id_var: ContextVar = ContextVar("user_id", default=None)

# Attributes every LogRecord has; anything else was passed via `extra=` and is emitted.
_STANDARD_ATTRS = set(vars(logging.makeLogRecord({}))) | {"message", "asctime", "taskName", "color_message"}

logger = logging.getLogger("app.access")


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {
            "ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
            "request_id": getattr(record, "request_id", None) or request_id_var.get(),
            "user_id": getattr(record, "user_id", None) or user_id_var.get(),
        }
        for key, value in vars(record).items():
            if key not in _STANDARD_ATTRS and key not in entry:
                entry[key] = value
        if record.exc_info and record.exc_info[1] is not None:
            entry["exc_type"] = record.exc_info[0].__name__
            entry["exc"] = _traceback_without_messages(record.exc_info[1])
        return json.dumps(entry, default=str)


def _traceback_without_messages(exc: BaseException, max_chain: int = 5) -> str:
    """Stack frames and exception types only. Messages are dropped because ML/DB errors
    can embed user text; record.getMessage() and extras are the place for safe context."""
    parts, seen = [], set()
    while exc is not None and id(exc) not in seen and len(parts) < max_chain:
        seen.add(id(exc))
        frames = "".join(traceback.format_tb(exc.__traceback__))
        parts.append(f"{type(exc).__name__} (message omitted)\n{frames}")
        exc = exc.__cause__ or exc.__context__
    return "\n-- caused by --\n".join(parts)


def setup_logging(level: str = "INFO") -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # uvicorn installs its own text handlers; route its errors through ours and drop its
    # access log, which AccessLogMiddleware replaces (with request_id/user_id, no query string).
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers = []
        logging.getLogger(name).propagate = True
    logging.getLogger("uvicorn.access").disabled = True


class AccessLogMiddleware:
    """One line per request: method, path (no query string), status, duration, ids."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        start = time.perf_counter()
        status = {"code": 500}

        async def capture_status(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
            await send(message)

        try:
            await self.app(scope, receive, capture_status)
        finally:
            state = scope.get("state", {})
            logger.info(
                "request",
                extra={
                    "method": scope["method"],
                    "path": scope["path"],
                    "status": status["code"],
                    "duration_ms": round((time.perf_counter() - start) * 1000, 1),
                    "request_id": state.get("request_id"),
                    "user_id": state.get("user_id"),
                },
            )
