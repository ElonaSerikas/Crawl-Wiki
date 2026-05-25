"""Tests for ``crawler.bfs_queue``."""

import hashlib
import sqlite3
from pathlib import Path

import pytest

from crawler.bfs_queue import BloomFilter, BFSQueue


# ===========================================================================
# BloomFilter unit tests
# ===========================================================================


class TestBloomFilter:
    def test_add_and_contains(self) -> None:
        bf = BloomFilter(size=1024, num_hashes=3)
        bf.add("https://example.com")
        assert "https://example.com" in bf

    def test_not_contains(self) -> None:
        bf = BloomFilter(size=1024, num_hashes=3)
        bf.add("https://example.com")
        assert "https://not-added.com" not in bf

    def test_multiple_items(self) -> None:
        bf = BloomFilter(size=4096, num_hashes=5)
        urls = [f"https://example.com/page{i}" for i in range(100)]
        for u in urls:
            bf.add(u)
        for u in urls:
            assert u in bf

    def test_empty_filter(self) -> None:
        bf = BloomFilter(size=1024, num_hashes=3)
        assert "anything" not in bf

    def test_false_positive_possible_but_rare(self) -> None:
        """Bloom Filter may have false positives — this just verifies the
        structure does not immediately return True for every lookup."""
        bf = BloomFilter(size=256, num_hashes=2)
        bf.add("item-0")
        count = sum(1 for i in range(1, 200) if f"item-{i}" in bf)
        assert count < 30, f"Too many false positives ({count}) for size=256"

    def test_invalid_size(self) -> None:
        with pytest.raises(ValueError, match="size"):
            BloomFilter(size=0)

    def test_invalid_num_hashes(self) -> None:
        with pytest.raises(ValueError, match="num_hashes"):
            BloomFilter(num_hashes=0)


# ===========================================================================
# BFSQueue tests – isolated tmp_path per function
# ===========================================================================


@pytest.fixture
def queue(tmp_path: Path) -> BFSQueue:
    db = tmp_path / "crawl_output" / "crawl_queue.db"
    return BFSQueue(str(db))


