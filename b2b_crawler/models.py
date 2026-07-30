"""Data model for a discovered content asset."""

from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Optional


@dataclass
class Asset:
    company: str
    title: str
    url: str
    asset_type: str
    published_at: Optional[datetime]
    source: str  # "sitemap" or "resource_page"

    def to_dict(self):
        d = asdict(self)
        d["published_at"] = self.published_at.isoformat() if self.published_at else None
        return d
