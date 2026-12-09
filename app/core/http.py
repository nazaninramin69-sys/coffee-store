"""Request correlation and conservative HTTP security defaults."""
import logging
from time import perf_counter
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("coffee_store.http")


async def validation_error(request: Request, exc: RequestValidationError):
    # Pydantic error input/ctx/msg can echo passwords, OTPs, and other private data.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": list(error.get("loc", ())), "type": error.get("type", "validation_error"), "msg": "Invalid value"}
        for error in exc.errors()
    ]})


def install_http_controls(app, settings):
    app.add_exception_handler(RequestValidationError, validation_error)

    @app.middleware("http")
    async def request_controls(request: Request, call_next):
        request_id = uuid4().hex
        request.state.request_id = request_id
        start = perf_counter()
        error_type = None
        try:
            response = await call_next(request)
        except Exception as exc:
            error_type = type(exc).__name__
            response = JSONResponse(status_code=500, content={
                "detail": "Internal server error", "request_id": request_id})
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"
        if settings.is_production and request.url.scheme == "https":
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        route = getattr(request.scope.get("route"), "path", "unmatched")
        logger.log(logging.ERROR if response.status_code >= 500 else logging.INFO,
                   "request completed", extra={"request_id": request_id, "method": request.method,
                    "route": route, "status_code": response.status_code,
                    "duration_ms": round((perf_counter() - start) * 1000, 2), "error_type": error_type})
        return response
