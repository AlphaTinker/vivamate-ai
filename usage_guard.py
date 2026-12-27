"""Thread-safe usage limits for the public demo."""
import os
import time
import threading
from collections import deque
from datetime import datetime, timezone
from contextlib import contextmanager
from fastapi import HTTPException

_lock = threading.Lock()
_recent = deque()
_day = None
_used = 0
_active = 0


def limit(name, default):
    try:
        return max(0, int(os.getenv(name, str(default))))
    except ValueError:
        raise HTTPException(503, "Invalid demo quota configuration.") from None


@contextmanager
def api_slot():
    global _day, _used, _active

    if os.getenv("PUBLIC_DEMO", "0") != "1":
        yield
        return

    with _lock:
        today = datetime.now(timezone.utc).date()
        now = time.monotonic()

        if _day != today:
            _day = today
            _used = 0

        while _recent and now - _recent[0] >= 60:
            _recent.popleft()

        if _used >= limit("API_DAILY_LIMIT", 200):
            raise HTTPException(
                429, "Daily AI demo quota reached. Try offline practice."
            )

        if len(_recent) >= limit("API_MINUTE_LIMIT", 15):
            raise HTTPException(
                429, "AI demo is busy. Please wait a minute."
            )

        if _active >= limit("API_CONCURRENT_LIMIT", 3):
            raise HTTPException(
                429, "Too many active requests. Please retry shortly."
            )

        _used += 1
        _active += 1
        _recent.append(now)

    try:
        yield
    finally:
        with _lock:
            _active -= 1
