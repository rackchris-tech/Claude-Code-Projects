import unittest
from unittest.mock import patch, MagicMock

from b2b_crawler import discovery

SITEMAP_INDEX_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>https://example.com/sitemap-resources.xml</loc></sitemap>
</sitemapindex>
"""

URLSET_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url>
    <loc>https://example.com/resources/2026-payroll-report</loc>
    <lastmod>2026-07-29T10:00:00Z</lastmod>
  </url>
  <url>
    <loc>https://example.com/about</loc>
    <lastmod>2020-01-01</lastmod>
  </url>
</urlset>
"""


def _fake_response(status_code=200, content=b"", text=""):
    resp = MagicMock()
    resp.status_code = status_code
    resp.content = content
    resp.text = text
    return resp


class IsDocumentationHostTests(unittest.TestCase):
    def test_flags_docs_and_developer_subdomains(self):
        self.assertTrue(discovery.is_documentation_host("https://docs.pingidentity.com/pingone/x.html"))
        self.assertTrue(discovery.is_documentation_host("https://developer.pingidentity.com/api/x"))

    def test_does_not_flag_marketing_site(self):
        self.assertFalse(discovery.is_documentation_host("https://www.paloaltonetworks.com/cortex/buyers-toolkit"))
        self.assertFalse(discovery.is_documentation_host("https://example.com/resources/report"))


class FindSitemapUrlsTests(unittest.TestCase):
    @patch("b2b_crawler.discovery.fetch")
    def test_resolves_relative_sitemap_directive(self, mock_fetch):
        # Some robots.txt files declare a relative Sitemap: path, even
        # though the spec calls for an absolute URL.
        mock_fetch.return_value = _fake_response(
            status_code=200, text="User-agent: *\nAllow: /\nSitemap: /sitemap.xml"
        )
        sitemaps = discovery.find_sitemap_urls("https://example.com")
        self.assertEqual(sitemaps, ["https://example.com/sitemap.xml"])

    @patch("b2b_crawler.discovery.fetch")
    def test_keeps_absolute_sitemap_directive(self, mock_fetch):
        mock_fetch.return_value = _fake_response(
            status_code=200,
            text="User-agent: *\nSitemap: https://cdn.example.com/sitemap.xml",
        )
        sitemaps = discovery.find_sitemap_urls("https://example.com")
        self.assertEqual(sitemaps, ["https://cdn.example.com/sitemap.xml"])

    @patch("b2b_crawler.discovery.fetch")
    def test_falls_back_to_default_path(self, mock_fetch):
        mock_fetch.return_value = _fake_response(status_code=404)
        sitemaps = discovery.find_sitemap_urls("https://example.com")
        self.assertEqual(sitemaps, ["https://example.com/sitemap.xml"])


class ParseDateTests(unittest.TestCase):
    def test_parses_iso8601(self):
        dt = discovery.parse_date("2026-07-29T10:00:00Z")
        self.assertEqual(dt.year, 2026)
        self.assertEqual(dt.month, 7)

    def test_none_on_empty(self):
        self.assertIsNone(discovery.parse_date(""))
        self.assertIsNone(discovery.parse_date(None))

    def test_none_on_garbage(self):
        self.assertIsNone(discovery.parse_date("not a date at all !!"))

    def test_always_returns_tz_aware(self):
        # A source lastmod with no offset ("2020-01-01") must not come back
        # naive, or sorting it alongside an offset-bearing date elsewhere
        # raises "can't compare offset-naive and offset-aware datetimes".
        naive_source = discovery.parse_date("2020-01-01")
        aware_source = discovery.parse_date("2026-07-29T10:00:00Z")
        self.assertIsNotNone(naive_source.tzinfo)
        self.assertIsNotNone(aware_source.tzinfo)
        sorted([naive_source, aware_source])  # must not raise


class SitemapEntriesTests(unittest.TestCase):
    @patch("b2b_crawler.discovery.fetch")
    def test_expands_sitemap_index_recursively(self, mock_fetch):
        mock_fetch.side_effect = [
            _fake_response(content=SITEMAP_INDEX_XML),
            _fake_response(content=URLSET_XML),
        ]
        entries = discovery.fetch_sitemap_entries("https://example.com/sitemap.xml")
        urls = [loc for loc, _ in entries]
        self.assertIn("https://example.com/resources/2026-payroll-report", urls)
        self.assertEqual(len(entries), 2)

    @patch("b2b_crawler.discovery.fetch")
    def test_returns_empty_on_404(self, mock_fetch):
        mock_fetch.return_value = _fake_response(status_code=404)
        self.assertEqual(discovery.fetch_sitemap_entries("https://example.com/sitemap.xml"), [])

    @patch("b2b_crawler.discovery.fetch")
    def test_guards_against_infinite_loop(self, mock_fetch):
        # A sitemap index that points back at itself should not recurse forever.
        mock_fetch.return_value = _fake_response(
            content=b'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
            b"<sitemap><loc>https://example.com/sitemap.xml</loc></sitemap></sitemapindex>"
        )
        entries = discovery.fetch_sitemap_entries("https://example.com/sitemap.xml")
        self.assertEqual(entries, [])


class ExtractPageDateTests(unittest.TestCase):
    def test_jsonld_date_published(self):
        html = """
        <html><head>
        <script type="application/ld+json">
        {"@type": "Article", "datePublished": "2026-07-29T08:00:00Z"}
        </script>
        </head></html>
        """
        dt = discovery.extract_page_published_date(html)
        self.assertEqual(dt.day, 29)

    def test_meta_article_published_time(self):
        html = (
            '<html><head><meta property="article:published_time" '
            'content="2026-07-28T12:00:00Z"></head></html>'
        )
        dt = discovery.extract_page_published_date(html)
        self.assertEqual(dt.day, 28)

    def test_no_date_found(self):
        self.assertIsNone(discovery.extract_page_published_date("<html><body>hi</body></html>"))


if __name__ == "__main__":
    unittest.main()
