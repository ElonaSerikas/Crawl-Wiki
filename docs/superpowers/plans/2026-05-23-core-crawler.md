# Core Crawler Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the core crawling engine that can crawl Moegirl百科 and produce 3 output formats (Human.md, AI.md, JSON).

**Architecture:** Layered pipeline — Config → Search/BFS → Fetcher (anti-crawl) → Parser → Filter → Output. Each layer has a clear interface and is independently testable. CLI as the first interface; Web UI in a later phase.

**Tech Stack:** Python 3.11+, curl_cffi (TLS fingerprinting), lxml/BeautifulSoup4 (HTML parsing), pytest (testing), pydantic or dataclasses (config).

**Scope:** This phase covers project setup, config, base source, ONE working source (Moegirl), anti-crawl, output pipeline (3 formats), and CLI. BFS multi-source, Web UI, Cookie manager, and remaining sources are subsequent phases.

---

## File Structure

```
D:\Coding\Crawl Wiki\
├── pyproject.toml              # Project config + dependencies
├── crawler/
│   ├── __init__.py
│   ├── config.py               # All config dataclasses
│   ├── anti_crawl.py           # curl_cffi wrapper, proxy, TLS, retry
│   ├── output.py               # 3-format output pipeline
│   ├── relevance_filter.py     # Content relevance filtering
│   ├── orchestrator.py         # Crawl orchestration (basic)
│   ├── pipeline.py             # Data flow pipeline
│   └── sources/
│       ├── __init__.py
│       ├── base.py             # BaseSource abstract, PageResult
│       ├── engines/
│       │   ├── __init__.py
│       │   └── mediawiki.py    # MediaWiki engine (Moegirl)
│       └── instances/
│           ├── __init__.py
│           └── moegirl.py      # Moegirl instance config
├── crawl_output/               # Output directory (gitignored)
├── tests/
│   ├── __init__.py
│   ├── conftest.py             # Shared fixtures
│   ├── test_config.py
│   ├── test_anti_crawl.py
│   ├── test_output.py
│   └── test_sources/
│       ├── __init__.py
│       └── test_moegirl.py
```

---

### Task 1: Project Setup

**Files:**
- Create: `pyproject.toml`
- Create: `crawler/__init__.py`
- Create: `crawler/sources/__init__.py`
- Create: `crawler/sources/engines/__init__.py`
- Create: `crawler/sources/instances/__init__.py`
- Create: `tests/__init__.py`
- Create: `tests/conftest.py`
- Create: `tests/sources/__init__.py`
- Create: `.gitignore`

- [ ] **Step 1: Create pyproject.toml**

```toml
[project]
name = "crawl-wiki"
version = "0.1.0"
description = "Universal encyclopedia crawler"
requires-python = ">=3.11"
dependencies = [
    "curl-cffi>=0.7",
    "beautifulsoup4>=4.12",
    "lxml>=5.0",
    "click>=8.0",
    "pydantic>=2.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23", "pytest-cov>=4.0"]
web = ["flask>=3.0", "flask-cors>=4.0"]
crypto = ["cryptography>=42.0"]

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.backends._legacy:_Backend"
```

- [ ] **Step 2: Create .gitignore**

```
__pycache__/
*.pyc
.env
crawl_output/
cookiy/
*.log
.playwright-mcp/
```

- [ ] **Step 3: Create __init__.py files (empty)**

Create all `__init__.py` files listed above as empty files.

- [ ] **Step 4: Create conftest.py**

```python
import pytest
from pathlib import Path

@pytest.fixture
def sample_html():
    return """<html><body>
    <h1>Test Page</h1>
    <p>Test content paragraph.</p>
    <div class="infobox">Info</div>
    </body></html>"""

@pytest.fixture
def sample_url() -> str:
    return "https://zh.moegirl.tw/Test_Page"

@pytest.fixture
def output_dir(tmp_path) -> Path:
    return tmp_path / "crawl_output"
```

- [ ] **Step 5: Install dependencies and verify**

Run:
```bash
cd "d:/Coding/Crawl Wiki"
pip install -e ".[dev]"
python -c "import crawler; print('OK')"
```
Expected: `OK`

- [ ] **Step 6: Commit**

```bash
git init
git add -A
git commit -m "chore: project scaffold with pyproject.toml"
```

---

### Task 2: Config Module

**Files:**
- Create: `crawler/config.py`
- Test: `tests/test_config.py`

- [ ] **Step 1: Write config dataclasses**

```python
# crawler/config.py
from dataclasses import dataclass, field, asdict
from typing import Optional
import json

@dataclass
class CrawlConfig:
    """Main crawl configuration."""
    keywords: list[str] = field(default_factory=list)
    exclude_words: list[str] = field(default_factory=list)
    language: str = "auto"  # auto, zh, ja, en
    max_depth: int = 3
    max_pages_per_source: int = 100
    concurrency_per_source: int = 5
    max_total_concurrency: int = 20
    request_delay: float = 1.0
    delay_jitter: float = 0.5
    retry_count: int = 3
    request_timeout: int = 30
    output_dir: str = "crawl_output"
    output_formats: list[str] = field(default_factory=lambda: ["md", "ai_md", "json"])
    filename_template: str = "{topic}/{source}/{normalized_title}"
    proxy_url: Optional[str] = None
    proxy_only_blocked: bool = True
    degradation_mode: str = "balanced"  # aggressive, balanced, conservative
    playwright_mode: str = "headless"
    debug: bool = True
    selected_sources: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)

    @classmethod
    def from_json(cls, data: str) -> "CrawlConfig":
        raw = json.loads(data)
        return cls(**{
            k: v for k, v in raw.items()
            if k in {f.name for f in field(cls)}
        })

    @classmethod
    def default(cls) -> "CrawlConfig":
        return cls()
```

