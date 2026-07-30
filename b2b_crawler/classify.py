"""Keyword-based classification of content asset types.

Order matters: the first matching type wins, so more specific terms
(e.g. "case study") are checked before generic ones (e.g. "guide").
"""

ASSET_KEYWORDS = [
    ("ebook", ["ebook", "e-book"]),
    ("white paper", ["white paper", "whitepaper"]),
    ("report", ["report", "benchmark", "index", "survey"]),
    ("case study", ["case study", "customer story", "success story"]),
    ("guide", ["guide", "playbook", "toolkit", "checklist"]),
    ("webinar", ["webinar", "on-demand", "on demand"]),
]


def classify_asset(text):
    """Return the asset type matched in `text`, or None if it isn't a
    recognized content-syndication asset (whitepaper/ebook/report/etc.)."""
    if not text:
        return None
    lowered = text.lower()
    for asset_type, keywords in ASSET_KEYWORDS:
        if any(keyword in lowered for keyword in keywords):
            return asset_type
    return None
