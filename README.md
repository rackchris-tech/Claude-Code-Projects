# B2B Content Crawler

Crawls a configurable list of B2B websites for white papers, ebooks, and
reports published or updated within a lookback window (default: the last 24
hours). Built for spotting fresh content-syndication candidates on customer
and prospect sites.

## How it works

For each target site the crawler:

1. Reads `robots.txt` for `Sitemap:` directives (falling back to
   `/sitemap.xml`) and recursively expands sitemap indexes, collecting each
   URL's `<lastmod>` timestamp.
2. Filters those URLs to ones whose path/slug matches a known content-asset
   keyword (white paper, ebook, report, case study, guide, webinar — see
   `b2b_crawler/classify.py`) and whose `lastmod` falls inside the lookback
   window.
3. Falls back to scraping a handful of known resource-hub pages (configured
   per target) for sites whose sitemap lacks useful `lastmod` data, pulling a
   publish date out of JSON-LD (`datePublished`) or
   `<meta property="article:published_time">` on each candidate page.

`robots.txt` disallow rules are always respected.

## Usage

```bash
pip install -r requirements.txt
python -m b2b_crawler.cli --targets targets.yaml --hours 24 --format markdown
```

Options:

- `--targets` — path to a YAML file of crawl targets (default `targets.yaml`)
- `--hours` — lookback window in hours (default `24`)
- `--format` — `markdown` (default), `csv`, or `json`
- `--out` — write the report to a file instead of stdout

## Configuring targets

`targets.yaml` lists each site to crawl:

```yaml
targets:
  - company: Acme Corp
    base_url: https://www.acme.com
    resource_paths: [/resources/, /resource-center]
```

`resource_paths` are only used as a fallback when sitemap data isn't
sufficient, so a wrong guess degrades gracefully rather than breaking the
crawl — but it's worth spot-checking them against each site's actual
resource/library section for better fallback coverage.

The included `targets.yaml` is seeded with DemandView's current customer
base; verify/adjust `resource_paths` per site before relying on it in
production.

## Running tests

```bash
python -m unittest discover -s b2b_crawler/tests -v
```