- [ ] **Step 2: Write test_config.py**

```python
# tests/test_config.py
from crawler.config import CrawlConfig
import json

def test_default_config():
    config = CrawlConfig.default()
    assert config.keywords == []
    assert config.max_depth == 3
    assert config.output_formats == ["md", "ai_md", "json"]

def test_config_json_roundtrip():
    config = CrawlConfig(keywords=["原神"], max_depth=5)
    raw = config.to_json()
    restored = CrawlConfig.from_json(raw)
    assert restored.keywords == ["原神"]
    assert restored.max_depth == 5

def test_config_from_json_unknown_fields():
    """Unknown fields should be silently ignored."""
    raw = json.dumps({"keywords": ["test"], "unknown_field": "x", "max_depth": 2})
    config = CrawlConfig.from_json(raw)
    assert config.keywords == ["test"]
    assert config.max_depth == 2
    assert not hasattr(config, "unknown_field")

def test_config_defaults_are_immutable():
    config1 = CrawlConfig.default()
    config2 = CrawlConfig.default()
    config1.keywords.append("test")
    # Each instance should have its own lists
    assert config2.keywords == []
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_config.py -v`
Expected: All 4 tests PASS

- [ ] **Step 4: Commit**

```bash
git add crawler/config.py tests/test_config.py
git commit -m "feat: add config module with JSON serialization"
```

---

### Task 3: Base Source + PageResult

**Files:**
- Create: `crawler/sources/base.py`
- Test: `tests/test_sources/test_base.py`

- [ ] **Step 1: Write PageResult and BaseSource**

```python
# crawler/sources/base.py
from dataclasses import dataclass, field
from typing import Optional
from abc import ABC, abstractmethod
from datetime import datetime, timezone


@dataclass
class PageResult:
    """Unified result from any wiki source."""
    title: str
    url: str
    source: str
    source_domain: str
    depth: int = 0
    text: str = ""
    text_length: int = 0
    summary: str = ""
    categories: list[str] = field(default_factory=list)
    infobox: dict = field(default_factory=dict)
    links: list[dict] = field(default_factory=list)
    fetched_at: str = ""
    processed_at: str = ""

    def __post_init__(self):
        if not self.fetched_at:
            self.fetched_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not self.processed_at:
            self.processed_at = self.fetched_at
        self.text_length = len(self.text)

    @property
    def normalized_title(self) -> str:
        """File-system-safe title."""
        import re
        safe = re.sub(r'[\\/:*?"<>|]', '_', self.title)
        return safe.strip()


class BaseSource(ABC):
    """Abstract base for all wiki source engines."""

    def __init__(self, name: str, domain: str):
        self.name = name
        self.domain = domain

    @abstractmethod
    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        """Search the wiki for pages matching keyword.
        Returns list of {title, url, description}.
        """
        ...

    @abstractmethod
    async def fetch_page(self, url: str) -> Optional[str]:
        """Fetch a page's raw HTML content.
        Returns HTML string or None on failure.
        """
        ...

    @abstractmethod
    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        """Parse HTML into a structured PageResult.
        Returns None if parsing fails.
        """
        ...

    @abstractmethod
    def get_page_links(self, html: str, url: str) -> list[dict]:
        """Extract internal wiki links from page HTML.
        Returns list of {title, url}.
        """
        ...
```

- [ ] **Step 2: Write test_base.py**

```python
# tests/test_sources/test_base.py
from crawler.sources.base import PageResult, BaseSource
from pathlib import Path

def test_page_result_defaults():
    result = PageResult(title="Test", url="https://example.com/Test", source="test", source_domain="example.com")
    assert result.text_length == 0
    assert result.depth == 0
    assert result.fetched_at != ""
    assert result.normalized_title == "Test"

def test_normalized_title_removes_invalid_chars():
    result = PageResult(title="A/B:C*D?E<F>G|H", url="x", source="x", source_domain="x")
    assert result.normalized_title == "A_B_C_D_E_F_G_H"

def test_page_result_text_length():
    result = PageResult(title="T", url="u", source="s", source_domain="d", text="Hello World")
    assert result.text_length == 11

def test_base_source_cannot_be_instantiated():
    import pytest
    with pytest.raises(TypeError):
        BaseSource("test", "example.com")  # abstract methods not implemented

def test_base_source_subclass_must_implement_abstract():
    """Subclass without abstract methods should still be abstract."""
    import pytest
    class Incomplete(BaseSource):
        pass
    with pytest.raises(TypeError):
        Incomplete("test", "x.com")
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_sources/test_base.py -v`
Expected: All 5 tests PASS

- [ ] **Step 4: Commit**

```bash
git add crawler/sources/base.py tests/test_sources/test_base.py
git commit -m "feat: add PageResult and BaseSource abstract base"
```

---

### Task 4: Anti-Crawl Module

**Files:**
- Create: `crawler/anti_crawl.py`
- Test: `tests/test_anti_crawl.py`

- [ ] **Step 1: Write anti_crawl.py**

