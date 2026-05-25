"""Wikipedia instance configuration."""
from crawler.sources.engines.mediawiki import MediaWikiEngine
from crawler.anti_crawl import AntiCrawlFetcher


def create_wikipedia_source(fetcher: AntiCrawlFetcher = None) -> MediaWikiEngine:
    return MediaWikiEngine(
        name="wikipedia",
        domain="zh.wikipedia.org",
        api_path="/w/api.php",
        article_path="/wiki/",
        fetcher=fetcher or AntiCrawlFetcher(),
    )
