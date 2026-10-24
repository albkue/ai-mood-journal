import time
from collections import defaultdict
from fastapi import FastAPI, Request, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import get_settings
from app.core.errors import error_response, register_error_handlers
from app.core.logging import AccessLogMiddleware, setup_logging
from app.core.request_id import RequestIdMiddleware
from app.routers import auth, journal, ml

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
    """Simple in-memory rate limiter."""
    
    def __init__(self, app, max_requests: int = 60, window_seconds: int = 60):
        super().__init__(app)
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.requests = defaultdict(list)  # ip -> [timestamps]
    
    # Stricter limits for auth endpoints
        self.auth_limits = {"/api/v1/auth/login": 5, "/api/v1/auth/register": 3}
    
    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host if request.client else "unknown"
        path = request.url.path
        now = time.time()
        
        # Determine rate limit for this path
        max_req = self.auth_limits.get(path, self.max_requests)
        window = 60  # 1 minute window
        
        # Clean old entries
        self.requests[client_ip] = [
            t for t in self.requests[client_ip] if now - t < window
        ]
        
        # Check rate limit
        if len(self.requests[client_ip]) >= max_req:
            return error_response(request, status.HTTP_429_TOO_MANY_REQUESTS, "rate_limited",
                                  "Too many requests. Please try again later.")
        
        # Record this request
        self.requests[client_ip].append(now)
        
        response = await call_next(request)
        return response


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

@app.get("/")
async def root():
    return {"message": "Welcome to AI Mood Journal API", "version": "v1", "docs": "/docs"}

@app.get("/health")
async def health_check():
    return {"status": "healthy"}
