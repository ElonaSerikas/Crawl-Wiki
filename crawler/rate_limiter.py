"""Per-source rate limiter using token bucket algorithm (async, per-source locks)."""
import asyncio
import time
import logging

logger = logging.getLogger("crawler.rate_limiter")


class RateLimiter:
    """Token bucket rate limiter, isolated per source (async, per-source locks)."""

    def __init__(self, default_rate: float = 10.0, default_bucket: int = 5):
        if default_rate <= 0:
            raise ValueError("rate must be > 0")
        self.default_rate = default_rate
        self.default_bucket = default_bucket
        self._buckets: dict[str, _Bucket] = {}
        self._locks: dict[str, asyncio.Lock] = {}

    def _get_lock(self, source: str) -> asyncio.Lock:
        if source not in self._locks:
            self._locks[source] = asyncio.Lock()
        return self._locks[source]

    async def acquire(self, source: str, rate: float = 0) -> float:
        """Acquire one token for *source*. Awaits if none available."""
        actual_rate = rate if rate > 0 else self.default_rate
        lock = self._get_lock(source)

        async with lock:
            if source not in self._buckets:
                self._buckets[source] = _Bucket(actual_rate, self.default_bucket)
            bucket = self._buckets[source]
            bucket.maybe_refill()

            if bucket.tokens >= 1.0:
                bucket.tokens -= 1.0
                return 0.0

            wait = (1.0 - bucket.tokens) / bucket.rate
            bucket.tokens = 0.0
            bucket.last_refill = time.time()

        # Sleep outside lock so other sources are not blocked
        if wait > 0:
            logger.debug("Rate limited %s: waiting %.2fs", source, wait)
            await asyncio.sleep(wait)

        return wait

    def reset(self, source: str) -> None:
        """Reset the rate bucket for *source* (fills to capacity)."""
        if source in self._buckets:
            bucket = self._buckets[source]
            bucket.tokens = float(bucket.bucket_size)
            bucket.last_refill = time.time()


class _Bucket:
    """Internal token bucket state."""

    def __init__(self, rate: float, bucket_size: int):
        self.rate = rate
        self.bucket_size = bucket_size
        self.tokens = float(bucket_size)
        self.last_refill = time.time()

    def maybe_refill(self) -> None:
        now = time.time()
        elapsed = now - self.last_refill
        new_tokens = elapsed * self.rate
        if new_tokens > 0:
            self.tokens = min(float(self.bucket_size), self.tokens + new_tokens)
            self.last_refill = now
