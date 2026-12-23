"""Lightweight thread-safe in-memory rate limiter for auth endpoints."""

from collections import defaultdict, deque
import threading
import time


_LOCK = threading.Lock()
_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def is_rate_limited(key: str, max_requests: int = 15, window_seconds: int = 300) -> bool:
    """Return True if key exceeded max_requests within the trailing window_seconds."""
    now = time.monotonic()
    cutoff = now - window_seconds
    with _LOCK:
        if len(_BUCKETS) > 1000:
            stale = [k for k, d in _BUCKETS.items() if not d or d[-1] < cutoff]
            for k in stale:
                del _BUCKETS[k]
        dq = _BUCKETS[key]
        while dq and dq[0] < cutoff:
            dq.popleft()
        if len(dq) >= max_requests:
            return True
        dq.append(now)
        return False


def clear_rate_limits() -> None:
    """Reset in-memory rate limit buckets (used in tests)."""
    with _LOCK:
        _BUCKETS.clear()
