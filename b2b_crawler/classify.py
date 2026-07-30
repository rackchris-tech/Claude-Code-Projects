"""Keyword-based classification of content asset types.

Order matters: the first matching type wins, so more specific terms
(e.g. "case study") are checked before generic ones (e.g. "guide").
"""

import re

ASSET_KEYWORDS = [
    ("ebook", ["ebook", "e-book"]),
    ("white paper", ["white paper", "whitepaper"]),
    ("report", ["report", "benchmark", "index", "survey"]),
    ("case study", ["case study", "customer story", "success story"]),
    ("guide", ["guide", "playbook", "toolkit", "checklist"]),
    ("webinar", ["webinar", "on-demand", "on demand"]),
]

_SEPARATORS = re.compile(r"[-_/]+")


def _normalize(text):
    return _SEPARATORS.sub(" ", text.lower())


def classify_asset(text):
    """Return the asset type matched in `text`, or None if it isn't a
    recognized content-syndication asset (whitepaper/ebook/report/etc.).

    Matching is whole-word/whole-phrase (URL separators are treated as word
    boundaries too), so e.g. "index" doesn't false-match inside a URL slug
    like "/customers/stories/jb-poindexter".
    """
    if not text:
        return None
    normalized = _normalize(text)
    for asset_type, keywords in ASSET_KEYWORDS:
        for keyword in keywords:
            pattern = r"\b" + re.escape(_normalize(keyword)) + r"\b"
            if re.search(pattern, normalized):
                return asset_type
    return None
