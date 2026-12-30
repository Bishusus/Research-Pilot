"""Security helpers: CORS parsing and a small in-process rate limiter.

The prototype has no user accounts. Rate limiting is intentionally simple and
in-process: it protects expensive research endpoints from accidental floods.
For multi-worker production deployments, replace it with a shared Redis-backed
limiter.
"""

from __future__ import annotations

import time
from collections import defaultdict, deque

from fastapi import Request

from app.core.errors import RateLimitError


class SlidingWindowRateLimiter:
    """Per-client sliding-window limiter for expensive endpoints."""

    def __init__(self, limit: int, window_seconds: float = 60.0) -> None:
        self.limit = max(1, limit)
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str) -> None:
        now = time.monotonic()
        hits = self._hits[key]
        cutoff = now - self.window_seconds
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= self.limit:
            retry_after = max(1, int(self.window_seconds - (now - hits[0])))
            raise RateLimitError(
                f"Too many requests. Try again in {retry_after} seconds.",
                details={"retry_after": retry_after},
            )
        hits.append(now)

    def reset(self) -> None:
        self._hits.clear()


def client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def sanitize_text(value: str, max_length: int = 4000) -> str:
    """Collapse whitespace and bound user-controlled text before persistence."""
    cleaned = " ".join(value.replace("\x00", " ").split())
    return cleaned[:max_length].strip()
