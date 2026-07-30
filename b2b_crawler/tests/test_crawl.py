import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch, MagicMock

from b2b_crawler.crawl import crawl_target
from b2b_crawler import discovery


class CrawlTargetTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 7, 30, 12, 0, tzinfo=timezone.utc)
        self.target = {
            "company": "Acme Corp",
            "base_url": "https://acme.example.com",
            "resource_paths": ["/resources"],
        }
        robots_patch = patch(
            "b2b_crawler.crawl.discovery.get_robots_parser",
            return_value=MagicMock(allow_all=True),
        )
        robots_patch.start()
        self.addCleanup(robots_patch.stop)

    @patch("b2b_crawler.crawl.discovery.discover_resource_links", return_value=[])
    @patch("b2b_crawler.crawl.discovery.find_sitemap_urls", return_value=["https://acme.example.com/sitemap.xml"])
    @patch("b2b_crawler.crawl.discovery.fetch_sitemap_entries")
    def test_includes_recent_matching_asset(self, mock_entries, mock_find, mock_links):
        recent = self.now - timedelta(hours=2)
        stale = self.now - timedelta(days=10)
        mock_entries.return_value = [
            ("https://acme.example.com/resources/2026-ebook-growth", recent),
            ("https://acme.example.com/resources/2019-old-report", stale),
            ("https://acme.example.com/about", recent),  # not a content asset
        ]

        assets = crawl_target(self.target, hours=24, now=self.now)

        self.assertEqual(len(assets), 1)
        self.assertEqual(assets[0].asset_type, "ebook")
        self.assertEqual(assets[0].source, "sitemap")

    @patch("b2b_crawler.crawl.discovery.discover_resource_links", return_value=[])
    @patch("b2b_crawler.crawl.discovery.find_sitemap_urls", return_value=["https://acme.example.com/sitemap.xml"])
    @patch("b2b_crawler.crawl.discovery.fetch_sitemap_entries", return_value=[])
    def test_falls_back_to_resource_page_scraping(self, mock_entries, mock_find, mock_links):
        recent = self.now - timedelta(hours=1)
        mock_links.return_value = [
            ("https://acme.example.com/resources/whitepaper-2026", "2026 White Paper on Payroll"),
        ]
        with patch("b2b_crawler.crawl.discovery.fetch") as mock_fetch, patch(
            "b2b_crawler.crawl.discovery.extract_page_published_date", return_value=recent
        ):
            mock_fetch.return_value = MagicMock(status_code=200, text="<html></html>")
            assets = crawl_target(self.target, hours=24, now=self.now)

        self.assertEqual(len(assets), 1)
        self.assertEqual(assets[0].asset_type, "white paper")
        self.assertEqual(assets[0].source, "resource_page")

    @patch("b2b_crawler.crawl.discovery.discover_resource_links", return_value=[])
    @patch("b2b_crawler.crawl.discovery.find_sitemap_urls", return_value=["https://acme.example.com/sitemap.xml"])
    @patch("b2b_crawler.crawl.discovery.fetch_sitemap_entries")
    def test_excludes_documentation_subdomain(self, mock_entries, mock_find, mock_links):
        recent = self.now - timedelta(hours=1)
        mock_entries.return_value = [
            # Would otherwise match "guide" and "report", but these are
            # product docs, not marketing collateral.
            ("https://docs.acme.example.com/api/consent-solution-guide.html", recent),
            ("https://developer.acme.example.com/api/audit-report.html", recent),
        ]
        assets = crawl_target(self.target, hours=24, now=self.now)
        self.assertEqual(assets, [])

    @patch("b2b_crawler.crawl.discovery.discover_resource_links", return_value=[])
    @patch("b2b_crawler.crawl.discovery.find_sitemap_urls", return_value=["https://acme.example.com/sitemap.xml"])
    @patch("b2b_crawler.crawl.discovery.fetch_sitemap_entries")
    def test_respects_robots_disallow(self, mock_entries, mock_find, mock_links):
        recent = self.now - timedelta(hours=1)
        mock_entries.return_value = [
            ("https://acme.example.com/resources/2026-ebook-growth", recent),
        ]
        disallow_all = MagicMock(allow_all=False)
        disallow_all.can_fetch.return_value = False
        # Overrides the allow-all patcher started in setUp for this test only.
        with patch(
            "b2b_crawler.crawl.discovery.get_robots_parser", return_value=disallow_all
        ):
            assets = crawl_target(self.target, hours=24, now=self.now)
        self.assertEqual(assets, [])


if __name__ == "__main__":
    unittest.main()
