"""SQLite-backed BFS URL queue with Bloom Filter for visited-set deduplication."""

import hashlib
import logging
import sqlite3
import struct
import threading
import time
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger("crawler.bfs_queue")


class BloomFilter:
    """Simple Bloom Filter using hashlib and struct for bit-array operations.

    Uses multiple hash algorithms (MD5, SHA-1, SHA-256) and ``struct.unpack``
    to derive *k* hash positions from their combined digest bytes.  Bit array
    is stored in a ``bytearray`` to avoid external dependencies.
    """

    def __init__(self, size: int = 2 ** 20, num_hashes: int = 5) -> None:
        if size < 1:
            raise ValueError("size must be >= 1")
        if num_hashes < 1:
            raise ValueError("num_hashes must be >= 1")
        self.size = size
        self.num_hashes = num_hashes
        self._bit_array = bytearray(size // 8 + 1)

    def _positions(self, item: str) -> list[int]:
        """Return ``num_hashes`` bit positions for *item*."""
        data = item.encode("utf-8")

        digests = b"".join(
            algo(data).digest()
            for algo in (hashlib.md5, hashlib.sha1, hashlib.sha256)
        )

        positions: list[int] = []
        # Use struct.unpack to convert every 4 bytes into an unsigned int.
        for i in range(0, len(digests) - 3, 4):
            if len(positions) >= self.num_hashes:
                break
            (val,) = struct.unpack("<I", digests[i : i + 4])
            positions.append(val % self.size)

        return positions

    def add(self, item: str) -> None:
        """Insert *item* into the Bloom Filter."""
        for pos in self._positions(item):
            byte_idx = pos // 8
            bit_idx = pos % 8
            self._bit_array[byte_idx] |= 1 << bit_idx

    def __contains__(self, item: str) -> bool:
        """Return ``True`` if *item* *may* have been added."""
        for pos in self._positions(item):
            byte_idx = pos // 8
            bit_idx = pos % 8
            if not (self._bit_array[byte_idx] & (1 << bit_idx)):
                return False
        return True


class BFSQueue:
    """Persistent BFS URL queue backed by SQLite.

    Table ``urls`` holds every enqueued URL with its crawl metadata.
    Table ``visited`` stores a SHA-256 hash of every URL ever seen for
    fast deduplication.

    The in-memory :class:`BloomFilter` acts as a first-pass visited check;
    false positives are resolved via the ``visited`` table.
    """

    def __init__(self, db_path: str = "crawl_output/crawl_queue.db") -> None:
        self.db_path = str(db_path)
        self._bloom = BloomFilter()
        self._lock = threading.Lock()
        self._init_db()

        # Pre-load the Bloom Filter from the persisted visited table so that
        # previously-crawled URLs are recognised even after a restart.
        self._replay_visited()

    # ------------------------------------------------------------------
    # internal helpers
    # ------------------------------------------------------------------

    def _init_db(self) -> None:
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS urls (
                    id          INTEGER PRIMARY KEY AUTOINCREMENT,
                    url         TEXT    NOT NULL UNIQUE,
                    title       TEXT,
                    source      TEXT,
                    depth       INTEGER DEFAULT 0,
                    status      TEXT    DEFAULT 'pending'
                                        CHECK(status IN ('pending','fetching','done','failed')),
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    fetched_at  TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS visited (
                    url_hash     TEXT PRIMARY KEY,
                    url          TEXT NOT NULL,
                    first_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE INDEX IF NOT EXISTS idx_urls_status_depth
                    ON urls(status, depth, created_at);

                CREATE INDEX IF NOT EXISTS idx_urls_url
                    ON urls(url);
            """)

    def _replay_visited(self) -> None:
        """Load all known URL hashes into the Bloom Filter on startup."""
        with self._conn() as conn:
            rows = conn.execute("SELECT url FROM visited").fetchall()
        for row in rows:
            self._bloom.add(row["url"])

    @contextmanager
    def _conn(self) -> Generator[sqlite3.Connection, None, None]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        try:
            yield conn
            conn.commit()
        except BaseException:
            conn.rollback()
            raise
        finally:
            conn.close()

    @staticmethod
    def _sha256(url: str) -> str:
        return hashlib.sha256(url.encode("utf-8")).hexdigest()

    # ------------------------------------------------------------------
    # public API
    # ------------------------------------------------------------------

    def push(
        self,
        url: str,
        title: str = "",
        source: str = "",
        depth: int = 0,
    ) -> bool:
        """Add *url* to the queue.

        Returns ``True`` if the URL was newly inserted, ``False`` if it
        was already present (duplicate).
        """
        url_hash = self._sha256(url)
        with self._lock:
            with self._conn() as conn:
                try:
                    conn.execute(
                        """
                        INSERT INTO urls (url, title, source, depth, status)
                        VALUES (?, ?, ?, ?, 'pending')
                        """,
                        (url, title, source, depth),
                    )
                except sqlite3.IntegrityError:
                    logger.debug("URL already in queue: %s", url)
                    return False

                conn.execute(
                    "INSERT OR IGNORE INTO visited (url_hash, url) VALUES (?, ?)",
                    (url_hash, url),
                )
                self._bloom.add(url)
                return True

    def pop(self) -> Optional[dict[str, Any]]:
        """Return the highest-priority pending URL (lowest depth, then oldest).

        The URL's status is atomically changed to ``fetching`` so that
        concurrent consumers do not receive the same item.
        Returns ``None`` when the queue is empty.
        """
        with self._lock:
            with self._conn() as conn:
                row = conn.execute(
                    """
                    SELECT * FROM urls
                    WHERE status = 'pending'
                    ORDER BY depth ASC, created_at ASC
                    LIMIT 1
                    """,
                ).fetchone()
                if row is None:
                    return None
                conn.execute(
                    "UPDATE urls SET status = 'fetching' WHERE id = ?",
                    (row["id"],),
                )
                # Re-fetch after UPDATE to return authoritative values (status
                # changed to "fetching", etc.) rather than a stale snapshot.
                updated = conn.execute(
                    "SELECT * FROM urls WHERE id = ?", (row["id"],)
                ).fetchone()
                return dict(updated) if updated else dict(row)

    def mark_done(self, url: str) -> None:
        """Mark *url* as successfully fetched."""
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE urls
                SET status = 'done', fetched_at = CURRENT_TIMESTAMP
                WHERE url = ?
                """,
                (url,),
            )

    def mark_failed(self, url: str) -> None:
        """Mark *url* as failed."""
        with self._conn() as conn:
            conn.execute(
                """
                UPDATE urls
                SET status = 'failed', fetched_at = CURRENT_TIMESTAMP
                WHERE url = ?
                """,
                (url,),
            )

    def is_visited(self, url: str) -> bool:
        """Check whether *url* has ever been enqueued.

        Fast-path: Bloom Filter (may produce false positives).
        Slow-path: authoritative ``visited`` table in SQLite.
        """
        if url not in self._bloom:
            return False
        url_hash = self._sha256(url)
        with self._conn() as conn:
            row = conn.execute(
                "SELECT 1 FROM visited WHERE url_hash = ?", (url_hash,)
            ).fetchone()
            return row is not None

    def pending_count(self) -> int:
        """Number of URLs with status ``pending``."""
        with self._conn() as conn:
            (count,) = conn.execute(
                "SELECT COUNT(*) FROM urls WHERE status = 'pending'"
            ).fetchone()
            return count

    def stats(self) -> dict[str, int]:
        """Return a snapshot of queue statistics."""
        with self._conn() as conn:
            total = conn.execute("SELECT COUNT(*) FROM urls").fetchone()[0]
            pending = conn.execute(
                "SELECT COUNT(*) FROM urls WHERE status = 'pending'"
            ).fetchone()[0]
            fetching = conn.execute(
                "SELECT COUNT(*) FROM urls WHERE status = 'fetching'"
            ).fetchone()[0]
            done = conn.execute(
                "SELECT COUNT(*) FROM urls WHERE status = 'done'"
            ).fetchone()[0]
            failed = conn.execute(
                "SELECT COUNT(*) FROM urls WHERE status = 'failed'"
            ).fetchone()[0]
            visited = conn.execute("SELECT COUNT(*) FROM visited").fetchone()[0]

        return {
            "total": total,
            "pending": pending,
            "fetching": fetching,
            "done": done,
            "failed": failed,
            "visited": visited,
        }