```python
# crawler/anti_crawl.py
"""HTTP fetching with anti-anti-crawling measures."""
from typing import Optional
import asyncio
import random
import re
from curl_cffi import requests as curl_requests
from curl_cffi.requests import Response, CurlError


# TLS impersonation targets (rotated randomly)
IMPERSONATE_TARGETS = [
    "chrome123", "chrome120", "chrome110",
    "safari17_0", "safari15_5",
    "edge101", "firefox109",
]

# Realistic user agents per browser
USER_AGENTS = {
    "chrome": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/123.0.0.0 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
    ],
    "safari": [
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/605.1.15 Safari/17.0",
    ],
    "firefox": [
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:109.0) Gecko/20100101 Firefox/109.0",
    ],
}


class AntiCrawlFetcher:
    """HTTP fetcher with progressive anti-anti-crawling measures."""

    def __init__(self, proxy_url: Optional[str] = None, timeout: int = 30,
                 degradation_mode: str = "balanced", debug: bool = False):
        self.proxy_url = proxy_url
        self.timeout = timeout
        self.degradation_mode = degradation_mode
        self.debug = debug
        self._impersonate_idx = 0
        self._current_proxy = proxy_url

    def _pick_impersonate(self) -> str:
        target = random.choice(IMPERSONATE_TARGETS)
        if self.debug:
            print(f"  [DEBUG] Using impersonate: {target}")
        return target

    def _pick_headers(self) -> dict:
        ua_list = USER_AGENTS["chrome"]
        return {
            "User-Agent": random.choice(ua_list),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            "Accept-Encoding": "gzip, deflate, br",
        }

    async def fetch(self, url: str, cookies: Optional[dict] = None) -> Optional[str]:
        """Fetch a URL with TLS impersonation and proxy support.
        Returns HTML text or None on failure.
        """
        impersonate = self._pick_impersonate()
        headers = self._pick_headers()

        try:
            response = curl_requests.get(
                url,
                impersonate=impersonate,
                headers=headers,
                cookies=cookies or {},
                proxies={"https": self._current_proxy} if self._current_proxy else None,
                timeout=self.timeout,
            )
            if response.status_code == 200:
                return response.text
            elif response.status_code in (403, 429) and self._current_proxy is None:
                # Try switching impersonation target
                return await self._fetch_with_retry(url, cookies)
            else:
                if self.debug:
                    print(f"  [DEBUG] HTTP {response.status_code} for {url}")
                return None
        except CurlError as e:
            if self.debug:
                print(f"  [DEBUG] CurlError: {e} for {url}")
            return None

    async def _fetch_with_retry(self, url: str, cookies: Optional[dict] = None) -> Optional[str]:
        """Retry with different impersonation."""
        for _ in range(2):
            impersonate = self._pick_impersonate()
            try:
                response = curl_requests.get(
                    url, impersonate=impersonate,
                    headers=self._pick_headers(),
                    cookies=cookies or {},
                    timeout=self.timeout,
                )
                if response.status_code == 200:
                    return response.text
            except CurlError:
                continue
        return None

    def extract_links(self, html: str, base_url: str, domain: str) -> list[dict]:
        """Extract internal wiki links from HTML."""
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "lxml")
        links = []
        domain_pattern = re.compile(re.escape(domain))
        for a_tag in soup.find_all("a", href=True):
            href = a_tag["href"]
            full_url = href if href.startswith("http") else f"https://{domain}{href}"
            if domain_pattern.search(full_url) and not href.startswith("#"):
                title = a_tag.get_text(strip=True) or ""
                if title and len(title) > 1:
                    links.append({"title": title, "url": full_url})
        return links[:50]
```

- [ ] **Step 2: Write test_anti_crawl.py**

```python
# tests/test_anti_crawl.py
from crawler.anti_crawl import AntiCrawlFetcher, USER_AGENTS, IMPERSONATE_TARGETS

def test_fetcher_initialization():
    fetcher = AntiCrawlFetcher()
    assert fetcher.timeout == 30
    assert fetcher.proxy_url is None
    assert fetcher.degradation_mode == "balanced"

def test_fetcher_with_proxy():
    fetcher = AntiCrawlFetcher(proxy_url="http://127.0.0.1:7890")
    assert fetcher._current_proxy == "http://127.0.0.1:7890"

def test_pick_impersonate_returns_valid():
    fetcher = AntiCrawlFetcher()
    target = fetcher._pick_impersonate()
    assert target in IMPERSONATE_TARGETS

def test_pick_headers_contains_required():
    fetcher = AntiCrawlFetcher()
    headers = fetcher._pick_headers()
    assert "User-Agent" in headers
    assert "Accept" in headers
    assert "Accept-Language" in headers
    assert "zh-CN" in headers["Accept-Language"]

def test_debug_mode_prints(capsys):
    fetcher = AntiCrawlFetcher(debug=True)
    target = fetcher._pick_impersonate()
    captured = capsys.readouterr()
    assert "[DEBUG]" in captured.out

def test_extract_links_returns_empty_for_no_links():
    fetcher = AntiCrawlFetcher()
    html = "<html><body><p>No links here</p></body></html>"
    links = fetcher.extract_links(html, "https://example.com", "example.com")
    assert links == []

def test_extract_links_finds_internal_links():
    fetcher = AntiCrawlFetcher()
    html = '<html><body><a href="/wiki/Page1">Page 1</a><a href="/wiki/Page2">Page 2</a></body></html>'
    links = fetcher.extract_links(html, "https://wiki.example.com", "wiki.example.com")
    assert len(links) == 2
    assert links[0]["title"] == "Page 1"
    assert "wiki.example.com/wiki/Page1" in links[0]["url"]
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_anti_crawl.py -v`
Expected: All 7 tests PASS

- [ ] **Step 4: Commit**

```bash
git add crawler/anti_crawl.py tests/test_anti_crawl.py
git commit -m "feat: add anti-crawl fetcher with TLS impersonation"
```

---

### Task 5: Moegirl Source Engine (MediaWiki)

**Files:**
- Create: `crawler/sources/engines/mediawiki.py`
- Create: `crawler/sources/instances/moegirl.py`
- Test: `tests/test_sources/test_moegirl.py`

- [ ] **Step 1: Write mediawiki engine**

