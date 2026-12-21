"""Unit and schema tests for Aakh dashboard builder and repository assets."""

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build_dashboard_data as bdd  # noqa: E402


class TestDeadlineParser(unittest.TestCase):
    def test_single_date(self):
        dt = bdd._parse_deadline("Dec 20, 2026", 2026)
        self.assertIsNotNone(dt)
        self.assertEqual((dt.year, dt.month, dt.day), (2026, 12, 20))

    def test_same_month_range(self):
        dt = bdd._parse_deadline("Dec 02 - 14, 2026", 2026)
        self.assertIsNotNone(dt)
        self.assertEqual((dt.year, dt.month, dt.day), (2026, 12, 14))

    def test_cross_month_range(self):
        dt = bdd._parse_deadline("Nov 19 - Dec 14, 2026", 2026)
        self.assertIsNotNone(dt)
        self.assertEqual((dt.year, dt.month, dt.day), (2026, 12, 14))

    def test_missing_or_placeholder(self):
        self.assertIsNone(bdd._parse_deadline("", 2026))
        self.assertIsNone(bdd._parse_deadline("see link", 2026))


class TestSafeJsonLoader(unittest.TestCase):
    def test_missing_and_corrupt_json_fallbacks(self):
        self.assertEqual(bdd.load("nonexistent_file_xyz.json", "items", []), [])
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as tmp:
            tmp.write("{corrupted json")
            tmp_path = Path(tmp.name)
        try:
            self.assertEqual(bdd.load(str(tmp_path), "items", {"ok": False}), {"ok": False})
        finally:
            tmp_path.unlink(missing_ok=True)


class TestDashboardPayloadAndHygiene(unittest.TestCase):
    def test_data_json_schema(self):
        data_path = ROOT / "docs" / "data" / "data.json"
        self.assertTrue(data_path.exists(), "docs/data/data.json must exist")
        payload = json.loads(data_path.read_text(encoding="utf-8"))
        for key in (
            "word_of_day",
            "hot_topics",
            "repos",
            "competitions",
            "bug_bounties",
            "hn_stories",
        ):
            self.assertIn(key, payload)

    def test_repo_hygiene_files(self):
        self.assertTrue((ROOT / "LICENSE").exists())
        self.assertTrue((ROOT / "CHANGELOG.md").exists())
        self.assertTrue((ROOT / "docs" / "sw.js").exists())
        self.assertTrue((ROOT / "docs" / "site.webmanifest").exists())
        self.assertFalse((ROOT / "pdf_scripts").exists())

    def test_frontend_intro_and_helpers(self):
        html = (ROOT / "docs" / "index.html").read_text(encoding="utf-8")
        js = (ROOT / "docs" / "app.js").read_text(encoding="utf-8")
        self.assertIn('id="intro-card"', html)
        self.assertIn('id="about-toggle"', html)
        self.assertIn("function cleanText", js)
        self.assertIn("function initIntro", js)
        self.assertIn("serviceWorker", js)


if __name__ == "__main__":
    unittest.main()
