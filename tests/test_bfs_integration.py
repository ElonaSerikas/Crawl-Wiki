"""Tests for BFS queue integration + async rate limiter."""
from crawler.rate_limiter import RateLimiter
from crawler.orchestrator import Orchestrator
from crawler.bfs_queue import BFSQueue
from crawler.config import CrawlConfig
from pathlib import Path
import pytest


class TestRateLimiter:
    """Async rate limiter tests."""

    def test_init(self):
        rl = RateLimiter()
        assert rl.default_rate == 10.0

    def test_custom_rate(self):
        rl = RateLimiter(default_rate=5.0, default_bucket=3)
        assert rl.default_rate == 5.0
        assert rl.default_bucket == 3

    @pytest.mark.asyncio
    async def test_acquire_returns_float(self):
        rl = RateLimiter(default_rate=100.0)
        delay = await rl.acquire("test_source")
        assert isinstance(delay, float)
        assert delay >= 0

    @pytest.mark.asyncio
    async def test_per_source_isolation(self):
        rl = RateLimiter(default_rate=100.0)
        d1 = await rl.acquire("source_a")
        d2 = await rl.acquire("source_b")
        assert d1 >= 0
        assert d2 >= 0

    @pytest.mark.asyncio
    async def test_reset(self):
        rl = RateLimiter(default_rate=10.0)
        await rl.acquire("test")
        rl.reset("test")
        d = await rl.acquire("test")
        assert d >= 0


class TestBFSQueueAdvanced:
    """Advanced BFS queue scenarios."""

    def test_multiple_sources(self, tmp_path):
        q = BFSQueue(str(tmp_path / "multi.db"))
        q.push("https://a.com/1", "A1", "src_a", 0)
        q.push("https://b.com/1", "B1", "src_b", 0)
        assert q.pending_count() == 2
        assert q.pop() is not None
        assert q.pop() is not None

    def test_depth_priority(self, tmp_path):
        q = BFSQueue(str(tmp_path / "depth.db"))
        q.push("https://x.com/deep", "Deep", "t", 5)
        q.push("https://x.com/shallow", "Shallow", "t", 0)
        p = q.pop()
        assert p["depth"] == 0

    def test_duplicate_url(self, tmp_path):
        q = BFSQueue(str(tmp_path / "dedup.db"))
        assert q.push("https://x.com/1", "P1", "t", 0) is True
        assert q.push("https://x.com/1", "P1", "t", 0) is False

    def test_persistence(self, tmp_path):
        db = str(tmp_path / "persist.db")
        q1 = BFSQueue(db)
        q1.push("https://x.com/1", "P1", "t", 0)
        del q1
        q2 = BFSQueue(db)
        assert q2.is_visited("https://x.com/1") is True
