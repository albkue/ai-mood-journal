"""
Request IDs: every request gets one, exposed as the X-Request-ID response header, in the
error envelope, and (Phase 2.4) in log lines via `request_id_var`.

A client-supplied X-Request-ID is reused only if it is short and log-safe; anything else
is replaced, so the header can't be used to inject text into logs.
"""
import re
import uuid
from contextvars import ContextVar

HEADER = "X-Request-ID"
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")

request_id_var: ContextVar = ContextVar("request_id", default=None)


class RequestIdMiddleware:
    """Pure ASGI middleware (no BaseHTTPMiddleware) so the contextvar reaches handlers."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)

        incoming = dict(scope["headers"]).get(HEADER.lower().encode(), b"").decode("latin-1")
        request_id = incoming if _SAFE_ID.match(incoming) else uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        token = request_id_var.set(request_id)

        async def send_with_header(message):
            if message["type"] == "http.response.start":
                headers = [(k, v) for k, v in message.get("headers", []) if k.lower() != HEADER.lower().encode()]
                headers.append((HEADER.lower().encode(), request_id.encode()))
                message["headers"] = headers
            await send(message)

        try:
            await self.app(scope, receive, send_with_header)
        finally:
            request_id_var.reset(token)