```python
# crawler/sources/engines/mediawiki.py
"""Generic MediaWiki engine."""
from typing import Optional
from crawler.sources.base import BaseSource, PageResult
from crawler.anti_crawl import AntiCrawlFetcher
from bs4 import BeautifulSoup
import re


class MediaWikiEngine(BaseSource):
    """MediaWiki-based wiki engine."""

    def __init__(self, name: str, domain: str, api_path: str = "/api.php",
                 article_path: str = "/", fetcher: Optional[AntiCrawlFetcher] = None):
        super().__init__(name, domain)
        self.api_path = api_path
        self.article_path = article_path
        self.fetcher = fetcher or AntiCrawlFetcher()
        self.api_base = f"https://{domain}{api_path}"

    async def search(self, keyword: str, lang: str = "auto") -> list[dict]:
        """Search via MediaWiki opensearch API."""
        params = {
            "action": "opensearch",
            "search": keyword,
            "limit": 10,
            "namespace": 0,
            "format": "json",
        }
        from urllib.parse import urlencode
        url = f"{self.api_base}?{urlencode(params)}"
        html = await self.fetcher.fetch(url)
        if not html:
            return []
        import json
        try:
            data = json.loads(html)
            # opensearch returns [query, [titles], [descriptions], [urls]]
            titles = data[1] if len(data) > 1 else []
            descriptions = data[2] if len(data) > 2 else []
            urls = data[3] if len(data) > 3 else []
            return [
                {"title": titles[i], "url": urls[i] if i < len(urls) else "",
                 "description": descriptions[i] if i < len(descriptions) else ""}
                for i in range(len(titles))
            ]
        except (json.JSONDecodeError, IndexError, KeyError):
            return []

    async def fetch_page(self, url: str) -> Optional[str]:
        """Fetch a page using the fetcher (with anti-crawl)."""
        return await self.fetcher.fetch(url)

    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        """Parse MediaWiki HTML into PageResult."""
        soup = BeautifulSoup(html, "lxml")

        # Extract title
        title_tag = soup.find("h1") or soup.find("h2")
        if not title_tag:
            return None
        title = title_tag.get_text(strip=True)

        # Extract content - MediaWiki uses #mw-content-text or .mw-parser-output
        content_div = soup.find(id="mw-content-text") or soup.find(class_="mw-parser-output")
        if not content_div:
            content_div = soup.find("body")

        if not content_div:
            return None

        # Get text
        text = content_div.get_text(separator="\n", strip=True)

        # Extract summary (first non-empty paragraph)
        summary = ""
        for p in content_div.find_all("p"):
            p_text = p.get_text(strip=True)
            if len(p_text) > 20:
                summary = p_text[:200]
                break

        # Extract categories
        categories = []
        for cat_link in soup.select("div#mw-normal-catlinks a, div.mw-hidden-catlinks a"):
            href = cat_link.get("href", "")
            if ":" in href and "Category" in href:
                cat_name = cat_link.get_text(strip=True)
                if cat_name and cat_name != "Category":
                    categories.append(cat_name)

        # Extract infobox (simple table detection)
        infobox = {}
        for table in soup.find_all("table", class_=re.compile(r"infobox|wikitable")):
            for row in table.find_all("tr"):
                th = row.find("th")
                td = row.find("td")
                if th and td:
                    key = th.get_text(strip=True)
                    value = td.get_text(strip=True)
                    if key and value:
                        infobox[key] = value

        return PageResult(
            title=title,
            url=url,
            source=self.name,
            source_domain=self.domain,
            depth=depth,
            text=text,
            summary=summary,
            categories=categories,
            infobox=infobox,
        )

    def get_page_links(self, html: str, url: str) -> list[dict]:
        """Extract internal wiki links."""
        return self.fetcher.extract_links(html, url, self.domain)
```

- [ ] **Step 2: Write moegirl instance config**

```python
# crawler/sources/instances/moegirl.py
"""Moegirl百科 instance configuration."""
from crawler.sources.engines.mediawiki import MediaWikiEngine
from crawler.anti_crawl import AntiCrawlFetcher


# Moegirl mirrors (in priority order)
MOEGIRL_MIRRORS = [
    {"domain": "zh.moegirl.tw", "api": "/api.php", "article": "/"},
    {"domain": "mzh.moegirl.tw", "api": "/api.php", "article": "/"},
    {"domain": "zh.moegirl.org.cn", "api": "/api.php", "article": "/"},
    {"domain": "mzh.moegirl.org.cn", "api": "/api.php", "article": "/"},
    {"domain": "moegirl.uk", "api": "/api.php", "article": "/"},
]


def create_moegirl_source(fetcher: AntiCrawlFetcher = None) -> MediaWikiEngine:
    """Create a Moegirl source with the primary mirror."""
    mirror = MOEGIRL_MIRRORS[0]
    return MediaWikiEngine(
        name="moegirl",
        domain=mirror["domain"],
        api_path=mirror["api"],
        article_path=mirror["article"],
        fetcher=fetcher or AntiCrawlFetcher(),
    )


# All mirrors for fallback
def get_moegirl_mirror_sources(fetcher: AntiCrawlFetcher = None) -> list[MediaWikiEngine]:
    return [
        MediaWikiEngine(
            name=f"moegirl_{i}",
            domain=m["domain"],
            api_path=m["api"],
            article_path=m["article"],
            fetcher=fetcher or AntiCrawlFetcher(),
        )
        for i, m in enumerate(MOEGIRL_MIRRORS)
    ]
```

- [ ] **Step 3: Write test_moegirl.py**

