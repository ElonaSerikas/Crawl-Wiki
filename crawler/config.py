"""Configuration module — all config dataclasses with JSON serialization."""
from dataclasses import dataclass, field, asdict, fields
from typing import Optional
import json


@dataclass
class CrawlConfig:
    """Main crawl configuration."""
    keywords: list[str] = field(default_factory=list)
    exclude_words: list[str] = field(default_factory=list)
    language: str = "auto"  # auto, zh, ja, en
    max_depth: int = 5
    max_pages_per_source: int = 2000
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
        valid_fields = {f.name for f in fields(cls)}
        filtered = {k: v for k, v in raw.items() if k in valid_fields}
        return cls(**filtered)

    @classmethod
    def default(cls) -> "CrawlConfig":
        return cls()
