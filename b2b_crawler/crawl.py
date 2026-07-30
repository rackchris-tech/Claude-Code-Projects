"""Orchestrate a crawl across all configured targets."""

from datetime import datetime, timedelta, timezone

from . import discovery
from .classify import classify_asset
from .models import Asset


def _within_window(dt, cutoff):
    if dt is None:
        return False
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt >= cutoff


def crawl_target(target, hours=24, now=None):
    """Crawl a single target dict ({"company", "base_url", "resource_paths"}).

    Returns a list of Asset records for content published/modified within
    the lookback window whose title or URL matches a known asset type.
    """
    now = now or datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=hours)

    company = target["company"]
    base_url = target["base_url"]
    resource_paths = target.get("resource_paths", ["/resources"])

    robots_parser = discovery.get_robots_parser(base_url)
    assets = []
    seen_urls = set()

    # Strategy 1: sitemap lastmod data.
    for sitemap_url in discovery.find_sitemap_urls(base_url):
        for loc, lastmod in discovery.fetch_sitemap_entries(sitemap_url):
            if loc in seen_urls:
                continue
            if not discovery.can_fetch(robots_parser, loc):
                continue
            if discovery.is_documentation_host(loc):
                continue
            asset_type = classify_asset(loc)
            if asset_type is None:
                continue
            if not _within_window(lastmod, cutoff):
                continue
            seen_urls.add(loc)
            assets.append(
                Asset(
                    company=company,
                    title=loc.rstrip("/").rsplit("/", 1)[-1].replace("-", " "),
                    url=loc,
                    asset_type=asset_type,
                    published_at=lastmod,
                    source="sitemap",
                )
            )

    # Strategy 2: resource-hub pages, for sites whose sitemap lacks lastmod
    # or doesn't cover the resource section.
    for href, text in discovery.discover_resource_links(base_url, resource_paths):
        if href in seen_urls:
            continue
        if discovery.is_documentation_host(href):
            continue
        asset_type = classify_asset(text) or classify_asset(href)
        if asset_type is None:
            continue
        if not discovery.can_fetch(robots_parser, href):
            continue
        try:
            resp = discovery.fetch(href)
            if resp.status_code != 200:
                continue
            published_at = discovery.extract_page_published_date(resp.text)
        except Exception:
            continue
        if not _within_window(published_at, cutoff):
            continue
        seen_urls.add(href)
        assets.append(
            Asset(
                company=company,
                title=text or href,
                url=href,
                asset_type=asset_type,
                published_at=published_at,
                source="resource_page",
            )
        )

    return assets


def crawl_all(targets, hours=24, now=None):
    """Crawl every target and return a flat list of Asset records."""
    results = []
    for target in targets:
        results.extend(crawl_target(target, hours=hours, now=now))
    return results