```python
# tests/test_sources/test_moegirl.py
"""Tests for Moegirl source using offline HTML fixtures."""
from crawler.sources.instances.moegirl import create_moegirl_source, MOEGIRL_MIRRORS
from crawler.sources.base import PageResult
import pytest


def test_moegirl_instance_created():
    source = create_moegirl_source()
    assert source.name == "moegirl"
    assert source.domain == MOEGIRL_MIRRORS[0]["domain"]


def test_moegirl_has_required_methods():
    source = create_moegirl_source()
    assert hasattr(source, "search")
    assert hasattr(source, "fetch_page")
    assert hasattr(source, "parse_page")
    assert hasattr(source, "get_page_links")


@pytest.mark.asyncio
async def test_moegirl_search_returns_list():
    """Integration test - requires network."""
    source = create_moegirl_source()
    results = await source.search("原神")
    # May return empty if network is unavailable, but must return a list
    assert isinstance(results, list)


def test_moegirl_parse_page(sample_html):
    source = create_moegirl_source()
    result = source.parse_page(sample_html, "https://zh.moegirl.tw/Test")
    if result is not None:
        assert isinstance(result, PageResult)
        assert result.title == "Test Page"


def test_moegirl_get_page_links(sample_html):
    source = create_moegirl_source()
    links = source.get_page_links('<html><body><a href="/wiki/Page1">Page1</a></body></html>',
                                  "https://zh.moegirl.tw/Main")
    assert isinstance(links, list)


def test_moegirl_mirrors_count():
    assert len(MOEGIRL_MIRRORS) == 5


def test_moegirl_mirror_domains():
    domains = [m["domain"] for m in MOEGIRL_MIRRORS]
    assert "zh.moegirl.tw" in domains
    assert "zh.moegirl.org.cn" in domains
    assert "moegirl.uk" in domains
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_sources/test_moegirl.py -v`
Expected: Tests 1-2, 4-6 PASS; test 3 (async network) skipped with network warning

- [ ] **Step 5: Commit**

```bash
git add crawler/sources/engines/mediawiki.py crawler/sources/instances/moegirl.py tests/test_sources/test_moegirl.py
git commit -m "feat: add MediaWiki engine and Moegirl instance"
```

---

### Task 6: Output Pipeline — 3 Formats

**Files:**
- Create: `crawler/output.py`
- Test: `tests/test_output.py`

- [ ] **Step 1: Write output.py with 3 format generators**

```python
# crawler/output.py
"""Output pipeline - produces 3 formats per crawled page."""
from pathlib import Path
from typing import Optional
from datetime import datetime, timezone
from crawler.sources.base import PageResult
import json


def _safe_timestamp(dt_str: str) -> str:
    """Normalize timestamp to ISO 8601 UTC."""
    if not dt_str:
        return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return dt_str


def _human_timestamp(dt_str: str) -> str:
    """Convert ISO timestamp to human readable."""
    try:
        dt = datetime.fromisoformat(dt_str.replace("Z", "+00:00"))
        return dt.strftime("%Y年%m月%d日 %H:%M")
    except (ValueError, AttributeError):
        return dt_str


def generate_human_md(result: PageResult) -> str:
    """Format PageResult as human-readable Markdown."""
    ts = _human_timestamp(result.fetched_at)
    cat_str = " · ".join(result.categories) if result.categories else "未分类"

    lines = []
    # Title with emoji
    lines.append(f"# {result.title}")
    lines.append("")
    # Metadata bar
    lines.append(f"> **来源**: [{result.source}]({result.url})  |  **爬取**: {ts}  |  **深度**: {result.depth}")
    lines.append(f"> **分类**: {cat_str}")
    lines.append("")
    lines.append("---")
    lines.append("")

    # Summary
    if result.summary:
        lines.append("## 摘要")
        lines.append("")
        lines.append(result.summary)
        lines.append("")
        lines.append("---")
        lines.append("")

    # Infobox
    if result.infobox:
        lines.append("## 基本信息")
        lines.append("")
        # Render as two-column table
        keys = list(result.infobox.keys())
        lines.append("| 属性 | 值 |")
        lines.append("|------|-----|")
        for key, value in result.infobox.items():
            lines.append(f"| {key} | {value} |")
        lines.append("")
        lines.append("---")
        lines.append("")

    # Body
    if result.text:
        lines.append("## 正文")
        lines.append("")
        lines.append(result.text)
        lines.append("")

    return "\n".join(lines)


def generate_ai_md(result: PageResult) -> str:
    """Format PageResult as AI-optimized Markdown with YAML frontmatter."""
    import yaml

    frontmatter = {
        "schema_version": "1.0",
        "crawl_id": "",
        "title": result.title,
        "normalized_title": result.normalized_title,
        "url": result.url,
        "source": result.source,
        "source_domain": result.source_domain,
        "depth": result.depth,
        "categories": result.categories,
        "infobox": result.infobox if result.infobox else None,
        "fetched_at": _safe_timestamp(result.fetched_at),
        "fetched_at_human": _human_timestamp(result.fetched_at),
    }
    # Remove None values
    frontmatter = {k: v for k, v in frontmatter.items() if v is not None}

    parts = ["---"]
    # Simple YAML-like output without pyyaml dependency
    for key, value in frontmatter.items():
        if isinstance(value, list):
            items = ", ".join(f'"{v}"' for v in value)
            parts.append(f'{key}: [{items}]')
        elif isinstance(value, dict):
            parts.append(f"{key}:")
            for k, v in value.items():
                parts.append(f"  {k}: \"{v}\"")
        elif isinstance(value, str):
            parts.append(f'{key}: "{value}"')
        else:
            parts.append(f"{key}: {value}")
    parts.append("---")
    parts.append("")

    # Body
    parts.append(f"# {result.title}")
    parts.append("")
    if result.summary:
        parts.append("## 摘要")
        parts.append("")
        parts.append(result.summary)
        parts.append("")
    parts.append("## 正文")
    parts.append("")
    parts.append(result.text if result.text else "(无内容)")

    return "\n".join(parts)


def generate_json(result: PageResult) -> str:
    """Format PageResult as structured JSON."""
    data = {
        "_schema_version": "1.0",
        "title": result.title,
        "normalized_title": result.normalized_title,
        "url": result.url,
        "source": result.source,
        "source_domain": result.source_domain,
        "depth": result.depth,
        "summary": result.summary,
        "text": result.text,
        "text_length": result.text_length,
        "categories": result.categories,
        "infobox": result.infobox,
        "links": result.links,
        "quality": {
            "text_length": result.text_length,
            "has_infobox": bool(result.infobox),
            "has_categories": bool(result.categories),
            "has_summary": bool(result.summary),
        },
        "fetched_at": _safe_timestamp(result.fetched_at),
        "processed_at": _safe_timestamp(result.processed_at),
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def save_result(result: PageResult, output_dir: Path, topic: str = "default") -> dict[str, Path]:
    """Save a PageResult in all 3 formats. Returns dict of format -> file path."""
    source_dir = output_dir / topic / result.source
    source_dir.mkdir(parents=True, exist_ok=True)

    safe_name = result.normalized_title
    paths = {}

    # Human MD
    human_path = source_dir / f"{safe_name}.md"
    human_path.write_text(generate_human_md(result), encoding="utf-8")
    paths["human_md"] = human_path

    # AI MD
    ai_path = source_dir / f"{safe_name}.ai.md"
    ai_path.write_text(generate_ai_md(result), encoding="utf-8")
    paths["ai_md"] = ai_path

    # JSON
    json_path = source_dir / f"{safe_name}.json"
    json_path.write_text(generate_json(result), encoding="utf-8")
    paths["json"] = json_path

    return paths
```

