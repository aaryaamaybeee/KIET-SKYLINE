"""Tiny in-memory sliding-window rate limiter (per key). Good enough for a single-process demo deployment."""
import time
from collections import defaultdict, deque

from fastapi import HTTPException

_hits: dict[str, deque] = defaultdict(deque)


def check(key: str, limit: int, window: int = 60) -> None:
    now = time.time()
    q = _hits[key]
    while q and now - q[0] > window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, f"Too many requests. Please wait {window} seconds and try again.")
    q.append(now)


def reset() -> None:
    _hits.clear()
