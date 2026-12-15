import threading
import time
from collections import deque
from typing import Deque, Dict, Optional

from app.core.config import settings

try:
    import redis  # type: ignore
except ImportError:  # pragma: no cover
    redis = None


class CacheBackend:
    """Thread-safe cache & token revocation store using Redis with in-memory fallback."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._memory: Dict[str, tuple[str, float]] = {}
        self._redis = None
        if redis is not None and settings.REDIS_URL:
            try:
                client = redis.Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=1)
                client.ping()
                self._redis = client
            except Exception:
                self._redis = None

    def set(self, key: str, value: str, ttl_seconds: int) -> None:
        if self._redis is not None:
            try:
                self._redis.setex(key, ttl_seconds, value)
                return
            except Exception:
                pass
        with self._lock:
            self._memory[key] = (value, time.monotonic() + ttl_seconds)

    def get(self, key: str) -> Optional[str]:
        if self._redis is not None:
            try:
                return self._redis.get(key)
            except Exception:
                pass
        with self._lock:
            item = self._memory.get(key)
            if not item:
                return None
            value, expires_at = item
            if time.monotonic() > expires_at:
                self._memory.pop(key, None)
                return None
            return value

    def delete(self, key: str) -> None:
        if self._redis is not None:
            try:
                self._redis.delete(key)
                return
            except Exception:
                pass
        with self._lock:
            self._memory.pop(key, None)


class SlidingWindowRateLimiter:
    """Sliding-window rate limiter protecting authentication and API endpoints."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._buckets: Dict[str, Deque[float]] = {}

    def is_allowed(self, key: str, limit: int, window_seconds: int = 60) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._buckets.setdefault(key, deque())
            while bucket and bucket[0] < cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()


cache_backend = CacheBackend()
rate_limiter = SlidingWindowRateLimiter()