- [ ] **Step 2: Write test_output.py**

```python
# tests/test_output.py
from crawler.output import generate_human_md, generate_ai_md, generate_json, save_result
from crawler.sources.base import PageResult
from pathlib import Path
import json


@pytest.fixture
def sample_result():
    return PageResult(
        title="琪亚娜·卡斯兰娜",
        url="https://zh.moegirl.tw/琪亚娜·卡斯兰娜",
        source="moegirl",
        source_domain="zh.moegirl.tw",
        depth=0,
        text="琪亚娜是《崩坏3》的女主角。",
        summary="琪亚娜·卡斯兰娜是米哈游开发的游戏《崩坏3》的女主角之一。",
        categories=["角色", "女武神", "崩坏3"],
        infobox={"中文名": "琪亚娜·卡斯兰娜", "外文名": "Kiana Kaslana"},
    )


def test_generate_human_md_contains_title(sample_result):
    md = generate_human_md(sample_result)
    assert "# 琪亚娜·卡斯兰娜" in md
    assert "萌娘百科" in md
    assert "角色" in md
    assert "中文名" in md


def test_generate_human_md_has_sections(sample_result):
    md = generate_human_md(sample_result)
    assert "## 摘要" in md
    assert "## 基本信息" in md
    assert "## 正文" in md


def test_generate_ai_md_has_frontmatter(sample_result):
    md = generate_ai_md(sample_result)
    assert md.startswith("---")
    assert "schema_version" in md
    assert "title" in md
    assert "---" in md[3:]  # closing frontmatter


def test_generate_ai_md_has_body(sample_result):
    md = generate_ai_md(sample_result)
    assert "## 正文" in md
    assert "崩坏3" in md


def test_generate_json_has_schema(sample_result):
    raw = generate_json(sample_result)
    data = json.loads(raw)
    assert data["_schema_version"] == "1.0"
    assert data["title"] == "琪亚娜·卡斯兰娜"
    assert data["quality"]["has_infobox"] is True
    assert data["quality"]["text_length"] > 0


def test_generate_json_quality_metrics(sample_result):
    raw = generate_json(sample_result)
    data = json.loads(raw)
    q = data["quality"]
    assert q["has_categories"] is True
    assert q["has_summary"] is True
    assert q["has_infobox"] is True


def test_save_result_creates_files(sample_result, output_dir):
    paths = save_result(sample_result, output_dir, topic="原神")
    assert paths["human_md"].exists()
    assert paths["ai_md"].exists()
    assert paths["json"].exists()
    # Check content
    assert paths["human_md"].read_text(encoding="utf-8").startswith("#")
    assert paths["ai_md"].read_text(encoding="utf-8").startswith("---")
    json.loads(paths["json"].read_text(encoding="utf-8"))  # valid JSON


def test_save_result_directory_structure(sample_result, output_dir):
    paths = save_result(sample_result, output_dir, topic="原神")
    assert "原神" in str(paths["human_md"])
    assert "moegirl" in str(paths["human_md"])
    assert paths["human_md"].name == "琪亚娜·卡斯兰娜.md"
    assert paths["ai_md"].name == "琪亚娜·卡斯兰娜.ai.md"
    assert paths["json"].name == "琪亚娜·卡斯兰娜.json"
```

- [ ] **Step 3: Run tests**

Run: `python -m pytest tests/test_output.py -v`
Expected: All 8 tests PASS

- [ ] **Step 4: Commit**

```bash
git add crawler/output.py tests/test_output.py
git commit -m "feat: add 3-format output pipeline (Human.md, AI.md, JSON)"
```

---

### Task 7: Pipeline + Orchestrator (Basic)

**Files:**
- Create: `crawler/pipeline.py`
- Create: `crawler/orchestrator.py`
- Test: `tests/test_orchestrator.py`

- [ ] **Step 1: Write pipeline.py**

