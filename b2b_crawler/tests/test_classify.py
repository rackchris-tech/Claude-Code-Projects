import unittest

from b2b_crawler.classify import classify_asset


class ClassifyAssetTests(unittest.TestCase):
    def test_matches_whitepaper(self):
        self.assertEqual(classify_asset("2026 Payroll White Paper"), "white paper")
        self.assertEqual(classify_asset("/resources/hr-ebook-2026"), "ebook")

    def test_case_study_beats_generic_guide(self):
        # "case study" should win over "guide" even if both keywords appear.
        self.assertEqual(classify_asset("Customer Case Study: A Guide to Success"), "case study")

    def test_no_match_returns_none(self):
        self.assertIsNone(classify_asset("About Our Company"))
        self.assertIsNone(classify_asset(""))
        self.assertIsNone(classify_asset(None))


if __name__ == "__main__":
    unittest.main()
