"""
Error contract for every non-2xx response:

    {"detail": str, "code": str, "request_id": str | None, "errors": [{"field", "message"}]}

`detail` stays a human-readable string (the Flutter app reads it). `code` is a stable
snake_case identifier clients can branch on. Services raise AppError subclasses; routers
do not translate exceptions.
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.core.request_id import HEADER as REQUEST_ID_HEADER

logger = logging.getLogger(__name__)

STATUS_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "rate_limited",
    500: "internal_error",
    503: "service_unavailable",
}


class AppError(Exception):
    status_code = 500
    code = "internal_error"
    detail = "Internal server error"

    def __init__(self, detail: str = None):
        if detail is not None:
            self.detail = detail
        super().__init__(self.detail)


class BadRequest(AppError):
    status_code, code = 400, "bad_request"


class EntryNotFound(AppError):
    status_code, code, detail = 404, "entry_not_found", "Entry not found"


class EmailTaken(AppError):
    status_code, code, detail = 409, "email_taken", "Email already registered"


class UsernameTaken(AppError):
    status_code, code, detail = 409, "username_taken", "Username already taken"


class InvalidCredentials(AppError):
    status_code, code, detail = 401, "invalid_credentials", "Incorrect username or password"


class InvalidToken(AppError):
    status_code, code, detail = 401, "invalid_token", "Invalid refresh token"


class AnalysisNotFailed(AppError):
    status_code, code, detail = 400, "analysis_not_failed", "Entry is not in failed state"


class MLUnavailable(AppError):
    status_code, code, detail = 503, "ml_unavailable", "ML inference service unavailable"


def error_response(request: Request, status_code: int, code: str, detail: str,
                   errors: list = None, headers: dict = None) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    headers = dict(headers or {})
    if request_id:
        # Unhandled-error responses are built outside RequestIdMiddleware, so set it here too.
        headers[REQUEST_ID_HEADER] = request_id
    return JSONResponse(
        status_code=status_code,
        content={
            "detail": detail,
            "code": code,
            "request_id": request_id,
            "errors": errors or [],
        },
        headers=headers,
    )


async def _app_error(request: Request, exc: AppError):
    return error_response(request, exc.status_code, exc.code, exc.detail)


async def _http_error(request: Request, exc: StarletteHTTPException):
    code = STATUS_CODES.get(exc.status_code, "error")
    return error_response(request, exc.status_code, code, str(exc.detail), headers=getattr(exc, "headers", None))


async def _validation_error(request: Request, exc: RequestValidationError):
    # Field paths only; never echo submitted values (they may be journal text or passwords).
    errors = [
        {"field": ".".join(str(p) for p in e["loc"] if p != "body"), "message": e["msg"]}
        for e in exc.errors()
    ]
    return error_response(request, 422, "validation_error", "Request validation failed", errors)


async def _unhandled_error(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return error_response(request, 500, "internal_error", "Internal server error")


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(StarletteHTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(Exception, _unhandled_error)