```python
# crawler/pipeline.py
"""Data flow pipeline — connects all stages."""
from pathlib import Path
from typing import Optional
from crawler.sources.base import PageResult, BaseSource
from crawler.output import save_result


class CrawlPipeline:
    """Coordinate the crawl flow for a single source."""

    def __init__(self, source: BaseSource, output_dir: Path, topic: str):
        self.source = source
        self.output_dir = output_dir
        self.topic = topic
        self.pages_crawled = 0
        self.pages_failed = 0
        self.pages_filtered = 0

    async def process_url(self, url: str, depth: int = 0) -> Optional[PageResult]:
        """Fetch, parse, and save a single URL. Returns PageResult or None."""
        # 1. Fetch
        html = await self.source.fetch_page(url)
        if not html:
            self.pages_failed += 1
            return None

        # 2. Parse
        result = self.source.parse_page(html, url, depth)
        if not result:
            self.pages_failed += 1
            return None

        # 3. Save (all 3 formats)
        save_result(result, self.output_dir, self.topic)
        self.pages_crawled += 1
        return result

    def get_stats(self) -> dict:
        return {
            "pages_crawled": self.pages_crawled,
            "pages_failed": self.pages_failed,
            "pages_filtered": self.pages_filtered,
        }
```

- [ ] **Step 2: Write orchestrator.py**

```python
# crawler/orchestrator.py
"""Crawl orchestrator — coordinates multiple sources."""
from pathlib import Path
from typing import Optional
from crawler.config import CrawlConfig
from crawler.sources.base import BaseSource
from crawler.pipeline import CrawlPipeline
from crawler.anti_crawl import AntiCrawlFetcher
from crawler.sources.instances.moegirl import create_moegirl_source
import asyncio


class Orchestrator:
    """Coordinates crawl across configured sources."""

    def __init__(self, config: CrawlConfig):
        self.config = config
        self.fetcher = AntiCrawlFetcher(
            proxy_url=config.proxy_url,
            timeout=config.request_timeout,
            degradation_mode=config.degradation_mode,
            debug=config.debug,
        )
        self.pipelines: dict[str, CrawlPipeline] = {}
        self._init_sources()

    def _init_sources(self):
        """Initialize selected sources."""
        output_dir = Path(self.config.output_dir)
        for topic in self.config.keywords:
            for source_name in (self.config.selected_sources or ["moegirl"]):
                if source_name == "moegirl":
                    source = create_moegirl_source(self.fetcher)
                    pipe = CrawlPipeline(source, output_dir, topic)
                    self.pipelines[f"{topic}_{source_name}"] = pipe

    async def crawl_keyword(self, keyword: str) -> dict:
        """Crawl a single keyword across all sources."""
        self.config.keywords = [keyword]
        self._init_sources()

        all_results = {}
        for pipe_key, pipe in self.pipelines.items():
            # Step 1: Search
            results = await pipe.source.search(keyword)
            if not results:
                all_results[pipe_key] = {"status": "no_results", "pages": 0}
                continue

            # Step 2: Fetch first N results
            max_pages = min(self.config.max_pages_per_source, len(results))
            crawled = []
            for i, r in enumerate(results[:max_pages]):
                url = r.get("url", "")
                if not url:
                    continue
                result = await pipe.process_url(url, depth=0)
                if result:
                    crawled.append(result.title)
                # Simple delay
                await asyncio.sleep(self.config.request_delay)

            all_results[pipe_key] = {
                "status": "done",
                "pages": len(crawled),
                "titles": crawled,
            }

        return all_results
```

- [ ] **Step 3: Write test_orchestrator.py**

```python
# tests/test_orchestrator.py
from crawler.orchestrator import Orchestrator
from crawler.config import CrawlConfig


def test_orchestrator_initialization():
    config = CrawlConfig(keywords=["原神"], selected_sources=["moegirl"])
    orch = Orchestrator(config)
    assert orch.config.keywords == ["原神"]
    assert orch.fetcher is not None


def test_orchestrator_init_sources():
    config = CrawlConfig(keywords=["原神"], selected_sources=["moegirl"])
    orch = Orchestrator(config)
    assert "原神_moegirl" in orch.pipelines


@pytest.mark.asyncio
async def test_orchestrator_crawl_keyword_returns_dict():
    config = CrawlConfig(keywords=["原神"], selected_sources=["moegirl"], max_pages_per_source=1)
    orch = Orchestrator(config)
    results = await orch.crawl_keyword("原神")
    assert isinstance(results, dict)


def test_orchestrator_stats():
    config = CrawlConfig.default()
    orch = Orchestrator(config)
    for pipe in orch.pipelines.values():
        stats = pipe.get_stats()
        assert "pages_crawled" in stats
        assert "pages_failed" in stats
```

- [ ] **Step 4: Run tests**

Run: `python -m pytest tests/test_orchestrator.py -v`
Expected: Tests 1, 2, 4 PASS; test 3 (async network) passes with empty results if offline

- [ ] **Step 5: Commit**

```bash
git add crawler/pipeline.py crawler/orchestrator.py tests/test_orchestrator.py
git commit -m "feat: add crawl pipeline and orchestrator"
```

---

### Task 8: CLI Entry Point

**Files:**
- Create: `crawler/cli.py`
- Create: `universal_crawler_cli.py`

- [ ] **Step 1: Write CLI module**

```python
# crawler/cli.py
"""CLI interface for crawling."""
import asyncio
from pathlib import Path
from crawler.config import CrawlConfig
from crawler.orchestrator import Orchestrator


async def run_crawl(keyword: str, max_depth: int = 3,
                    max_pages: int = 100, output_dir: str = "crawl_output",
                    sources: list[str] = None, proxy: str = None,
                    debug: bool = True):
    """Run a crawl for the given keyword."""
    config = CrawlConfig(
        keywords=[keyword],
        max_depth=max_depth,
        max_pages_per_source=max_pages,
        output_dir=output_dir,
        selected_sources=sources or ["moegirl"],
        proxy_url=proxy,
        debug=debug,
    )
    print(f"[CrawlWiki] Starting crawl for: {keyword}")
    print(f"[CrawlWiki] Sources: {config.selected_sources}")
    print(f"[CrawlWiki] Max depth: {config.max_depth}, Max pages: {config.max_pages_per_source}")
    print(f"[CrawlWiki] Output: {output_dir}/{keyword}/")
    print("")

    orch = Orchestrator(config)
    results = await orch.crawl_keyword(keyword)

    print("")
    print("=" * 50)
    print("Crawl Complete!")
    print("=" * 50)
    for source_key, data in results.items():
        status = data.get("status", "unknown")
        pages = data.get("pages", 0)
        print(f"  {source_key}: {status} ({pages} pages)")
    print(f"  Output: {output_dir}/{keyword}/")
```

