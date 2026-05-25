"""Tests for anti-crawl module."""
from crawler.anti_crawl import AntiCrawlFetcher, USER_AGENTS, IMPERSONATE_TARGETS, BROWSER_HEADERS


def test_fetcher_initialization():
    fetcher = AntiCrawlFetcher()
    assert fetcher.timeout == 30
    assert fetcher.proxy_url is None


def test_fetcher_with_proxy():
    fetcher = AntiCrawlFetcher(proxy_url="http://127.0.0.1:7890")
    assert fetcher.proxy_url == "http://127.0.0.1:7890"
    assert fetcher._proxies == {"https": "http://127.0.0.1:7890"}


def test_fetcher_custom_timeout():
    fetcher = AntiCrawlFetcher(timeout=60, degradation_mode="aggressive")
    assert fetcher.timeout == 60
    assert fetcher.degradation_mode == "aggressive"


def test_pick_impersonate_returns_valid():
    fetcher = AntiCrawlFetcher()
    target = fetcher._pick_impersonate()
    assert target in IMPERSONATE_TARGETS


def test_pick_impersonate_is_random():
    fetcher = AntiCrawlFetcher()
    results = {fetcher._pick_impersonate() for _ in range(20)}
    assert len(results) > 1


def test_pick_headers_contains_required():
    fetcher = AntiCrawlFetcher()
    headers = fetcher._pick_headers()
    assert "User-Agent" in headers
    assert "Accept" in headers
    assert "Accept-Language" in headers
    assert "zh-CN" in headers["Accept-Language"]
    assert "Sec-Fetch-Dest" in headers
    assert "Sec-Ch-Ua" in headers


def test_browser_headers_modern():
    assert "Sec-Ch-Ua" in BROWSER_HEADERS
    assert "Sec-Fetch-Dest" in BROWSER_HEADERS


def test_impersonate_targets_nonempty():
    assert len(IMPERSONATE_TARGETS) >= 5
    assert any("chrome" in t for t in IMPERSONATE_TARGETS)


def test_cf_challenge_detection():
    assert AntiCrawlFetcher._is_cf_challenge("cf-challenge-form") is True
    assert AntiCrawlFetcher._is_cf_challenge("Real article content here") is False
    assert AntiCrawlFetcher._is_cf_challenge("cf-turnstile") is True


def test_extract_links_no_links():
    fetcher = AntiCrawlFetcher()
    html = "<html><body><p>No links here</p></body></html>"
    links = fetcher.extract_links(html, "https://example.com", "example.com")
    assert links == []


def test_extract_links_finds_internal():
    fetcher = AntiCrawlFetcher()
    html = '<html><body><a href="/wiki/Page1">Page 1</a></body></html>'
    links = fetcher.extract_links(html, "https://wiki.example.com", "wiki.example.com")
    assert len(links) == 1
    assert links[0]["title"] == "Page 1"


def test_domain_extraction():
    domain = AntiCrawlFetcher._extract_domain("https://baike.baidu.com/item/Test")
    assert domain == "baike.baidu.com"
