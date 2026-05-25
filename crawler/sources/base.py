"""Abstract base source and PageResult data class."""
from dataclasses import dataclass, field
from typing import Optional
from abc import ABC, abstractmethod
from datetime import datetime, timezone
import re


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
        """File-system-safe title (removes \\ / : * ? \" < > |)."""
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
        """Fetch a page's raw HTML content. Returns HTML string or None."""
        ...

    @abstractmethod
    def parse_page(self, html: str, url: str, depth: int = 0) -> Optional[PageResult]:
        """Parse HTML into a structured PageResult. Returns None on failure."""
        ...

    @abstractmethod
    def get_page_links(self, html: str, url: str) -> list[dict]:
        """Extract internal wiki links from page HTML.
        Returns list of {title, url}.
        """
        ...