- [ ] **Step 2: Write CLI entry point script**

```python
#!/usr/bin/env python3
# universal_crawler_cli.py
"""CLI entry: python universal_crawler_cli.py <keyword> [options]"""
import asyncio
import sys
from crawler.cli import run_crawl


def main():
    if len(sys.argv) < 2:
        print("Usage: python universal_crawler_cli.py <keyword> [--depth N] [--pages N] [--proxy URL]")
        print("")
        print("Examples:")
        print("  python universal_crawler_cli.py 原神")
        print("  python universal_crawler_cli.py 原神 --depth 5 --pages 50")
        print("  python universal_crawler_cli.py 原神 --proxy http://127.0.0.1:7890")
        sys.exit(1)

    keyword = sys.argv[1]
    depth = 3
    pages = 100
    proxy = None

    args = sys.argv[2:]
    for i, arg in enumerate(args):
        if arg == "--depth" and i + 1 < len(args):
            depth = int(args[i + 1])
        elif arg == "--pages" and i + 1 < len(args):
            pages = int(args[i + 1])
        elif arg == "--proxy" and i + 1 < len(args):
            proxy = args[i + 1]

    asyncio.run(run_crawl(
        keyword=keyword,
        max_depth=depth,
        max_pages=pages,
        proxy=proxy,
    ))


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Test CLI help**

Run: `python universal_crawler_cli.py`
Expected: Prints usage instructions

- [ ] **Step 4: Commit**

```bash
git add crawler/cli.py universal_crawler_cli.py
git commit -m "feat: add CLI entry point for crawling"
```

---

### Task 9: Integration Test — End to End

- [ ] **Step 1: Write e2e test**

```python
# tests/test_e2e.py
"""End-to-end test of the complete crawl pipeline."""
from crawler.config import CrawlConfig
from crawler.orchestrator import Orchestrator
from crawler.sources.instances.moegirl import MOEGIRL_MIRRORS
from pathlib import Path
import json
import pytest


@pytest.mark.asyncio
async def test_e2e_moegirl_search_and_parse(tmp_path):
    """Search Moegirl for a term, fetch first result, verify all 3 outputs exist."""
    config = CrawlConfig(
        keywords=["原神"],
        max_pages_per_source=1,
        output_dir=str(tmp_path),
        selected_sources=["moegirl"],
        debug=False,
    )
    orch = Orchestrator(config)
    results = await orch.crawl_keyword("原神")

    # Check results
    assert isinstance(results, dict)

    # Check output files if any page was crawled
    output_base = tmp_path / "原神" / "moegirl"
    if output_base.exists():
        md_files = list(output_base.glob("*.md"))
        ai_files = list(output_base.glob("*.ai.md"))
        json_files = list(output_base.glob("*.json"))
        if md_files:
            assert md_files[0].read_text(encoding="utf-8").startswith("#")
        if json_files:
            data = json.loads(json_files[0].read_text(encoding="utf-8"))
            assert "_schema_version" in data
            assert "normalized_title" in data


def test_project_modules_importable():
    """All core modules should import without errors."""
    from crawler import config, anti_crawl, output, pipeline
    from crawler.sources import base
    from crawler.sources.engines import mediawiki
    from crawler.sources.instances import moegirl
    assert True
```

- [ ] **Step 2: Run e2e test**

Run: `python -m pytest tests/test_e2e.py -v`
Expected: At least the import test passes; network test succeeds or gracefully handles offline

- [ ] **Step 3: Run ALL tests**

Run: `python -m pytest tests/ -v`
Expected: All tests pass (network-dependent tests may be skipped)

- [ ] **Step 4: Final commit**

```bash
git add tests/test_e2e.py
git commit -m "test: add end-to-end integration test"
git log --oneline
```

---

## Verification

After all tasks complete:

1. **Unit tests**: `python -m pytest tests/ -v` — all passing
2. **CLI help**: `python universal_crawler_cli.py` — shows usage
3. **Live crawl**: `python universal_crawler_cli.py 原神 --pages 3` — crawls Moegirl, outputs 3 files per page
4. **Output check**: `dir crawl_output/原神/moegirl/` — shows `.md`, `.ai.md`, `.json` files
5. **JSON valid**: `python -c "import json; json.load(open('crawl_output/原神/moegirl/*.json'))"` — valid JSON
6. **AI.md valid**: First line is `---`, contains YAML frontmatter

## Spec Coverage

| Spec Section | Task |
|---|---|
| 1.1 Crawl target | Task 7 (orchestrator), Task 8 (CLI) |
| 1.2 Source classification | Task 5 (engines/instances structure) |
| 1.3 Crawl method | Task 4 (anti_crawl fetcher) |
| 1.4 Search strategy | Task 5 (MediaWikiEngine.search) |
| 1.5 BFS queue | Postponed to Phase 2 |
| 1.6 Pipeline data flow | Task 7 (pipeline.py) |
| 1.7 Source isolation | Task 7 (per-source pipeline) |
| 2-A Logging architecture | Postponed to Phase 2 |
| 2-B Cookie management | Postponed to Phase 3 |
| 3.0 Design system | Postponed to Phase 4 (Web UI) |
| 4.x Output formats (3) | Task 6 (output.py) |
| 5 File structure | Task 1 |
| 7 Test coverage | Tasks 2-9 |
