"""Discover candidate content-asset URLs on a target site.

Two strategies, tried in order:

1. Sitemap-based: read robots.txt for Sitemap: directives (falling back to
   /sitemap.xml), recursively expand sitemap indexes, and collect
   (loc, lastmod) pairs. This is cheap and gives us a real "last modified"
   timestamp without fetching every page.
2. Resource-page fallback: for sites with no usable sitemap lastmod data,
   fetch a handful of known resource-hub paths and pull publish dates out
   of JSON-LD (`datePublished`) or `<meta property="article:published_time">`.
"""

import xml.etree.ElementTree as ET
from datetime import timezone
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from bs4 import BeautifulSoup
from dateutil import parser as dateutil_parser

USER_AGENT = "DemandViewContentCrawler/1.0 (+https://demandview.ai)"
REQUEST_TIMEOUT = 15
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}

# Subdomains that host product/API documentation or support content, not
# marketing collateral. A page titled "Consent Solution Guide" or path
# "mfa-reports/..." on one of these is a technical doc, never a
# syndication-worthy white paper/ebook/report - keyword classification
# alone can't tell the two apart, so we exclude the host outright.
NON_CONTENT_SUBDOMAINS = {
    "docs",
    "developer",
    "developers",
    "dev",
    "api",
    "support",
    "help",
    "status",
    "portal",
    "community",
    "kb",
    "wiki",
}


def is_documentation_host(url):
    host = urlparse(url).netloc.lower()
    subdomain = host.split(".")[0]
    return subdomain in NON_CONTENT_SUBDOMAINS

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT})


def fetch(url):
    """Shared GET wrapper (session, timeout, user-agent) used by every
    request this module makes."""
    return _session.get(url, timeout=REQUEST_TIMEOUT)


def parse_date(value):
    """Best-effort parse of a date string into an aware (UTC-defaulted)
    datetime, or None. Always returns tz-aware datetimes so callers can
    freely compare/sort dates gathered from different sources without
    hitting naive-vs-aware TypeErrors."""
    if not value:
        return None
    try:
        parsed = dateutil_parser.parse(value)
    except (ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def get_robots_parser(base_url):
    robots_url = urljoin(base_url, "/robots.txt")
    parser = RobotFileParser()
    try:
        resp = fetch(robots_url)
        if resp.status_code == 200:
            parser.parse(resp.text.splitlines())
        else:
            parser.allow_all = True
    except requests.RequestException:
        parser.allow_all = True
    return parser


def can_fetch(robots_parser, url):
    if getattr(robots_parser, "allow_all", False):
        return True
    return robots_parser.can_fetch(USER_AGENT, url)


def find_sitemap_urls(base_url, robots_parser=None):
    """Return candidate sitemap URLs: from robots.txt, else the default path."""
    sitemaps = []
    robots_url = urljoin(base_url, "/robots.txt")
    try:
        resp = fetch(robots_url)
        if resp.status_code == 200:
            for line in resp.text.splitlines():
                if line.strip().lower().startswith("sitemap:"):
                    # Spec says this should always be absolute, but some
                    # sites (e.g. relative "Sitemap: /sitemap.xml") don't.
                    sitemaps.append(urljoin(base_url, line.split(":", 1)[1].strip()))
    except requests.RequestException:
        pass
    if not sitemaps:
        sitemaps.append(urljoin(base_url, "/sitemap.xml"))
    return sitemaps


def fetch_sitemap_entries(sitemap_url, seen=None, max_depth=3, _depth=0):
    """Recursively fetch a sitemap (or sitemap index) and return a flat list
    of (loc, lastmod_datetime_or_None) tuples."""
    if seen is None:
        seen = set()
    if sitemap_url in seen or _depth > max_depth:
        return []
    seen.add(sitemap_url)

    try:
        resp = fetch(sitemap_url)
        if resp.status_code != 200:
            return []
        root = ET.fromstring(resp.content)
    except (requests.RequestException, ET.ParseError):
        return []

    tag = root.tag.rsplit("}", 1)[-1]
    entries = []

    if tag == "sitemapindex":
        for sitemap in root.findall("sm:sitemap", SITEMAP_NS):
            loc_el = sitemap.find("sm:loc", SITEMAP_NS)
            if loc_el is None or not loc_el.text:
                continue
            entries.extend(
                fetch_sitemap_entries(loc_el.text.strip(), seen, max_depth, _depth + 1)
            )
    elif tag == "urlset":
        for url_el in root.findall("sm:url", SITEMAP_NS):
            loc_el = url_el.find("sm:loc", SITEMAP_NS)
            if loc_el is None or not loc_el.text:
                continue
            lastmod_el = url_el.find("sm:lastmod", SITEMAP_NS)
            lastmod = parse_date(lastmod_el.text.strip()) if lastmod_el is not None else None
            entries.append((loc_el.text.strip(), lastmod))

    return entries


def _extract_jsonld_dates(soup):
    import json

    dates = []
    for script in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(script.string or "")
        except (ValueError, TypeError):
            continue
        candidates = data if isinstance(data, list) else [data]
        for item in candidates:
            if not isinstance(item, dict):
                continue
            for key in ("datePublished", "dateCreated", "dateModified"):
                if key in item:
                    dates.append(parse_date(item[key]))
    return [d for d in dates if d]


def extract_page_published_date(html):
    """Pull a best-guess publish date out of a single page's HTML."""
    soup = BeautifulSoup(html, "html.parser")

    jsonld_dates = _extract_jsonld_dates(soup)
    if jsonld_dates:
        return max(jsonld_dates)

    for prop in ("article:published_time", "og:updated_time"):
        meta = soup.find("meta", property=prop)
        if meta and meta.get("content"):
            parsed = parse_date(meta["content"])
            if parsed:
                return parsed

    time_el = soup.find("time")
    if time_el and time_el.get("datetime"):
        parsed = parse_date(time_el["datetime"])
        if parsed:
            return parsed

    return None


def discover_resource_links(base_url, resource_paths):
    """Fetch known resource-hub pages and return (url, anchor_text) pairs
    for links found on them, deduplicated."""
    links = []
    seen_urls = set()
    for path in resource_paths:
        url = urljoin(base_url, path)
        try:
            resp = fetch(url)
            if resp.status_code != 200:
                continue
        except requests.RequestException:
            continue
        soup = BeautifulSoup(resp.text, "html.parser")
        for a in soup.find_all("a", href=True):
            href = urljoin(url, a["href"])
            if urlparse(href).netloc != urlparse(base_url).netloc:
                continue
            if href in seen_urls:
                continue
            seen_urls.add(href)
            text = a.get_text(strip=True) or a.get("title", "")
            links.append((href, text))
    return links
