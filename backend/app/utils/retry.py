"""Exponential-backoff retry helper for external calls."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from typing import TypeVar

T = TypeVar("T")


async def retry_async(
    operation: Callable[[], Awaitable[T]],
    *,
    attempts: int = 3,
    base_delay: float = 0.8,
    max_delay: float = 20.0,
    retry_if: Callable[[Exception], bool],
    on_retry: Callable[[int, Exception, float], None] | None = None,
) -> T:
    """Retry an async operation with exponential backoff and small jitter.

    ``attempts`` is the total number of tries (the first try plus retries).
    ``asyncio.CancelledError`` is never swallowed.
    """
    total = max(1, attempts)
    last_error: Exception | None = None
    for attempt in range(1, total + 1):
        try:
            return await operation()
        except Exception as exc:  # noqa: BLE001 - predicate decides what is retryable
            last_error = exc
            if attempt >= total or not retry_if(exc):
                raise
            delay = min(max_delay, base_delay * (2 ** (attempt - 1)))
            delay *= random.uniform(0.85, 1.15)
            if on_retry:
                on_retry(attempt, exc, delay)
            await asyncio.sleep(delay)
    assert last_error is not None
    raise last_error
