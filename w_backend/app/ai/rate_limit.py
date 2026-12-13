"""Simple in-process rate limiter for the AI endpoint."""

from __future__ import annotations

import threading
import time
from collections import deque


class RateLimiter:
    def __init__(self, max_calls: int, period_seconds: float = 60.0) -> None:
        self.max_calls = max_calls
        self.period_seconds = period_seconds
        self._events: deque[float] = deque()
        self._lock = threading.Lock()

    def allow(self) -> bool:
        now = time.monotonic()
        with self._lock:
            while self._events and now - self._events[0] > self.period_seconds:
                self._events.popleft()
            if len(self._events) >= self.max_calls:
                return False
            self._events.append(now)
            return True
