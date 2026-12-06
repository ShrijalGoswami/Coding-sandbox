"""Per-session execution limits (single API instance, in memory)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Iterator
from contextlib import contextmanager

from ..errors import ApiError


class ExecutionLimiter:
    def __init__(self, per_minute: int) -> None:
        self.per_minute = per_minute
        self._lock = threading.Lock()
        self._history: dict[str, deque[float]] = defaultdict(deque)
        self._in_flight: set[str] = set()

    @contextmanager
    def slot(self, session_id: str) -> Iterator[None]:
        now = time.monotonic()
        with self._lock:
            if session_id in self._in_flight:
                raise ApiError(429, "run_in_progress", "Wait for the current run to finish.")
            history = self._history[session_id]
            while history and now - history[0] > 60:
                history.popleft()
            if len(history) >= self.per_minute:
                raise ApiError(429, "rate_limited", "Too many runs in the last minute. Try again shortly.")
            history.append(now)
            self._in_flight.add(session_id)
        try:
            yield
        finally:
            with self._lock:
                self._in_flight.discard(session_id)
