import time
from collections import defaultdict
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import get_settings
from app.core.db import engine
from app.core.errors import error_response, register_error_handlers
from app.core.logging import AccessLogMiddleware, setup_logging
from app.core.request_id import RequestIdMiddleware
from app.analysis import router as ml
from app.auth import router as auth
from app.journal import router as journal
from app.insights import router as insights

# Schema is managed by Alembic: `alembic upgrade head` (see docs/SETUP.md)

setup_logging(get_settings().log_level)

app = FastAPI(
    title="AI Mood Journal API",
    description="Backend API for AI-powered mood tracking application",
    version="1.0.0",
    openapi_url="/api/v1/openapi.json"
)

register_error_handlers(app)

# --- CORS Configuration (CORS_ORIGINS env, comma-separated) ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    expose_headers=["X-Request-ID"],
)


# --- Rate Limiting Middleware ---
class RateLimitMiddleware(BaseHTTPMiddleware):
    """In-memory sliding-window rate limiter with a separate bucket per limit.

    ponytail: per-process memory; with several workers each has its own counts. Move to
    Traefik middleware or a shared store if that matters (Phase 6). Behind a proxy,
    request.client is the real client only when uvicorn trusts the proxy
    (FORWARDED_ALLOW_IPS); otherwise every user shares the proxy's bucket.
    """

    MAX_TRACKED_KEYS = 10_000

    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)  # (ip, bucket) -> [timestamps]
        # Stricter limits for auth endpoints, each counted on its own
        self.auth_limits = {"/api/v1/auth/login": 5, "/api/v1/auth/register": 3}

    async def dispatch(self, request: Request, call_next):
        path = request.url.path
        if path in ("/health", "/ready"):
            return await call_next(request)

        client_ip = self._client_ip(request)
        now = time.time()

        bucket = path if path in self.auth_limits else "*"
        max_req = self.auth_limits.get(path, self.max_requests)
        key = (client_ip, bucket)

        recent = [t for t in self.requests[key] if now - t < self.window_seconds]
        if len(recent) >= max_req:
            self.requests[key] = recent
            return error_response(request, status.HTTP_429_TOO_MANY_REQUESTS, "rate_limited",
                                  "Too many requests. Please try again later.")
        recent.append(now)
        self.requests[key] = recent

        if len(self.requests) > self.MAX_TRACKED_KEYS:
            self._evict_idle(now)

        return await call_next(request)

    @staticmethod
    def _client_ip(request: Request) -> str:
        if get_settings().trust_proxy_headers:
            xff = request.headers.get("x-forwarded-for")
            if xff:
                first = xff.split(",")[0].strip()
                if first:
                    return first
        return request.client.host if request.client else "unknown"

    def _evict_idle(self, now: float):
        for key in [k for k, ts in self.requests.items() if not ts or now - ts[-1] >= self.window_seconds]:
            del self.requests[key]


app.add_middleware(RateLimitMiddleware, max_requests=60, window_seconds=60)


# --- Input Sanitization Middleware ---
class InputSanitizationMiddleware(BaseHTTPMiddleware):
    """Strip HTML tags and validate request body size."""
    
    MAX_BODY_SIZE = 100_000  # 100KB max request body
    
    async def dispatch(self, request: Request, call_next):
        # Check content length
        content_length = request.headers.get("content-length")
        if content_length and int(content_length) > self.MAX_BODY_SIZE:
            return error_response(request, status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, "payload_too_large",
                                  "Request body too large")
        
        response = await call_next(request)
        return response


app.add_middleware(InputSanitizationMiddleware)
app.add_middleware(AccessLogMiddleware)  # inside RequestId so the id is set; outside the limiter so 429s are logged
# Added last = outermost: every response, including 429/413, carries X-Request-ID
app.add_middleware(RequestIdMiddleware)

# Include routers with API versioning
API_V1_PREFIX = "/api/v1"

app.include_router(auth.router, prefix=API_V1_PREFIX)
app.include_router(journal.router, prefix=API_V1_PREFIX)
app.include_router(ml.router, prefix=API_V1_PREFIX)
app.include_router(insights.router, prefix=API_V1_PREFIX)
app.include_router(insights.legacy_ml, prefix=API_V1_PREFIX)
app.include_router(insights.legacy_journal, prefix=API_V1_PREFIX)

@app.get("/")
async def root():
    return {"message": "Welcome to AI Mood Journal API", "version": "v1", "docs": "/docs"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}


@app.get("/ready")
async def readiness_check(request: Request):
    """Readiness probe for Coolify/Traefik: verifies Postgres connectivity."""
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return error_response(
            request,
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "service_unavailable",
            "Database unavailable",
        )
    return {"status": "ready"}
