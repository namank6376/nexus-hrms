import time
import uuid
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.cache import rate_limiter
from app.core.config import settings
from app.core.logging import logger


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach request_id, structured access logging, security headers, and rate limits."""

    async def dispatch(self, request: Request, call_next) -> Response:
        request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:16]}"
        request.state.request_id = request_id
        client_ip = request.client.host if request.client else "unknown"
        request.state.client_ip = client_ip

        path = request.url.path
        if not path.endswith("/health"):
            is_auth_route = "/auth/" in path
            limit = (
                settings.RATE_LIMIT_AUTH_PER_MINUTE
                if is_auth_route
                else settings.RATE_LIMIT_API_PER_MINUTE
            )
            bucket_key = f"{'auth' if is_auth_route else 'api'}:{client_ip}"
            if not rate_limiter.is_allowed(bucket_key, limit=limit, window_seconds=60):
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "RATE_LIMIT_EXCEEDED",
                            "message": "Too many requests. Please slow down.",
                            "request_id": request_id,
                            "details": {},
                        }
                    },
                    headers={"X-Request-ID": request_id},
                )

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Cache-Control"] = "no-store"

        logger.info(
            "%s %s -> %s (%sms)",
            request.method,
            path,
            response.status_code,
            duration_ms,
            extra={
                "request_id": request_id,
                "method": request.method,
                "path": path,
                "status_code": response.status_code,
            },
        )
        return response
