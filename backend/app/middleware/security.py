"""Security headers and sliding-window API rate limiting middleware."""
from __future__ import annotations

import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

from app.config import settings


def _parse_rate(rate_str: str) -> Tuple[int, int]:
    """Parse '<limit>/<unit>' such as '60/minute' into (limit, window_seconds)."""
    try:
        count_s, unit = rate_str.strip().lower().split("/")
        count = int(count_s)
        window = {"second": 1, "minute": 60, "hour": 3600}.get(unit.rstrip("s"), 60)
        return count, window
    except Exception:
        return 120, 60


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach defensive HTTP security headers on every response."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(self), microphone=(), geolocation=()")
        if settings.APP_ENV == "production":
            response.headers.setdefault("Strict-Transport-Security", "max-age=63072000; includeSubDomains; preload")
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Sliding-window rate limiter protecting auth and generation endpoints from abuse."""

    def __init__(self, app):
        super().__init__(app)
        self._buckets: Dict[str, Deque[float]] = defaultdict(deque)
        self.default_limit, self.default_window = _parse_rate(settings.RATE_LIMIT_DEFAULT)
        self.auth_limit, self.auth_window = _parse_rate(settings.RATE_LIMIT_AUTH)
        self.gen_limit, self.gen_window = _parse_rate(settings.RATE_LIMIT_GENERATION)

    async def dispatch(self, request: Request, call_next) -> Response:
        if settings.APP_ENV == "test" or request.method == "OPTIONS":
            return await call_next(request)

        path = request.url.path
        if path in ("/api/health", "/api/ready", "/"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        if path.startswith("/api/auth"):
            bucket_name, limit, window = "auth", self.auth_limit, self.auth_window
        elif path.startswith("/api/generation") and request.method == "POST":
            bucket_name, limit, window = "generation", self.gen_limit, self.gen_window
        else:
            bucket_name, limit, window = "default", self.default_limit, self.default_window

        key = f"{bucket_name}:{client_ip}"
        now = time.monotonic()
        q = self._buckets[key]
        while q and (now - q[0]) > window:
            q.popleft()

        if len(q) >= limit:
            retry_after = max(1, int(window - (now - q[0])))
            return JSONResponse(
                status_code=429,
                content={
                    "error": "RATE_LIMIT_EXCEEDED",
                    "detail": f"Too many requests. Please retry in {retry_after} seconds.",
                },
                headers={"Retry-After": str(retry_after)},
            )

        q.append(now)
        return await call_next(request)
