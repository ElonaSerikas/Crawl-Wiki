# Phase 2: BFS Queue + Search Strategy + Multi-Source

**Goal:** Enable true multi-source BFS crawling with link discovery, search strategies, and new source engines.

**Architecture:** BFS queue (SQLite + Bloom Filter) → SearchStrategy (per-source) → Source engines → Orchestrator integration.

**Scope:** BFS queue module, search strategy interface, Baidu Baike engine, relevance filter module.

---

## Independent Work Streams

### Stream A: BFS Queue Module (`crawler/bfs_queue.py`)
- SQLite-backed URL queue with depth tracking
- Bloom Filter visited set (via `pybloom-live` or custom murmur-based)
- Priority: lower depth = higher priority
- Persistent across restarts

### Stream B: Search Strategy Module (`crawler/search_strategy.py`)
- `SearchStrategy` abstract base class
- `MediaWikiSearchStrategy` (existing logic extracted from engine)
- `BaiduSearchStrategy` (HTML parse search results)

### Stream C: Baidu Baike Engine (`crawler/sources/engines/baidu.py`)
- Non-MediaWiki HTML parser
- Baidu-specific CSS selectors
- Respects Baidu's rate limits

### Stream D: Relevance Filter (`crawler/relevance_filter.py`)
- 22+ configurable parameters
- Keyword matching (exact/fuzzy/regex)
- Content length, category blacklist, infobox field count
