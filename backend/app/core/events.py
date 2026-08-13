"""In-memory event bus for WebSocket progress updates."""

import asyncio
from collections import defaultdict
from typing import Any


_subscribers: dict[str, set[asyncio.Queue]] = defaultdict(set)


async def subscribe(case_id: str):
    queue: asyncio.Queue = asyncio.Queue()

    _subscribers[case_id].add(queue)

    try:
        while True:
            yield await queue.get()
    finally:
        _subscribers[case_id].discard(queue)


async def publish(
    case_id: str,
    event: dict[str, Any],
) -> None:

    for queue in list(
        _subscribers.get(case_id, set())
    ):
        await queue.put(event)