"""Fandom Wiki instance configuration."""
from crawler.sources.engines.mediawiki import MediaWikiEngine
from crawler.anti_crawl import AntiCrawlFetcher


FANDOM_DOMAINS = {
    "minecraft": "minecraft.fandom.com",
    "evangelion": "evangelion.fandom.com",
    "onepiece": "onepiece.fandom.com",
    "kimetsu": "kimetsu-no-yaiba.fandom.com",
    "finalfantasy": "finalfantasy.fandom.com",
    "hollowknight": "hollowknight.fandom.com",
    "terraria": "terraria.fandom.com",
    "stardewvalley": "stardewvalley.fandom.com",
}


def create_fandom_source(fetcher: AntiCrawlFetcher = None,
                         subwiki: str = "minecraft") -> MediaWikiEngine:
    """Create a Fandom source for the given sub-wiki."""
    domain = FANDOM_DOMAINS.get(subwiki, f"{subwiki}.fandom.com")
    return MediaWikiEngine(
        name="fandom",
        domain=domain,
        api_path="/api.php",
        article_path="/wiki/",
        fetcher=fetcher or AntiCrawlFetcher(),
    )
