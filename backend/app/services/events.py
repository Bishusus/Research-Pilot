"""In-process publish/subscribe broker for live progress events."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any


class EventBroker:
    """Fans progress events out to connected SSE clients.

    The database event log is the source of truth for reconnection. This broker
    only wakes up live subscribers; a missed wake-up is recovered by the SSE
    endpoint reading persisted events after the client's Last-Event-ID.
    """

    def __init__(self) -> None:
        self._subscribers: dict[str, set[asyncio.Queue[tuple[int, dict[str, Any]]]]] = defaultdict(set)

    def subscribe(self, research_id: str) -> asyncio.Queue[tuple[int, dict[str, Any]]]:
        queue: asyncio.Queue[tuple[int, dict[str, Any]]] = asyncio.Queue(maxsize=500)
        self._subscribers[research_id].add(queue)
        return queue

    def unsubscribe(self, research_id: str, queue: asyncio.Queue[tuple[int, dict[str, Any]]]) -> None:
        subscribers = self._subscribers.get(research_id)
        if not subscribers:
            return
        subscribers.discard(queue)
        if not subscribers:
            self._subscribers.pop(research_id, None)

    async def publish(self, research_id: str, event_id: int, payload: dict[str, Any]) -> None:
        for queue in list(self._subscribers.get(research_id, set())):
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait((event_id, payload))
            except asyncio.QueueFull:
                # A slow subscriber loses messages here; it can reconnect and
                # replay them from the persisted event log.
                continue

    def subscriber_count(self, research_id: str) -> int:
        return len(self._subscribers.get(research_id, set()))