class TestBFSQueue:
    """Basic push / pop / lifecycle."""

    def test_push_and_pop(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", title="A", source="seed", depth=0)
        item = queue.pop()
        assert item is not None
        assert item["url"] == "https://a.example"
        assert item["title"] == "A"
        assert item["source"] == "seed"
        assert item["depth"] == 0
        assert item["status"] == "fetching"

    def test_pop_empty(self, queue: BFSQueue) -> None:
        assert queue.pop() is None

    def test_pop_returns_copy(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        item = queue.pop()
        assert item is not None
        # A second pop should not return the same url (it's now fetching)
        assert queue.pop() is None

    def test_duplicate_push_returns_false(self, queue: BFSQueue) -> None:
        assert queue.push("https://a.example", depth=0) is True
        assert queue.push("https://a.example", depth=0) is False

    def test_duplicate_push_does_not_add_second_row(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        queue.push("https://a.example", depth=1)  # duplicate, different depth
        stats = queue.stats()
        assert stats["total"] == 1  # only one row

    # ------------------------------------------------------------------
    # Priority ordering
    # ------------------------------------------------------------------

    def test_priority_lower_depth_first(self, queue: BFSQueue) -> None:
        queue.push("https://depth2", depth=2)
        queue.push("https://depth0", depth=0)
        queue.push("https://depth1", depth=1)

        assert queue.pop()["url"] == "https://depth0"
        assert queue.pop()["url"] == "https://depth1"
        assert queue.pop()["url"] == "https://depth2"

    def test_priority_same_depth_fifo(self, queue: BFSQueue) -> None:
        queue.push("https://first", depth=0)
        queue.push("https://second", depth=0)
        queue.push("https://third", depth=0)

        assert queue.pop()["url"] == "https://first"
        assert queue.pop()["url"] == "https://second"
        assert queue.pop()["url"] == "https://third"

    # ------------------------------------------------------------------
    # Visited set
    # ------------------------------------------------------------------

    def test_is_visited_after_push(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        assert queue.is_visited("https://a.example") is True

    def test_is_visited_false_for_unvisited(self, queue: BFSQueue) -> None:
        assert queue.is_visited("https://never-added.example") is False

    def test_is_visited_empty_queue(self, queue: BFSQueue) -> None:
        assert queue.is_visited("anything") is False

    # ------------------------------------------------------------------
    # Mark done / failed
    # ------------------------------------------------------------------

    def test_mark_done(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        queue.pop()  # status -> fetching
        queue.mark_done("https://a.example")

        stats = queue.stats()
        assert stats["done"] == 1
        assert stats["fetching"] == 0

    def test_mark_failed(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        queue.pop()  # status -> fetching
        queue.mark_failed("https://a.example")

        stats = queue.stats()
        assert stats["failed"] == 1
        assert stats["fetching"] == 0

    def test_mark_done_on_nonexistent_is_noop(self, queue: BFSQueue) -> None:
        queue.mark_done("https://never-pushed.example")
        assert queue.stats()["done"] == 0

    # ------------------------------------------------------------------
    # pending_count
    # ------------------------------------------------------------------

    def test_pending_count(self, queue: BFSQueue) -> None:
        assert queue.pending_count() == 0
        queue.push("https://a.example", depth=0)
        assert queue.pending_count() == 1
        queue.pop()  # status -> fetching
        assert queue.pending_count() == 0

    def test_pending_count_after_mark_failed(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        queue.pop()
        queue.mark_failed("https://a.example")
        assert queue.pending_count() == 0

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------

    def test_stats_keys(self, queue: BFSQueue) -> None:
        s = queue.stats()
        assert set(s.keys()) == {
            "total",
            "pending",
            "fetching",
            "done",
            "failed",
            "visited",
        }

    def test_stats_values_all_zero_when_empty(self, queue: BFSQueue) -> None:
        s = queue.stats()
        assert all(v == 0 for v in s.values())

    def test_stats_tracking(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        queue.push("https://b.example", depth=1)
        assert queue.stats()["total"] == 2
        assert queue.stats()["pending"] == 2

        queue.pop()
        s = queue.stats()
        assert s["pending"] == 1
        assert s["fetching"] == 1

    def test_stats_visited_count(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        queue.push("https://b.example", depth=0)
        queue.push("https://a.example", depth=1)  # duplicate, ignored
        assert queue.stats()["visited"] == 2

    # ------------------------------------------------------------------
    # Persistence across instances
    # ------------------------------------------------------------------

    def test_persistence(self, tmp_path: Path) -> None:
        db = tmp_path / "crawl_output" / "crawl_queue.db"

        # First session: push a few urls
        q1 = BFSQueue(str(db))
        q1.push("https://a.example", title="A", depth=0)
        q1.push("https://b.example", title="B", depth=1)
        q1.push("https://c.example", title="C", depth=2)

        # Pop one and mark it done
        popped = q1.pop()
        assert popped is not None
        q1.mark_done(popped["url"])

        # Pop another and mark it failed
        popped2 = q1.pop()
        assert popped2 is not None
        q1.mark_failed(popped2["url"])

        del q1  # force close

        # Second session: should see persisted data
        q2 = BFSQueue(str(db))
        assert q2.stats()["total"] == 3
        assert q2.stats()["done"] == 1
        assert q2.stats()["failed"] == 1
        assert q2.stats()["pending"] == 1
        assert q2.stats()["visited"] == 3

        # The remaining pending url should be depth 2 (https://c.example)
        remaining = q2.pop()
        assert remaining is not None
        assert remaining["url"] == "https://c.example"
        assert remaining["depth"] == 2

    def test_persistence_bloom_filter_reloaded(self, tmp_path: Path) -> None:
        """After restart, Bloom Filter should be re-populated from SQLite."""
        db = tmp_path / "crawl_output" / "crawl_queue.db"

        q1 = BFSQueue(str(db))
        q1.push("https://visited-before.example", depth=0)
        del q1

        q2 = BFSQueue(str(db))
        # is_visited should still work (Bloom replay + SQLite fallback)
        assert q2.is_visited("https://visited-before.example") is True
        assert q2.is_visited("https://not-visited.example") is False

    # ------------------------------------------------------------------
    # Edge cases
    # ------------------------------------------------------------------

    def test_empty_title_and_source(self, queue: BFSQueue) -> None:
        queue.push("https://a.example", depth=0)
        item = queue.pop()
        assert item is not None
        assert item["title"] == ""
        assert item["source"] == ""

    def test_large_depth(self, queue: BFSQueue) -> None:
        queue.push("https://deep.example", depth=9999)
        item = queue.pop()
        assert item is not None
        assert item["depth"] == 9999

    def test_special_characters_in_url(self, queue: BFSQueue) -> None:
        url = "https://en.wikipedia.org/wiki/El Ni\xf1o"
        queue.push(url, depth=0)
        assert queue.is_visited(url) is True
        item = queue.pop()
        assert item is not None
        assert item["url"] == url

    def test_non_ascii_title(self, queue: BFSQueue) -> None:
        queue.push(
            "https://zh.example/wiki/测试",
            title="测试页面",
            depth=0,
        )
        item = queue.pop()
        assert item is not None
        assert item["title"] == "测试页面"

    def test_multiple_sequential_pops(self, queue: BFSQueue) -> None:
        for i in range(10):
            queue.push(f"https://page{i}.example", depth=i)
        for i in range(10):
            item = queue.pop()
            assert item is not None
            assert item["depth"] == i
        assert queue.pop() is None

    def test_concurrent_safety(self, queue: BFSQueue) -> None:
        """Ensure single-threaded sequential usage is safe.
        (Internal lock should not deadlock.)"""
        queue.push("https://a.example", depth=0)
        queue.push("https://b.example", depth=0)
        queue.pop()
        queue.pop()
        queue.mark_done("https://a.example")
        queue.mark_failed("https://b.example")
        assert queue.stats()["done"] == 1
        assert queue.stats()["failed"] == 1
